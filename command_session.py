"""Timed command session; original image and annotation remain independent."""
import json, hashlib, os, uuid, wave, time
from pathlib import Path
from datetime import datetime, timezone
from pixel_core import Drawing, ROOT, Stroke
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
    def helper_selection(self):
        """Keep all numbered selections and hide unselected pixels between them."""
        from helper_gesture import region_box
        from PIL import Image
        from copy import deepcopy
        self.end()
        if self.mode!="helper" or not self.spans:
            raise ValueError("No selected areas")
        size=self.drawing.original.size
        boxes=[]
        for index,span in enumerate(self.spans,1):
            try:boxes.append(region_box(span["points"],size))
            except ValueError as error:
                raise ValueError(f"Area {index}: {error}. Undo or redraw this mark; nothing sent.") from error
        left=min(b[0] for b in boxes);top=min(b[1] for b in boxes)
        right=max(b[2] for b in boxes);bottom=max(b[3] for b in boxes)
        masked=Image.new("RGB",(right-left,bottom-top),"#101018")
        for b in boxes:
            masked.paste(self.drawing.original.crop(b),(b[0]-left,b[1]-top))
        target=CommandSession(masked,origin=(self.origin[0]+left,self.origin[1]+top),clock=self.clock)
        target.start=self.start
        target.mode="helper";target.audio_start=self.audio_start
        target.sequence=self.sequence
        target.spans=deepcopy(self.spans)
        for span in target.spans:
            span["points"]=[[x-left,y-top,t] for x,y,t in span["points"]]
        target.drawing.strokes=[Stroke(tuple((x-left,y-top) for x,y in stroke.points),stroke.color,stroke.width) for stroke in self.drawing.strokes]
        # Erased geometry is never exported; timing is retained for speech review.
        target.erased=[({k:s[k] for k in ("uid","sequence","start_ms","end_ms")},None) for s,_ in self.erased]
        target.pointer=[]
        return target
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
        visual_context=None
        if self.mode=="auto":
            # Full screenshot stays local; expose only a bounded context view of marks.
            from PIL import Image
            groups=[span["points"] for span in self.spans if span["points"]]
            if not groups and not self.erased and self.pointer:groups=[[self.pointer[-1]]]
            if groups:
                w,h=self.drawing.original.size
                pad=48
                boxes=[(max(0,min(p[0] for p in pts)-pad),
                        max(0,min(p[1] for p in pts)-pad),
                        min(w,max(p[0] for p in pts)+pad+1),
                        min(h,max(p[1] for p in pts)+pad+1)) for pts in groups]
                left=min(b[0] for b in boxes);top=min(b[1] for b in boxes)
                right=max(b[2] for b in boxes);bottom=max(b[3] for b in boxes)
                view=Image.new("RGB",(right-left,bottom-top),"#101018")
                for box in boxes:view.paste(self.drawing.original.crop(box),(box[0]-left,box[1]-top))
                view.save(stage/"context_view.png","PNG")
                visual_context={"file":"context_view.png","origin":[left,top],"size":[right-left,bottom-top],
                                "scope":"marked_rectangles_masked","padding_px":pad}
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
        if visual_context is not None:data["visual_context"]=visual_context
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
    if data.get("visual_context") is not None:
        v=data["visual_context"]
        if data.get("mode")!="auto" or v.get("file")!="context_view.png":return False
        try:
            x,y=v["origin"];w,h=v["size"];sw,sh=data["size"]
            if not all(type(z) is int for z in (x,y,w,h,sw,sh)) or not (0<=x<sw and 0<=y<sh and 0<w<=sw-x and 0<h<=sh-y):return False
        except (KeyError,TypeError,ValueError):return False
        required.add("context_view.png")
    return (data.get("schema")=="smart-pixel.v2" and data.get("id")==folder.name
            and data.get("status")=="ready" and set(data["files"])==required
            and all((folder/n).resolve().is_relative_to(folder) and
                    hashlib.sha256((folder/n).read_bytes()).hexdigest()==h for n,h in data["files"].items()))
