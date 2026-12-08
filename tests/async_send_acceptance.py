from pathlib import Path
import sys,tkinter as tk,types,io
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
from pixel_app import Pixel
from pixel_core import ROOT
r=tk.Tk();r.withdraw();p=Pixel(r)
class Job:
 def __init__(self,rc=0):self.rc=rc;self.stdin=io.BytesIO();self.stopped=False
 def poll(self):return self.rc
 def terminate(self):self.stopped=True;self.rc=-1
 def wait(self,timeout=None):return self.rc
try:
 p.voice.set(False)
 target="123|https://chatgpt.com/c/synthetic-test"
 with patch.object(p.root,"clipboard_clear"),patch.object(p.root,"clipboard_append"),patch.object(p.root,"clipboard_get",return_value=""),patch.object(p,"chat_target",return_value=target),patch("pixel_app.subprocess.Popen") as launch:
  def task():
   p.open_frame(Image.new("RGB",(800,500)),testing=True)
   p.session.point_at(50,80);p.note.set("Test");p.active_send.invoke()
  job=Job(None);launch.return_value=job;task()
  assert p.send_job is job and p.status.get()=="Sending reference to ChatGPT..."
  assert launch.call_count==1
  p.send_to_chat();p.capture();assert launch.call_count==1 and p.overlay is None
  p.check_chat_send();assert p.send_job is job
  print("NONBLOCKING SEND / DUPLICATE GUARD PASS")
  p.send_log.write_text("SENT",encoding="utf-8");job.rc=0;p.check_chat_send()
  assert p.send_job is None and p.status.get()=="Sent to ChatGPT."
  p.send_to_chat();assert launch.call_count==1
  print("CONFIRMED SEND PASS")
  p.clear_result();job=Job(3);launch.return_value=job;task()
  p.send_log.write_text("NOT_SENT: Chat is busy",encoding="utf-8");p.check_chat_send()
  assert p.send_attempted is None and p.status.get().startswith("Not sent.")
  print("BUSY CHAT PASS")
  p.clear_result();job=Job(None);launch.return_value=job;task()
  p.send_deadline=0;p.check_chat_send()
  assert job.stopped and p.send_job is None and "timed out" in p.status.get()
  print("TIMEOUT PASS")
  p.clear_result();job=Job(None);launch.return_value=job;task();p.stop_activity()
  assert job.stopped and not p.armed and p.send_job is None
  print("OFF CANCEL PASS")
finally:p.close()
