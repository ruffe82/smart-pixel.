"""Right Ctrl only: reserve it while armed, never log other keys."""
import ctypes as c
from ctypes import wintypes as w
from collections import deque
import struct, math, wave, winsound
from PIL import Image,ImageDraw
from pixel_core import ROOT
u=c.windll.user32;k=c.windll.kernel32
LRESULT=c.c_ssize_t
HOOKPROC=c.WINFUNCTYPE(LRESULT,c.c_int,w.WPARAM,w.LPARAM)
class KeyData(c.Structure):
    _fields_=[("vk",w.DWORD),("scan",w.DWORD),("flags",w.DWORD),("time",w.DWORD),("extra",c.c_size_t)]
u.SetWindowsHookExW.argtypes=[c.c_int,HOOKPROC,w.HINSTANCE,w.DWORD]
u.SetWindowsHookExW.restype=w.HANDLE
u.CallNextHookEx.argtypes=[w.HANDLE,c.c_int,w.WPARAM,w.LPARAM]
u.CallNextHookEx.restype=LRESULT
u.UnhookWindowsHookEx.argtypes=[w.HANDLE]
u.UnhookWindowsHookEx.restype=w.BOOL
k.GetModuleHandleW.argtypes=[w.LPCWSTR];k.GetModuleHandleW.restype=w.HMODULE
class PTT:
    def __init__(self):
        self.enabled=False;self.held=False;self.passing=False;self.events=deque();self.handle=None
        self.callback=HOOKPROC(self.hook)
    def transition(self,down):
        if down:
            if self.held:return True
            if self.passing:return False
            if not self.enabled:self.passing=True;return False
            self.held=True;self.events.append("down");return True
        if self.held:
            self.held=False;self.events.append("up");return True
        self.passing=False
        return False
    def hook(self,code,msg,data):
        if code>=0:
            a=c.cast(data,c.POINTER(KeyData)).contents
            if a.vk==0xA3 and not a.flags&0x10 and msg in (0x100,0x101,0x104,0x105):
                if self.transition(msg in (0x100,0x104)):return 1
        return u.CallNextHookEx(self.handle,code,msg,data)
    def install(self):
        self.handle=u.SetWindowsHookExW(13,self.callback,k.GetModuleHandleW(None),0)
        if not self.handle:raise OSError("Right Ctrl hook failed")
    def close(self):
        self.enabled=False
        if self.handle:
            if not u.UnhookWindowsHookEx(self.handle):
                raise OSError("Could not release keyboard hook")
            self.handle=None
        self.held=False
        self.passing=False
        self.events.clear()

def arrow_image():
    im=Image.new("RGBA",(32,32));d=ImageDraw.Draw(im)
    d.polygon([(2,1),(2,25),(10,19),(16,30),(21,27),(15,16),(26,16)],fill="#ff2020",outline="#ffffff",width=2)
    return im
def assets():
    p=ROOT/"red-arrow.cur"
    if not p.exists():
        im=arrow_image()
        pix=im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw","BGRA")
        mask=b"".join(bytes([sum((1<<(7-i%8)) for i in range(j,j+8) if im.getpixel((i,y))[3]==0)]) for y in range(31,-1,-1) for j in range(0,32,8))
        dib=struct.pack("<IiiHHIIiiII",40,32,64,1,32,0,len(pix),0,0,0,0)+pix+mask
        p.write_bytes(struct.pack("<HHH",0,2,1)+struct.pack("<BBBBHHII",32,32,0,0,2,1,len(dib),22)+dib)
    for name,f in (("start",1050),("stop",650)):
        path=ROOT/("ptt-"+name+".wav")
        if not path.exists():
            samples=[int(4500*math.sin(2*math.pi*f*i/16000)*min(1,i/100,(1600-i)/100)) for i in range(1600)]
            with wave.open(str(path),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(struct.pack("<1600h",*samples))
    return p
def beep(name):
    try:winsound.PlaySound(str(ROOT/("ptt-"+name+".wav")),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
    except RuntimeError:pass
