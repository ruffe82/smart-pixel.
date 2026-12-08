"""Smart PIXEL: local, immutable visual task packages. No network."""
from dataclasses import dataclass
from pathlib import Path
import hashlib, io, json, os, time, uuid
from datetime import datetime, timezone
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
MAX_PIXELS = 32_000_000
MAX_POINTS = 100_000

@dataclass(frozen=True)
class Stroke:
    points: tuple
    color: str = "#ff453a"
    width: int = 5

class Drawing:
    def __init__(self, image):
        if image.width < 1 or image.height < 1 or image.width * image.height > MAX_PIXELS:
            raise ValueError("Unsupported image size")
        self.original = image.convert("RGB").copy()
        self.strokes = []
        self.active = None
    def point(self, x, y):
        return (max(0, min(self.original.width-1, int(x))),
                max(0, min(self.original.height-1, int(y))))
    def begin(self, x, y, color="#ff453a", width=5):
        if color not in ("#ff453a", "#ffd60a", "#34c759", "#ffffff"):
            raise ValueError("Unsupported ink color")
        if not 1 <= width <= 24:
            raise ValueError("Unsupported width")
        self.active = [self.point(x,y), color, width]
    def move(self, x, y):
        if self.active is None:
            return
        p = self.point(x,y)
        if self.active[-3] != p and len(self.active) < MAX_POINTS:
            self.active.insert(-2, p)
    def end(self):
        if self.active is not None:
            self.strokes.append(Stroke(tuple(self.active[:-2]), self.active[-2], self.active[-1]))
            self.active = None
    def undo(self):
        self.active = None
        if self.strokes:
            self.strokes.pop()
    def images(self):
        self.end()
        layer = Image.new("RGBA", self.original.size)
        draw = ImageDraw.Draw(layer)
        for s in self.strokes:
            r = s.width/2
            if len(s.points)>1:
                draw.line(s.points, fill=s.color, width=s.width, joint="curve")
            for x,y in (s.points[0],s.points[-1]):
                draw.ellipse((x-r,y-r,x+r,y+r), fill=s.color)
        return self.original.copy(), layer, Image.alpha_composite(self.original.convert("RGBA"),layer).convert("RGB")

class TripleClick:
    def __init__(self, window=0.65):
        self.window = window
        self.presses = []
        self.down = False
    def reset(self):
        self.presses.clear()
        self.down = False
    def feed(self, down, now):
        self.presses = [t for t in self.presses if now-t<=self.window]
        hit = down and not self.down
        self.down = down
        if hit:
            self.presses.append(now)
            if len(self.presses)==3:
                self.presses.clear()
                return True
        return False

def dib_bytes(image):
    out = io.BytesIO()
    image.convert("RGB").save(out, "BMP")
    return out.getvalue()[14:]

def save_package(drawing, note="", origin=(0,0), destination=None):
    base = Path(destination or ROOT/"sessions").resolve()
    if not base.is_relative_to(ROOT.resolve()):
        raise ValueError("Package must remain inside Pixel")
    base.mkdir(parents=True, exist_ok=True)
    sid = uuid.uuid4().hex
    stage = base/(".partial-"+sid)
    folder = base/sid
    stage.mkdir()
    original, overlay, sketch = drawing.images()
    files = {}
    for name,im in (("original.png",original),("overlay.png",overlay),("sketch.png",sketch)):
        p = stage/name
        im.save(p, "PNG")
        files[name] = hashlib.sha256(p.read_bytes()).hexdigest()
    note = str(note)[:4000]
    (stage/"prompt.txt").write_text(note,encoding="utf-8")
    files["prompt.txt"] = hashlib.sha256((stage/"prompt.txt").read_bytes()).hexdigest()
    data = {"schema":"smart-pixel.v1","id":sid,"created":datetime.now(timezone.utc).isoformat(),
            "size":list(original.size),"screen_origin":list(origin),"coordinates":"image_pixels",
            "note":note,"strokes":[{"points":s.points,"color":s.color,"width":s.width} for s in drawing.strokes],
            "files":files,"status":"ready","delivery":"local_only"}
    (stage/"context.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    os.replace(stage,folder)
    return folder

def verify_package(folder):
    folder=Path(folder).resolve()
    if not folder.is_relative_to(ROOT.resolve()):
        raise ValueError("Invalid package location")
    data=json.loads((folder/"context.json").read_text(encoding="utf-8"))
    if data["schema"]!="smart-pixel.v1" or data["status"]!="ready" or data["id"]!=folder.name:
        return False
    required={"original.png","overlay.png","sketch.png","prompt.txt"}
    if set(data["files"])!=required:
        return False
    return all((folder/name).resolve().is_relative_to(folder) and
               hashlib.sha256((folder/name).read_bytes()).hexdigest()==digest
               for name,digest in data["files"].items())
