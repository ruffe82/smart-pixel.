"""Explicit selected local PCM recording and meter, Windows waveIn API."""
import ctypes as c
from ctypes import wintypes as w
import struct, wave, uuid, math
from pixel_core import ROOT

m=c.windll.winmm
HANDLE=c.c_void_p
DWORD_PTR=c.c_size_t
class Caps(c.Structure):
    _fields_=[("mid",w.WORD),("pid",w.WORD),("version",w.DWORD),("name",w.WCHAR*32),("formats",w.DWORD),("channels",w.WORD),("reserved",w.WORD)]
class Format(c.Structure):
    _pack_=1
    _fields_=[("tag",w.WORD),("channels",w.WORD),("rate",w.DWORD),("bytes_per_sec",w.DWORD),("align",w.WORD),("bits",w.WORD),("extra",w.WORD)]
class Header(c.Structure):
    _fields_=[("data",c.c_void_p),("length",w.DWORD),("recorded",w.DWORD),("user",DWORD_PTR),("flags",w.DWORD),("loops",w.DWORD),("next",c.c_void_p),("reserved",DWORD_PTR)]
def api(name,args):
    f=getattr(m,name);f.argtypes=args;f.restype=w.UINT
    return f
caps=api("waveInGetDevCapsW",[DWORD_PTR,c.POINTER(Caps),w.UINT])
open_in=api("waveInOpen",[c.POINTER(HANDLE),w.UINT,c.POINTER(Format),DWORD_PTR,DWORD_PTR,w.DWORD])
prepare=api("waveInPrepareHeader",[HANDLE,c.POINTER(Header),w.UINT])
add=api("waveInAddBuffer",[HANDLE,c.POINTER(Header),w.UINT])
unprepare=api("waveInUnprepareHeader",[HANDLE,c.POINTER(Header),w.UINT])
start=api("waveInStart",[HANDLE])
reset=api("waveInReset",[HANDLE])
close_in=api("waveInClose",[HANDLE])
def checked(code):
    if code:
        msg=c.create_unicode_buffer(256)
        m.waveInGetErrorTextW(code,msg,256)
        raise OSError(msg.value or f"waveIn error {code}")
def devices():
    out=[]
    for i in range(m.waveInGetNumDevs()):
        a=Caps()
        if caps(i,c.byref(a),c.sizeof(a))==0:out.append((i,a.name))
    return out

class Recorder:
    def __init__(self,device):
        self.device=device
        self.handle=HANDLE()
        self.buffers=[]
        self.chunks=[]
        self.peak=0
        self.total=0
        self.open=False
    def start(self):
        fmt=Format(1,1,16000,32000,2,16,0)
        checked(open_in(c.byref(self.handle),self.device,c.byref(fmt),0,0,0))
        self.open=True
        try:
            for _ in range(12):
                b=c.create_string_buffer(3200)
                h=Header(c.addressof(b),len(b),0,0,0,0,None,0)
                checked(prepare(self.handle,c.byref(h),c.sizeof(h)))
                self.buffers.append((b,h))
                checked(add(self.handle,c.byref(h),c.sizeof(h)))
            checked(start(self.handle))
        except Exception:
            self.close()
            raise
    def drain(self,requeue=True):
        peak=0
        # The list is the device queue order, including after ring wrap.
        pending=list(self.buffers)
        for b,h in pending:
            if not h.flags&1:break
            n=min(int(h.recorded),len(b))&~1
            if n:
                chunk=b.raw[:n]
                self.chunks.append(chunk)
                self.total+=n
                peak=max(peak,max(abs(v[0]) for v in struct.iter_unpack("<h",chunk)))
            if requeue:
                h.recorded=0
                checked(add(self.handle,c.byref(h),c.sizeof(h)))
                self.buffers.append(self.buffers.pop(0))
        self.peak=peak
        return peak
    def meter(self):
        return self.drain() if self.open else 0
    def stop(self):
        if not self.open:return None
        checked(reset(self.handle))
        self.drain(False)
        self.close()
        if not self.total:return None
        p=ROOT/"temp"/("pixel"+uuid.uuid4().hex+".wav")
        with wave.open(str(p),"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
            for chunk in self.chunks:w.writeframesraw(chunk)
        return p
    def close(self):
        if not self.open:return
        checked(reset(self.handle))
        for b,h in self.buffers:
            if h.flags&2:checked(unprepare(self.handle,c.byref(h),c.sizeof(h)))
        checked(close_in(self.handle))
        self.open=False
        self.buffers.clear()
