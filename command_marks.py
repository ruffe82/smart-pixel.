"""Shared marker layout and approximate speech-to-stroke alignment."""
from PIL import Image, ImageDraw, ImageFont

def badge_xy(point,size,index):
    x,y=point[:2]; w,h=size
    r=13 if index<100 else 17
    return max(r,min(w-r-1,x+19)),max(r,min(h-r-1,y-19)),r

def numbered_images(drawing,spans):
    original,layer,_=drawing.images()
    d=ImageDraw.Draw(layer)
    font=ImageFont.load_default(size=15)
    for i,s in enumerate(spans,1):
        x,y,r=badge_xy(s["points"][0],original.size,i)
        d.ellipse((x-r,y-r,x+r,y+r),fill="#d92332",outline="#ffffff",width=2)
        d.text((x,y),str(i),font=font,fill="white",anchor="mm")
    return original,layer,Image.alpha_composite(original.convert("RGBA"),layer).convert("RGB")

def align_words(commands,words,erased=()):
    """Temporal heuristic only; no semantic attribution is claimed."""
    timeline=sorted([*commands,*erased],key=lambda c:(c["start_ms"],c.get("sequence",0)))
    groups=[{"index":c.get("index"),"start_ms":c["start_ms"],"end_ms":c["end_ms"],"text":""} for c in timeline]
    if not groups:return groups
    cuts=[(a["end_ms"]+b["start_ms"])/2 for a,b in zip(groups,groups[1:])]
    for w in words:
        mid=(w["start_ms"]+w["end_ms"])/2
        i=sum(mid>=cut for cut in cuts)
        groups[i]["text"]+=w["word"]
    for g in groups:g["text"]=g["text"].strip()
    return [g for g in groups if g["index"] is not None]
