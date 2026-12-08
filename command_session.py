"""Timed command session; original image and annotation remain independent."""
import json, hashlib, os, uuid, wave, time
from pathlib import Path
from datetime import datetime, timezone
from pixel_core import Drawing, ROOT
from command_marks import numbered_images

class CommandSession:
    def __init__(self, image, origin=(0,0), clock=time.monotonic):
        self.drawing=Drawing(image)
        self.origin=origin
        self.clock=clock
        self.start=clock()
        self.events=[]
        self.spans=[]
        self.active=None
        self.audio_start=None
        self.mode="text"
        self.pointer=[]
        self.erased=[]
        self.history=[]
        self.sequence=0
    def ms(self):
        return max(0,round((self.clock()-self.start)*1000))
    def point_at(self,x,y):
        p=self.drawing.point(x,y)
        t=self.ms()
        if len(self.pointer)<18000 and (not self.pointer or t-self.pointer[-1][2]>=80):
            self.pointer.append([*p,t])
    def begin(self,x,y):
        if self.active is not None:
            self.end()
        self.drawing.begin(x,y)
        self.sequence+=1
        self.active={"uid":uuid.uuid4().hex,"sequence":self.sequence,"start_ms":self.ms(),"points":[[*self.drawing.point(x,y),self.ms()]]}
    def move(self,x,y):
        if self.active is None: return
        p=self.drawing.point(x,y)
        if tuple(self.active["points"][-1][:2])!=p and len(self.active["points"])<100000:
            self.drawing.move(*p)
            self.active["points"].append([*p,self.ms()])
    def end(self):
        if self.active is None: return
        self.drawing.end()
        self.active["end_ms"]=self.ms()
        self.spans.append(self.active)
        self.history.append(("draw",self.active["uid"]))
        self.events.append({"type":"stroke","index":len(self.spans),"t_ms":self.active["end_ms"]})
        self.active=None
    def erase(self,index,remember=True):
        self.end()
        if not 0<=index<len(self.spans):return False
        span=self.spans.pop(index)
        stroke=self.drawing.strokes.pop(index)
        self.erased.append((span,stroke))
        if remember:self.history.append(("erase",span["uid"]))
        self.events.append({"type":"erase","uid":span["uid"],"t_ms":self.ms()})
        return True
    def undo(self):
        self.end()
        while self.history:
            kind,uid=self.history.pop()
            if kind=="erase":
                for i,(span,stroke) in enumerate(self.erased):
                    if span["uid"]==uid:
                        self.erased.pop(i)
                        j=sum(s["sequence"]<span["sequence"] for s in self.spans)
                        self.spans.insert(j,span);self.drawing.strokes.insert(j,stroke)
                        self.events.append({"type":"restore","uid":uid,"t_ms":self.ms()})
                        return
            else:
                for j,span in enumerate(self.spans):
                    if span["uid"]==uid:
                        self.erase(j,remember=False)
                        return
    def mark_audio(self):
        if self.audio_start is not None: raise RuntimeError("Audio already started")
        self.audio_start=self.ms()
        self.events.append({"type":"audio_start","t_ms":self.audio_start})
    def save(self,note="",audio=None,destination=None):
        self.end()
        base=Path(destination or ROOT/"sessions").resolve()
        if not base.is_relative_to(ROOT.resolve()): raise ValueError("Invalid destination")
        base.mkdir(parents=True,exist_ok=True)
        sid=uuid.uuid4().hex
        stage=base/(".partial-"+sid)
        stage.mkdir()
        files={}
        for name,im in zip(("original.png","overlay.png","sketch.png"),numbered_images(self.drawing,self.spans)):
            im.save(stage/name,"PNG")
        (stage/"prompt.txt").write_text(str(note)[:4000],encoding="utf-8")
        audio_meta=None
        if audio is not None:
            audio=Path(audio).resolve()
            if not audio.is_relative_to(ROOT.resolve()) or self.audio_start is None:
                raise ValueError("Invalid recording")
            with wave.open(str(audio),"rb") as w:
                if not w.getnframes() or w.getframerate()<1: raise ValueError("Empty recording")
                duration=round(w.getnframes()/w.getframerate()*1000)
            (stage/"voice.wav").write_bytes(audio.read_bytes())
            audio_meta={"file":"voice.wav","start_ms":self.audio_start,"duration_ms":duration,"transcription":"pending"}
        for p in stage.iterdir():
            files[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
        data={"schema":"smart-pixel.v2","id":sid,"created":datetime.now(timezone.utc).isoformat(),
              "size":list(self.drawing.original.size),"screen_origin":list(self.origin),
              "clock":"monotonic milliseconds relative to capture session","coordinates":"image_pixels",
              "commands":[dict(s,index=i+1) for i,s in enumerate(self.spans)],
              "erased_timing":[{"uid":s["uid"],"sequence":s["sequence"],"start_ms":s["start_ms"],"end_ms":s["end_ms"]} for s,_ in self.erased],
              "events":self.events,"mode":self.mode,"pointer":[] if self.erased else self.pointer,"audio":audio_meta,"files":files,"status":"ready","delivery":"local_only"}
        (stage/"context.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
        folder=base/sid
        os.replace(stage,folder)
        return folder

def verify(folder):
    folder=Path(folder).resolve()
    if not folder.is_relative_to(ROOT.resolve()): return False
    data=json.loads((folder/"context.json").read_text(encoding="utf-8"))
    required={"original.png","overlay.png","sketch.png","prompt.txt"}
    if data.get("audio"): required.add("voice.wav")
    return (data.get("schema")=="smart-pixel.v2" and data.get("id")==folder.name
            and data.get("status")=="ready" and set(data["files"])==required
            and all((folder/n).resolve().is_relative_to(folder) and
                    hashlib.sha256((folder/n).read_bytes()).hexdigest()==h for n,h in data["files"].items()))
