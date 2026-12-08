import sys, tkinter as tk, subprocess, uuid
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from pixel_app import Pixel
from pixel_core import ROOT
from command_session import CommandSession
r=tk.Tk()
p=Pixel(r)
def fixture():
    return CommandSession(Image.new("RGB",(400,220))).save("synthetic acceptance")
try:
    assert p.result_folder is None and p.send_button.cget("state")=="disabled"
    previous=fixture()
    p.result_folder=previous
    p.result_text="previous"
    p.send_button.config(state="normal")
    with patch.object(p.root,"clipboard_get",return_value="PIXEL: synthetic"),patch.object(p.root,"clipboard_clear") as clear:
        p.capture()
        assert clear.called
    assert not previous.exists() and p.result_folder is None and p.busy
    p.power.invoke()
    assert not p.armed and not p.busy and p.grab_token is None and p.ptt.handle is None
    r.after(220,r.quit);r.mainloop()
    assert p.overlay is None and p.send_button.cget("state")=="disabled"
    print("NEW CAPTURE / DELETE PREVIOUS / OFF BUTTON / UNHOOK PASS")
    p.power.invoke()
    assert p.armed and p.ptt.handle
    p.open_frame(Image.new("RGB",(400,220)),testing=True)
    p.overlay_off.invoke()
    assert p.overlay is None and p.session is None and not p.ptt.enabled and p.ptt.handle is None
    print("OVERLAY OFF BUTTON PASS")
    p.power.invoke()
    current=fixture()
    p.result_folder=current
    p.proc=subprocess.Popen([sys.executable,"-B","-c","import time;time.sleep(30)"],creationflags=subprocess.CREATE_NO_WINDOW)
    proc=p.proc
    p.power.invoke()
    assert proc.poll() is not None and p.proc is None and not current.exists()
    p.check_transcript(current)
    assert p.send_button.cget("state")=="disabled"
    print("ASR STOP / PACKET DELETION / STALE CALLBACK PASS")
    p.power.invoke()
    current=fixture()
    p.result_folder=current
    p.exit_button.invoke()
    assert p.ptt.handle is None and not current.exists()
    try: r.winfo_exists()
    except tk.TclError: pass
    else: raise AssertionError("root still exists")
    print("EXIT BUTTON / PACKET DELETION PASS")
finally:
    if not p.closing:p.close()
