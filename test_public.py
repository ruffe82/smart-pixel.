import json,tempfile,unittest
from pathlib import Path
from PIL import Image
from helper_gesture import CtrlGesture,region_box
from command_session import CommandSession,verify
from edit_packet import read_packet
from public_handoff import build_prompt
class Smoke(unittest.TestCase):
 def test_gesture(self):
  g=CtrlGesture();g.feed("down",0);g.feed("up",.08);g.feed("down",.2)
  self.assertEqual(g.feed("up",.27),"helper")
  self.assertEqual(region_box([(0,0),(80,80),(0,80)],(100,100)),(0,0,93,93))
 def test_erase_export(self):
  with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as t:
   s=CommandSession(Image.new("RGB",(320,200)))
   for i in range(3):
    s.begin(i*50,50);s.move(i*50+20,80);s.end();s.spans[-1]["text"]=["keep A","delete B","keep C"][i]
   s.erase(1);s.undo();self.assertEqual(len(s.spans),3);s.erase(1)
   f=s.save(destination=t);self.assertTrue(verify(f))
   prompt=build_prompt(read_packet(f))
   self.assertIn("keep A",prompt);self.assertIn("keep C",prompt);self.assertNotIn("delete B",prompt)
 def test_help(self):
  self.assertIn("Answer the question",build_prompt({"intent":"help","note":"What is this?","commands":[]}))
 def test_unconfirmed(self):
  with self.assertRaises(ValueError):build_prompt({"speech_requires_review":True})
if __name__=="__main__":unittest.main()
