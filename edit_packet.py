"""Local, read-only integration contract and explicit correction sidecar. No networking."""
import hashlib,json,os
from pathlib import Path
from command_session import verify
from pixel_core import ROOT

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read_packet(folder):
    folder=Path(folder).resolve()
    if not verify(folder):raise ValueError("Invalid PIXEL session")
    ctx=folder/"context.json"
    m=json.loads(ctx.read_text(encoding="utf-8"))
    if [c["index"] for c in m["commands"]]!=list(range(1,len(m["commands"])+1)):
        raise ValueError("Invalid stroke numbering")
    tr={}
    path=folder/"transcription.json"
    if path.exists():
        t=json.loads(path.read_text(encoding="utf-8"))
        if t.get("session_id")==m["id"] and t.get("audio_sha256")==m["files"].get("voice.wav") and m.get("audio"):
            tr=t
    from command_marks import align_words
    deleted=bool(m.get("erased_timing"))
    groups=align_words(m["commands"],tr.get("words",[]),m.get("erased_timing",[])) if deleted else tr.get("command_speech",[])
    asr={c["index"]:c.get("text","") for c in groups}
    speech="" if deleted else tr.get("text","")
    notes={}
    confirmed=False
    path=folder/"stroke_notes.json"
    if path.exists():
        n=json.loads(path.read_text(encoding="utf-8"))
        if n.get("session_id")!=m["id"] or n.get("context_sha256")!=digest(ctx):
            raise ValueError("Correction sidecar does not belong to this session")
        notes=n["notes"]
        confirmed=n.get("confirmed") is True and all(str(c["index"]) in notes for c in m["commands"]) and "0" in notes
    note=notes.get("0",(folder/"prompt.txt").read_text(encoding="utf-8"))
    commands=[]
    for c in m["commands"]:
        i=c["index"]
        manual=c.get("text","")
        text=notes.get(str(i),manual or asr.get(i,""))
        source="manual" if str(i) in notes or manual else ("asr_estimate" if text else "none")
        commands.append({**c,"text":text,"text_source":source})
    return {"schema":"smart-pixel.edit.v1","session_id":m["id"],"context_sha256":digest(ctx),
            "source_sha256":m["files"]["original.png"],"size":m["size"],"coordinate_system":"image_pixels",
            "intent":"help" if m.get("mode")=="helper" else "edit","screen_origin":m.get("screen_origin",[0,0]),
            "original":"original.png","annotated":"sketch.png","overlay":"overlay.png",
            "note":note,"speech":speech,"commands":commands,"pointer":[] if deleted else m.get("pointer",[]),
            "erased_count":len(m.get("erased_timing",[])),"speech_requires_review":deleted and bool(m.get("audio")) and not confirmed,
            "policy":"manual notes override approximate speech; never read raw audio or unfiltered transcription for erased sessions; preserve unrequested areas; do not render marker strokes",
            "delivery":"local_only"}

def save_notes(folder,notes,confirmed=False):
    folder=Path(folder).resolve()
    packet=read_packet(folder)
    valid={0,*[c["index"] for c in packet["commands"]]}
    out={}
    for i,v in notes.items():
        i=int(i)
        if i not in valid:raise ValueError("Unknown stroke")
        out[str(i)]=str(v)[:4000]
    data={"schema":"smart-pixel.notes.v1","session_id":packet["session_id"],
          "context_sha256":packet["context_sha256"],"notes":out,"confirmed":bool(confirmed)}
    temp=folder/"stroke_notes.partial"
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(temp,folder/"stroke_notes.json")
    return read_packet(folder)

if __name__=="__main__":
    import sys
    import re
    if len(sys.argv)!=2 or not re.fullmatch(r"[0-9a-f]{32}",sys.argv[1]):
        raise SystemExit("Usage: edit_packet.py SESSION_ID")
    result=read_packet(ROOT/"sessions"/sys.argv[1])
    if result["speech_requires_review"]:raise SystemExit("Review remaining commands in PIXEL first")
    print(json.dumps(result,ensure_ascii=True,indent=2))
