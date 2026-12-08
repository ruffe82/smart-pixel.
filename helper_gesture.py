"""Distinguish two quick taps from a held right Ctrl, using a monotonic clock."""
class CtrlGesture:
    def __init__(self,hold=.22,window=.40):
        self.hold=hold;self.window=window;self.reset()
    def reset(self):
        self.pressed=None;self.last_tap=None;self.active=False;self.second=False
    def feed(self,event,now):
        if event=="down":
            if self.pressed is not None:return None
            self.second=self.last_tap is not None and now-self.last_tap<=self.window
            self.pressed=now
            return None
        if self.pressed is None:return None
        elapsed=now-self.pressed
        active=self.active;second=self.second
        self.pressed=None;self.active=False;self.second=False
        if active:
            self.last_tap=None
            return "release"
        if elapsed>=self.hold:
            self.last_tap=None
            return None
        if second:
            self.last_tap=None
            return "helper"
        self.last_tap=now
        return None
    def tick(self,now):
        if self.pressed is not None and not self.active and now-self.pressed>=self.hold:
            self.active=True;self.last_tap=None
            return "hold"
        return None

def region_box(points,size,pad=12):
    if len(points)<3:raise ValueError("Draw a circle around the question area")
    x=[p[0] for p in points];y=[p[1] for p in points]
    if max(x)-min(x)<24 or max(y)-min(y)<24:raise ValueError("Selected area too small")
    return (max(0,min(x)-pad),max(0,min(y)-pad),min(size[0],max(x)+pad+1),min(size[1],max(y)+pad+1))
