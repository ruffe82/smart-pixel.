"""Windows capture helpers. No hooks, no network, microphone only on explicit start."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from pixel_core import dib_bytes, ROOT
import uuid
u=c.windll.user32
k=c.windll.kernel32
m=c.windll.winmm
def dpi_aware():
    try: u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
    except Exception: u.SetProcessDPIAware()
def key(v):
    return bool(u.GetAsyncKeyState(v)&0x8000)
def clipboard(image, hwnd):
    data=dib_bytes(image)
    k.GlobalAlloc.argtypes=[w.UINT,c.c_size_t]; k.GlobalAlloc.restype=w.HGLOBAL
    k.GlobalLock.argtypes=[w.HGLOBAL]; k.GlobalLock.restype=c.c_void_p
    k.GlobalUnlock.argtypes=[w.HGLOBAL]
    k.GlobalFree.argtypes=[w.HGLOBAL]; k.GlobalFree.restype=w.HGLOBAL
    u.SetClipboardData.argtypes=[w.UINT,w.HANDLE]; u.SetClipboardData.restype=w.HANDLE
    h=k.GlobalAlloc(2,len(data))
    if not h: raise OSError("GlobalAlloc")
    try:
        ptr=k.GlobalLock(h)
        if not ptr: raise OSError("GlobalLock")
        c.memmove(ptr,data,len(data)); k.GlobalUnlock(h)
        u.OpenClipboard.argtypes=[w.HWND]
        if not u.OpenClipboard(hwnd): raise OSError("Clipboard busy")
        try:
            if not u.EmptyClipboard(): raise OSError("EmptyClipboard")
            if not u.SetClipboardData(8,h): raise OSError("SetClipboardData")
            h=None
        finally: u.CloseClipboard()
    finally:
        if h: k.GlobalFree(h)
class Recorder:
    def __init__(self):
        self.alias="pixel"+uuid.uuid4().hex[:12]
        self.open=False
    def cmd(self,command):
        code=m.mciSendStringW(command,None,0,None)
        if code:
            buf=c.create_unicode_buffer(512)
            m.mciGetErrorStringW(code,buf,512)
            raise OSError(buf.value or f"MCI error {code}")
    def start(self):
        self.cmd("open new type waveaudio alias "+self.alias)
        self.open=True
        try:
            self.cmd("set "+self.alias+" time format milliseconds")
            self.cmd("set "+self.alias+" channels 1 samplespersec 16000 bitspersample 16 alignment 2 bytespersec 32000")
            self.cmd("record "+self.alias)
        except Exception:
            self.close(); raise
    def stop(self):
        if not self.open: return None
        path=ROOT/"temp"/(self.alias+".wav")
        try:
            self.cmd("stop "+self.alias)
            self.cmd(f'save {self.alias} "{path}"')
            return path
        finally: self.close()
    def close(self):
        if self.open:
            try: self.cmd("close "+self.alias)
            finally: self.open=False
