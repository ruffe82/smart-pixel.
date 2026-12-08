"""SMART PIXEL desktop prototype, manually started, no cloud or auto-start."""
import os, sys, time, tkinter as tk, subprocess, json, wave, shutil, re
from pathlib import Path
from tkinter import messagebox, ttk
from command_marks import badge_xy
from voice_input import Recorder,devices
from PIL import Image, ImageTk, ImageGrab
from pixel_core import ROOT, TripleClick
from command_session import CommandSession, verify
import win_native as native
from ptt import PTT,assets,beep,arrow_image
from edit_packet import read_packet, save_notes
from helper_gesture import CtrlGesture,region_box

class LevelMeter(tk.Canvas):
    def __init__(self,parent):
        super().__init__(parent,width=82,height=24,bg="#251b36",highlightthickness=0)
        heights=[6,12,19,11,22,16,8,21,13,5,14]
        self.bars=[self.create_rectangle(i*7+2,(24-h)//2,i*7+5,(24+h)//2,fill="#51416a",outline="") for i,h in enumerate(heights)]
    def set(self,value):
        n=max(0,min(11,round(value*11/100)))
        for i,b in enumerate(self.bars):
            self.itemconfigure(b,fill="#b799ff" if i<n else "#51416a")

class Pixel:
    def __init__(self,root):
        self.root=root
        self.root.title("SMART PIXEL")
        self.root.configure(bg="#100d18")
        self.root.resizable(False,False)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost",True)
        self.armed=True
        self.closing=False
        self.pending_delete=set()
        self.grab_token=None
        self.busy=False
        self.overlay=None
        self.session=None
        self.rec=None
        self.proc=None
        self.audio=None
        self.result_folder=None
        self.result_text=""
        self.send_after_finish=False
        self.review=None
        self.chat_destination=None
        self.send_attempted=None
        self.send_job=None
        self.send_log=None
        self.last=None
        self.triple=TripleClick()
        self.hot=False
        self.voice=tk.BooleanVar(value=True)
        self.middle=tk.BooleanVar(value=False)
        self.mode=tk.StringVar(value="radio")  # legacy input preference, not intent
        self.ptt=PTT()
        self.ptt_active=False
        self.gesture=CtrlGesture()
        self.helper_capture=False
        self.panel_xy=None
        self.root_xy=None
        self.radio_compact=True
        self.erasing=False
        self.grid_on=False
        self.ruler_on=False
        self.cursor_file=assets()
        self.hook_error=""
        try:self.ptt.install()
        except OSError as e:self.hook_error=str(e)
        self.ptt.enabled=bool(self.ptt.handle)
        self.inputs=devices()
        self.mic=tk.StringVar(value="")
        self.mic_choices=[f"{i}: {name}" for i,name in self.inputs]
        if self.mic_choices:
            self.mic.set(next((v for v in self.mic_choices if "fifine" in v.lower()),self.mic_choices[0]))
        self.meter_peak=0
        self.status=tk.StringVar(value='Hold right Ctrl, speak and point.')
        shell=tk.Frame(root,bg="#100d18",padx=12,pady=9)
        shell.pack(fill="both",expand=True)
        header=tk.Frame(shell,bg="#100d18");header.pack(fill="x",pady=(0,7))
        title=tk.Label(header,text="⠿  pixel.",font=("Segoe UI",15,"bold"),fg="#f1f5f9",bg="#100d18",cursor="fleur")
        title.pack(side="left")
        title.bind("<ButtonPress-1>",self.root_drag_start)
        title.bind("<B1-Motion>",self.root_drag_move)
        def action(parent,text,cmd,primary=False,**kw):
            return tk.Button(parent,text=text,command=cmd,relief="flat",bd=0,bg="#c8a6ff" if primary else "#251b36",fg="#180c2c" if primary else "#c8a6ff",activebackground="#ddc5ff" if primary else "#473164",activeforeground="#180c2c" if primary else "white",disabledforeground="#788491",font=("Segoe UI",10,"bold" if primary else "normal"),padx=10,pady=5,**kw)
        self.exit_button=action(header,"Exit",self.close)
        self.exit_button.pack(side="right")
        self.power=action(header,"Turn OFF",self.toggle);self.power.config(fg="#c8a6ff",width=9);self.power.pack(side="right",padx=5)
        settings=tk.Frame(shell,bg="#100d18")
        def settings_toggle():
            if settings.winfo_manager():settings.pack_forget()
            else:settings.pack(fill="x",pady=(8,0))
            self.place_bottom()
        action(header,"⚙",settings_toggle).pack(side="right",padx=2)
        bar=tk.Frame(shell,bg="#100d18");bar.pack(fill="x")
        self.ready_label=tk.Label(bar,text='●  Ready',font=("Segoe UI",10),bg="#251b36",fg="#b5a5cf",padx=10,pady=7,width=11)
        self.ready_label.pack(side="left",padx=(0,8))
        self.main_count=tk.StringVar(value='0 marks')
        tk.Label(bar,textvariable=self.main_count,font=("Segoe UI",10),bg="#100d18",fg="#b5a5cf",width=8).pack(side="left")
        self.edit_button=action(bar,"✎",self.edit_notes,state="disabled");self.edit_button.pack(side="left",padx=(5,5))
        self.send_button=action(bar,'➤  Send',self.send_to_chat,True,state="disabled");self.send_button.pack(side="right",padx=(5,0))
        tk.Label(shell,textvariable=self.status,wraplength=390,anchor="w",justify="left",font=("Segoe UI",9),fg="#b5a5cf",bg="#100d18").pack(fill="x",pady=(7,0))
        self.preview=tk.Label(settings,text="",wraplength=390,anchor="w",justify="left",bg="#100d18",fg="#c8a6ff",font=("Segoe UI",10))
        self.preview.pack(fill="x")
        modes=tk.Frame(settings,bg="#100d18");modes.pack(fill="x",pady=4)
        self.capture_button=action(modes,'Capture',self.capture);self.capture_button.pack(side="left",padx=4)
        copies=tk.Frame(settings,bg="#100d18");copies.pack(fill="x",pady=4)
        self.image_button=action(copies,'Image',self.copy_image,state="disabled");self.image_button.pack(side="left",padx=4)
        self.copy_button=action(copies,'Text',self.copy_text,state="disabled");self.copy_button.pack(side="left",padx=4)
        ttk.Combobox(settings,textvariable=self.mic,values=self.mic_choices,state="readonly",width=38).pack(anchor="w",pady=5)
        self.mode_hint()
        # Never reactivate a previous experiment on startup.
        self.place_bottom()
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.root.after(25,self.poll)
    def mode_hint(self):
        if self.hook_error:self.status.set('Right Ctrl unavailable; use Ctrl+Alt+J.')
        elif self.armed:self.status.set("Hold right Ctrl or double tap · draw and speak")
    def clear_result(self):
        # Keep a completed packet until the next capture or explicit OFF/Exit.
        # Retire only this instance's packet, never historical sessions.
        if self.result_folder:
            folder=Path(self.result_folder)
            if folder.parent.resolve()==(ROOT/"sessions").resolve():
                self.pending_delete.add(folder)
        if self.audio:
            self.pending_delete.add(Path(self.audio))
        self.result_folder=None
        self.result_text=""
        self.audio=None
        self.send_after_finish=False
        self.chat_destination=None
        self.send_attempted=None
        self.main_count.set("0 marks")
        self.preview.config(text="")
        for button in (self.send_button,self.image_button,self.copy_button,self.edit_button):
            button.config(state="disabled")
        try:
            if self.root.clipboard_get().startswith("PIXEL: "):
                self.root.clipboard_clear()
        except tk.TclError:
            pass
        errors=[]
        if self.proc is not None:
            return ["ASR still running; packet not deleted"]
        for path in list(self.pending_delete):
            try:
                if path.is_symlink() or getattr(path,"is_junction",lambda:False)():
                    raise ValueError("Unexpected link")
                if path.parent.resolve()==(ROOT/"sessions").resolve() and re.fullmatch("[0-9a-f]{32}",path.name):
                    if path.exists():shutil.rmtree(path)
                elif path.parent.resolve()==(ROOT/"temp").resolve() and re.fullmatch(r"pixel[0-9a-f]{32}\.wav",path.name):
                    path.unlink(missing_ok=True)
                else:raise ValueError("Unexpected cleanup path")
                self.pending_delete.remove(path)
            except Exception as e:errors.append("Session cleanup: "+str(e))
        return errors
    def stop_transcription(self):
        proc=self.proc
        if proc:
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1)
            self.proc=None
        if getattr(self,"log",None):
            self.log.close()
            self.log=None
    def stop_activity(self):
        self.armed=False
        self.stop_chat_send()
        self.ptt.enabled=False
        self.ptt.events.clear()
        self.gesture.reset()
        self.triple.reset()
        self.ptt_active=False
        self.helper_capture=False
        self.grab_token=None
        self.busy=False
        self.send_after_finish=False
        errors=[]
        try:self.ptt.close()
        except Exception as e:errors.append("Hook: "+str(e))
        if self.rec:
            try:self.rec.close()
            except Exception as e:errors.append("Microphone: "+str(e))
            else:self.rec=None
        try:self.stop_transcription()
        except Exception as e:errors.append("ASR: "+str(e))
        if self.overlay:self.dismiss()
        if self.review:
            if self.review.winfo_exists():self.review.destroy()
            self.review=None
        errors.extend(self.clear_result())
        self.root.deiconify()
        self.power.config(text="Turn ON",fg="#b5a5cf")
        self.ready_label.config(text="●  OFF")
        self.capture_button.config(state="disabled")
        self.status.set("OFF — capture disabled; previous task cleared" if not errors else "OFF — cleanup error: "+"; ".join(errors))
        if errors:
            with (ROOT/"temp"/"cleanup-errors.log").open("a",encoding="utf-8") as log:
                log.write(time.strftime("%Y-%m-%d %H:%M:%S")+" "+"; ".join(errors)+"\n")
    def toggle(self):
        if self.closing:return
        if self.armed:
            self.stop_activity()
            return
        if self.rec or self.proc:
            self.status.set("Cleanup incomplete. Close PIXEL.")
            return
        if self.clear_result():
            self.status.set("Cleanup incomplete. Exit PIXEL.")
            return
        self.armed=True
        self.hook_error=""
        if not self.ptt.handle:
            try:self.ptt.install()
            except OSError as e:self.hook_error=str(e)
        self.gesture.reset()
        self.triple.reset()
        self.ptt.events.clear()
        self.ptt.enabled=bool(self.ptt.handle)
        self.power.config(text="Turn OFF",fg="#c8a6ff")
        self.ready_label.config(text="●  Ready")
        self.capture_button.config(state="normal")
        self.mode_hint()
    def place_bottom(self):
        self.root.update_idletasks()
        w=self.root.winfo_reqwidth();h=self.root.winfo_reqheight()
        x,y=self.root_xy or (self.root.winfo_screenwidth()-w-24,self.root.winfo_screenheight()-h-90)
        x=max(0,min(x,self.root.winfo_screenwidth()-w));y=max(0,min(y,self.root.winfo_screenheight()-h))
        self.root.geometry(f"+{x}+{y}")
    def root_drag_start(self,e):
        self.drag_offset=(e.x_root-self.root.winfo_x(),e.y_root-self.root.winfo_y())
    def root_drag_move(self,e):
        dx,dy=self.drag_offset
        self.root_xy=(e.x_root-dx,e.y_root-dy)
        self.place_bottom()
    def panel_drag_start(self,e):
        b=self.active_bar
        self.drag_offset=(e.x_root-b.winfo_rootx(),e.y_root-b.winfo_rooty())
    def panel_drag_move(self,e):
        dx,dy=self.drag_offset
        self.panel_xy=(e.x_root-self.overlay.winfo_rootx()-dx,e.y_root-self.overlay.winfo_rooty()-dy)
        self.position_panel()
    def position_panel(self):
        b=self.active_bar
        b.update_idletasks()
        w,h=b.winfo_reqwidth(),b.winfo_reqheight()
        sw,sh=self.overlay.winfo_width(),self.overlay.winfo_height()
        if sw<2 or sh<2:return
        x,y=self.panel_xy or (sw-w-24,sh-h-24)
        x=max(0,min(x,sw-w));y=max(0,min(y,sh-h))
        b.place_configure(x=x,y=y,relx=0,rely=0,anchor="nw")
    def compact_panel(self):
        self.radio_compact=not self.radio_compact
        if self.radio_compact:
            self.panel_bottom.pack_forget()
        else:
            self.panel_bottom.pack(fill="x",pady=(6,0))
            self.note_entry.focus_set()
        self.position_panel()
    def poll(self):
        if self.closing:return
        try:
            if not self.armed:
                self.ptt.events.clear()
                return
            while self.ptt.events:
                event=self.ptt.events.popleft()
                self.handle_gesture(self.gesture.feed(event,time.monotonic()))
            self.handle_gesture(self.gesture.tick(time.monotonic()))
            if self.overlay and self.session:
                x,y=self.canvas.winfo_pointerxy()
                x-=self.canvas.winfo_rootx();y-=self.canvas.winfo_rooty()
                if 0<=x<self.session.drawing.original.width and 0<=y<self.session.drawing.original.height:
                    if self.overlay.winfo_containing(x+self.canvas.winfo_rootx(),y+self.canvas.winfo_rooty())==self.canvas:
                        self.session.point_at(x,y)
                        self.show_pointer(type("Point",(),{"x":x,"y":y})())
            if self.armed and not self.busy and self.overlay is None and not self.proc:
                hot=native.key(0x11) and native.key(0x12) and native.key(0x4A)
                trip=self.triple.feed(native.key(4),time.monotonic()) if self.middle.get() else False
                if (hot and not self.hot) or trip: self.capture()
                self.hot=hot
        except Exception as error:
            # Do not retry the action: preserve one polling chain and surface failure.
            message='Input callback failed: '+type(error).__name__+'; retry action or use OFF.'
            self.status.set(message)
            if self.overlay is not None:self.ind.set(message)
        finally:
            if not self.closing:self.root.after(25,self.poll)
    def handle_gesture(self,action):
        if action=="release" and self.ptt_active:
            if self.overlay:self.finish()
            else:self.ptt_active=False;self.busy=False;self.grab_token=None;self.root.deiconify()
        if action not in ("hold","helper"):return
        if not self.armed or self.busy or self.overlay or self.proc or (self.review and self.review.winfo_exists()):return
        self.helper_capture=action=="helper"  # hands-free activation only
        self.ptt_active=action=="hold"
        self.capture()
    def capture(self):
        if not self.armed or self.busy or self.overlay is not None or self.proc or self.send_job or (self.review and self.review.winfo_exists()): return
        errors=self.clear_result()
        if errors:
            self.status.set("Cleanup failed: "+"; ".join(errors))
            return
        self.busy=True; self.root.withdraw()
        self.preview.config(text="")
        self.grab_token=object()
        token=self.grab_token
        self.root.after(160,lambda:self.grab() if self.grab_token is token else None)
    def grab(self):
        if not self.armed or not self.busy:
            self.busy=False; self.root.deiconify(); return
        try:
            if self.ptt_active and not self.ptt.held:
                self.ptt_active=False;self.root.deiconify();return
            self.open_frame(ImageGrab.grab(all_screens=False),origin=(0,0))
            if self.voice.get():self.start_voice()
        except Exception as e:
            self.status.set('Capture error: '+str(e));self.root.deiconify()
        finally: self.busy=False
    def open_frame(self,image,origin=(0,0),testing=False):
        self.session=CommandSession(image,origin)
        self.session.mode="auto"
        self.helper_capture=False
        self.meter_peak=0
        self.erasing=False;self.grid_on=False;self.ruler_on=False
        self.audio=None;self.rec=None;self.last=None;self.send_after_finish=False
        self.audio_warning=""
        w=self.overlay=tk.Toplevel(self.root)
        w.title('SMART PIXEL — freeze frame')
        w.configure(bg="#100d18")
        if testing: w.withdraw()
        else:
            w.geometry("+0+0");w.attributes("-fullscreen",True);w.attributes("-topmost",True)
        self.canvas=tk.Canvas(w,highlightthickness=0,bg="black",cursor="crosshair")
        self.canvas.pack(fill="both",expand=True)
        self.canvas.configure(cursor="none")
        self.photo=ImageTk.PhotoImage(image)
        self.canvas.create_image(0,0,image=self.photo,anchor="nw",tags="frame")
        self.arrow_photo=ImageTk.PhotoImage(arrow_image())
        self.arrow_id=self.canvas.create_image(0,0,image=self.arrow_photo,anchor="nw",state="hidden",tags="cursor_arrow")
        self.canvas.bind("<Motion>",self.show_pointer)
        self.canvas.bind("<Enter>",self.show_pointer)
        self.canvas.bind("<Leave>",lambda e:self.canvas.itemconfigure(self.arrow_id,state="hidden"))
        self.note=tk.StringVar(value="")
        bar=self.active_bar=tk.Frame(w,bg="#100d18",highlightbackground="#4b3467",highlightthickness=1,padx=12,pady=9)
        bar.place(relx=.975,rely=.975,anchor="se")
        w.bind("<Configure>",lambda e:self.position_panel() if e.widget is w and self.overlay is w else None)
        head=tk.Frame(bar,bg="#100d18");head.pack(fill="x",pady=(0,6))
        grip=tk.Label(head,text="⠿  pixel.",font=("Segoe UI",15,"bold"),bg="#100d18",fg="#c8a6ff",cursor="fleur")
        grip.pack(side="left")
        grip.bind("<ButtonPress-1>",self.panel_drag_start)
        grip.bind("<B1-Motion>",self.panel_drag_move)
        def tool(parent,text,cmd,primary=False):
            return tk.Button(parent,text=text,command=cmd,relief="flat",bd=0,bg="#c8a6ff" if primary else "#251b36",fg="#180c2c" if primary else "#c8a6ff",activebackground="#ddc5ff" if primary else "#473164",activeforeground="#180c2c" if primary else "white",font=("Segoe UI",10,"bold" if primary else "normal"),padx=9,pady=5)
        self.cancel_button=tool(head,"Cancel",self.cancel)
        self.cancel_button.pack(side="right")
        self.overlay_off=tool(head,"OFF",self.stop_activity)
        self.overlay_off.pack(side="right",padx=3)
        self.overlay_exit=tool(head,"Exit",self.close)
        self.overlay_exit.pack(side="right",padx=3)
        self.tools_menu=tk.Menu(head,tearoff=False,bg="#251b36",fg="#c8a6ff",activebackground="#473164",activeforeground="white")
        self.tools_menu.add_command(label='Eraser — remove mark',command=self.toggle_eraser)
        self.tools_menu.add_command(label='Undo / restore   Ctrl+Z',command=self.undo)
        self.tools_menu.add_command(label='Grid',command=self.toggle_grid)
        self.tools_menu.add_command(label='Ruler (pixels)',command=self.toggle_ruler)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label='Voice',command=self.start_voice)
        self.tools_menu.add_command(label='Cancel   Esc',command=self.cancel)
        gear=tool(head,"⚙",lambda:self.tools_menu.tk_popup(gear.winfo_rootx(),gear.winfo_rooty()+gear.winfo_height()))
        gear.pack(side="right",padx=5)
        top=tk.Frame(bar,bg="#100d18");top.pack(fill="x")
        meter=tk.Frame(top,bg="#251b36",padx=7,pady=4);meter.pack(side="left",padx=(0,8))
        self.ind=tk.StringVar(value='Draw and speak · release Ctrl or Send' if self.ptt_active else 'Draw and speak · Send marked context')
        self.rec_label=tk.Label(meter,text="● 00:00",fg="#b5a5cf",bg="#251b36",font=("Segoe UI",10,"bold"),width=9)
        self.rec_label.pack(side="left")
        self.level=LevelMeter(meter);self.level.pack(side="left",padx=(3,0))
        self.stop_rec_button=tool(top,"Stop REC",self.stop_voice)
        self.stop_rec_button.config(state="disabled")
        self.stop_rec_button.pack(side="left",padx=(0,5))
        self.count=tk.StringVar(value='0 marks')
        tk.Label(top,textvariable=self.count,fg="#b5a5cf",bg="#100d18",font=("Segoe UI",10),width=9).pack(side="left")
        self.pencil_button=tool(top,"✎",self.compact_panel);self.pencil_button.pack(side="left",padx=5)
        self.active_send=tool(top,'➤  Send',self.finish_for_chat,True);self.active_send.pack(side="right")
        self.panel_hint=tk.Label(bar,textvariable=self.ind,bg="#100d18",fg="#b5a5cf",font=("Segoe UI",9),anchor="w")
        self.panel_hint.pack(fill="x",pady=(5,0))
        bottom=self.panel_bottom=tk.Frame(bar,bg="#100d18");bottom.pack(fill="x",pady=(6,0))
        self.note_index=tk.StringVar(value='General')
        self.stroke_text=tk.StringVar(value="")
        self.note_select=ttk.Combobox(bottom,textvariable=self.note_index,values=['General'],state="readonly",width=9)
        self.note_select.pack(side="left",padx=(0,5))
        self.note_select.bind("<<ComboboxSelected>>",self.select_note)
        self.stroke_text.trace_add("write",self.store_note)
        self.note_entry=tk.Entry(bottom,textvariable=self.stroke_text,width=36,font=("Segoe UI",12),bg="#251b36",fg="#f8fafc",insertbackground="white",relief="flat",highlightthickness=1,highlightbackground="#4a5665",highlightcolor="#7faed6")
        self.note_entry.pack(side="left",fill="x",expand=True,padx=(0,9),ipady=7)
        tool(bottom,'Eraser',self.toggle_eraser).pack(side="left",padx=3)
        if self.radio_compact:
            bottom.pack_forget()
        else:self.radio_compact=False
        self.root.after_idle(lambda:self.position_panel() if self.overlay is w else None)
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<B1-Motion>",self.motion)
        self.canvas.bind("<ButtonRelease-1>",self.release)
        w.bind("<Escape>",lambda e:self.cancel())
        w.bind("<F8>",lambda e:self.stop_voice())
        w.bind("<Return>",lambda e:self.finish())
        w.bind("<Control-z>",lambda e:self.undo())
        w.protocol("WM_DELETE_WINDOW",self.cancel)
        if not testing:
            self.canvas.focus_force()
    def store_note(self,*args):
        if not self.session:return
        value=self.stroke_text.get()
        selected=self.note_index.get()
        if selected=='General':self.note.set(value)
        else:
            try:self.session.spans[int(selected)-1]["text"]=value[:4000]
            except (ValueError,IndexError):pass
    def select_note(self,event=None):
        if not self.session:return
        selected=self.note_index.get()
        value=self.note.get() if selected=='General' else self.session.spans[int(selected)-1].get("text","")
        self.stroke_text.set(value)
    def sync_note_select(self,select=None):
        values=['General']+[str(i+1) for i in range(len(self.session.spans))]
        self.note_select.config(values=values)
        if select is not None:self.note_index.set(str(select))
        if self.note_index.get() not in values:self.note_index.set(values[-1])
        self.select_note()
    def start_voice(self):
        if self.rec or not self.session or not self.armed:return
        if self.session.audio_start is not None:
            self.ind.set("Recording already stopped; start a new task for another take.")
            return
        try:
            if self.mic.get() not in self.mic_choices:raise OSError('Choose a microphone')
            device=self.inputs[self.mic_choices.index(self.mic.get())][0]
            r=Recorder(device);r.start();self.rec=r
            self.session.mark_audio()
            self.stop_rec_button.config(state="normal",bg="#9a3412",fg="white")
            self.rec_label.config(text="● 00:00",fg="#ef5555",bg="#251b36")
            self.ind.set('Release Ctrl or Send' if self.ptt_active else 'Draw and speak · Send marked context')
            beep("start")
            self.update_meter(r)
        except Exception as e: self.ind.set('Microphone unavailable');self.rec_label.config(text='ERROR',bg="#9a3412")
    def stop_voice(self):
        # Stop is independent of geometry validation and package creation.
        self.ptt_active=False
        if not self.rec:return True
        rec=self.rec
        try:
            self.audio=rec.stop()
            if self.audio is None:
                self.audio_warning="No microphone audio recorded."
        except Exception as e:
            self.audio_warning="Audio recording error: "+str(e)[:80]
            try:rec.close()
            except Exception as cleanup:
                self.ind.set("Microphone stop failed: "+str(cleanup)[:80])
                self.rec_label.config(text="ERROR",bg="#9a3412")
                return False
        self.rec=None
        beep("stop")
        self.stop_rec_button.config(state="disabled",bg="#251b36",fg="#c8a6ff")
        self.rec_label.config(text="REC OFF",fg="#b5a5cf",bg="#251b36")
        self.level.set(0)
        self.ind.set("Recording stopped. Mark areas or finish.")
        return True
    def update_meter(self,r):
        if self.rec is not r or self.overlay is None:return
        try:
            self.meter_peak=max(r.meter(),int(self.meter_peak*.7))
            self.level.set(min(100,100*self.meter_peak/600))
            elapsed=(self.session.ms()-self.session.audio_start)//1000
            self.rec_label.config(text=f"● {elapsed//60:02d}:{elapsed%60:02d}",fg="#ef5555")
            if elapsed>=3 and self.meter_peak<20:self.ind.set('Low signal')
            else:self.ind.set('Release Ctrl' if self.ptt_active else 'Enter — finish')
            if elapsed>=600:
                self.stop_voice();return
        except Exception as e:
            self.ind.set('Microphone error: '+str(e)[:50])
            self.rec_label.config(text='ERROR',bg="#9a3412")
            return
        self.root.after(100,self.update_meter,r)
    def show_pointer(self,e):
        self.canvas.coords(self.arrow_id,e.x-2,e.y-1)
        self.canvas.itemconfigure(self.arrow_id,state="normal")
        self.canvas.tag_raise("cursor_arrow")
    def marker(self,point,index):
        x,y,r=badge_xy(point,self.session.drawing.original.size,index)
        self.canvas.create_oval(x-r,y-r,x+r,y+r,fill="#d92332",outline="white",width=2,tags=("ink","number"))
        self.canvas.create_text(x,y,text=str(index),font=("Segoe UI",11,"bold"),fill="white",tags=("ink","number"))
        self.canvas.tag_raise("number")
        self.canvas.tag_raise("cursor_arrow")
    def toggle_eraser(self):
        self.erasing=not self.erasing;self.ruler_on=False
        self.ind.set('Eraser: click a mark' if self.erasing else 'Drawing')
    def toggle_grid(self):
        self.grid_on=not self.grid_on
        self.canvas.delete("grid_tool")
        if self.grid_on:
            w,h=self.session.drawing.original.size
            for x in range(0,w,100):self.canvas.create_line(x,0,x,h,fill="#8b9bb1",stipple="gray50",tags="grid_tool")
            for y in range(0,h,100):self.canvas.create_line(0,y,w,y,fill="#8b9bb1",stipple="gray50",tags="grid_tool")
            self.canvas.tag_lower("grid_tool","ink") if self.canvas.find_withtag("ink") else self.canvas.tag_raise("grid_tool","frame")
            self.canvas.tag_raise("cursor_arrow")
    def toggle_ruler(self):
        self.ruler_on=not self.ruler_on;self.erasing=False
        self.canvas.delete("ruler_tool")
        self.ind.set('Ruler: drag between points' if self.ruler_on else 'Drawing')
    def erase_at(self,x,y):
        from math import hypot
        best=(20,None)
        for i,s in enumerate(self.session.spans):
            pts=s["points"]
            bx,by,_=badge_xy(pts[0],self.session.drawing.original.size,i+1)
            d=hypot(x-bx,y-by)
            for a,b in zip(pts,pts[1:]):
                ax,ay=a[:2];dx=b[0]-ax;dy=b[1]-ay
                t=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/max(1,dx*dx+dy*dy)))
                d=min(d,hypot(x-ax-t*dx,y-ay-t*dy))
            d=min(d,hypot(x-pts[0][0],y-pts[0][1]))
            if d<best[0]:best=(d,i)
        if best[1] is not None:
            self.session.erase(best[1]);self.redraw_ink()
            self.ind.set('Mark removed · Ctrl+Z to restore')
            return True
        return False
    def press(self,e):
        self.show_pointer(e)
        if self.erasing:self.erase_at(e.x,e.y);return
        if self.ruler_on:
            self.ruler_start=(e.x,e.y);self.canvas.delete("ruler_tool");return
        if self.voice.get() and self.session.audio_start is None: self.start_voice()
        self.session.begin(e.x,e.y)
        self.count.set(f"{len(self.session.spans)+1} marks")
        self.last=self.session.drawing.point(e.x,e.y)
        x,y=self.last
        self.canvas.create_oval(x-3,y-3,x+3,y+3,fill="#ff453a",outline="",tags="ink")
        self.marker(self.last,len(self.session.spans)+1)
    def motion(self,e):
        self.show_pointer(e)
        if self.erasing:return
        if self.ruler_on:
            if getattr(self,"ruler_start",None):
                from math import hypot
                x,y=self.ruler_start;self.canvas.delete("ruler_tool")
                self.canvas.create_line(x,y,e.x,e.y,fill="#b799ff",width=2,tags="ruler_tool")
                self.canvas.create_text((x+e.x)/2,(y+e.y)/2-15,text=f"{hypot(e.x-x,e.y-y):.1f} px",fill="#f8fafc",font=("Segoe UI",12,"bold"),tags="ruler_tool")
            return
        if self.last is None:return
        self.session.move(e.x,e.y)
        p=self.session.drawing.point(e.x,e.y)
        self.canvas.create_line(*self.last,*p,fill="#ff453a",width=5,capstyle="round",tags="ink")
        self.canvas.tag_raise("number")
        self.canvas.tag_raise("cursor_arrow")
        self.last=p
    def release(self,e):
        if self.erasing:return
        if self.ruler_on:self.motion(e);self.ruler_start=None;return
        self.motion(e);self.session.end();self.last=None
        self.sync_note_select(len(self.session.spans) if self.session.spans else 'General')
        if self.panel_bottom.winfo_manager():self.note_entry.focus_set()
    def undo(self):
        self.session.undo();self.redraw_ink()
    def redraw_ink(self):
        self.last=None;self.canvas.delete("ink")
        for s in self.session.drawing.strokes:
            x,y=s.points[0]
            self.canvas.create_oval(x-3,y-3,x+3,y+3,fill=s.color,outline="",tags="ink")
            if len(s.points)>1:self.canvas.create_line(*[v for p in s.points for v in p],fill=s.color,width=s.width,capstyle="round",joinstyle="round",tags="ink")
        for i,s in enumerate(self.session.spans,1):self.marker(s["points"][0],i)
        self.count.set(f"{len(self.session.spans)} marks")
        self.sync_note_select()
    def dismiss(self):
        if self.overlay:self.overlay.destroy()
        self.overlay=None;self.session=None;self.last=None
        self.ptt_active=False;self.helper_capture=False;self.triple.reset();self.root.deiconify();self.place_bottom()
    def cancel(self):
        if self.rec:
            try:self.rec.close()
            except Exception as e:
                self.ind.set("Cancel failed: "+str(e)[:80]+"; try OFF or Exit.")
                return
            self.rec=None
            beep("stop")
        self.grab_token=None;self.busy=False
        self.dismiss()
        errors=self.clear_result()
        self.status.set('Cancelled. Nothing sent.' if not errors else 'Cleanup failed: '+'; '.join(errors))
    def chat_target(self):
        result=subprocess.run([str(ROOT/"ChatSend.exe"),"--target"],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=6,creationflags=subprocess.CREATE_NO_WINDOW)
        target=result.stdout.strip()
        if result.returncode or not re.fullmatch(r"\d+\|https://chatgpt\.com/c/[^\s]+",target):
            raise ValueError("Open one ChatGPT conversation in Chrome.")
        return target
    def finish_for_chat(self):
        self.chat_destination=None
        try:self.chat_destination=self.chat_target()
        except Exception:pass
        self.send_after_finish=True
        self.finish()
    def finish(self):
        if not self.session:return
        if not self.stop_voice():
            self.send_after_finish=False
            return
        self.session.end()
        self.last=None
        if not self.session.spans and not self.session.pointer and not self.note.get().strip() and not self.audio:
            self.ind.set("Nothing recorded. Draw, point or type a command.")
            self.send_after_finish=False
            return
        audio_warning=self.audio_warning
        if audio_warning:
            self.session.events.append({"type":"audio_error","t_ms":self.session.ms(),"detail":audio_warning})
        self.session.end()
        try:
            folder=self.session.save(self.note.get(),self.audio)
            if not verify(folder):raise ValueError('Package validation failed')
        except Exception as e:
            self.ind.set('Save error')
            self.rec_label.config(text='ERROR',bg="#9a3412")
            self.panel_hint.pack(fill="x")
            self.panel_bottom.pack(fill="x")
            self.position_panel()
            messagebox.showerror("SMART PIXEL",'Could not save. Drawing remains open. Retry Send or press Esc.\n'+str(e)[:180],parent=self.overlay)
            return
        self.result_folder=folder
        self.main_count.set(f"{len(self.session.spans)} marks")
        self.send_button.config(state="normal")
        self.image_button.config(state="normal")
        self.edit_button.config(state="normal")
        self.result_text=(folder/"prompt.txt").read_text(encoding="utf-8").strip()
        self.copy_button.config(state="normal" if self.result_text else "disabled")
        self.dismiss()
        if audio_warning:self.status.set(audio_warning+' Drawing saved. Edit the text for each mark.')
        else:self.status.set('Task saved. Send to ChatGPT.')
        if self.audio:
            with wave.open(str(self.audio),"rb") as w:
                short=w.getnframes()<w.getframerate()*0.8
            if short:
                self.status.set('Recording under 0.8 s. Drawing saved without transcription.')
                if self.send_after_finish:self.send_to_chat()
            else:self.transcribe(folder)
        elif self.send_after_finish:self.send_to_chat()
    def transcribe(self,folder):
        try:
            self.log=(folder/"transcription.log").open("wb")
            self.proc=subprocess.Popen([os.environ.get("PIXEL_PYTHON",str(Path(sys.executable).with_name("python.exe"))),"-B",str(ROOT/"transcribe.py"),str(folder)],
                cwd=ROOT,stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            self.capture_button.config(state="disabled")
            self.send_button.config(state="disabled")
            self.ready_label.config(text="●  ASR",fg="#b799ff")
            self.status.set('Transcribing locally…')
            self.root.after(200,self.check_transcript,folder)
        except Exception as e:
            if getattr(self,"log",None):self.log.close()
            self.send_button.config(state="normal")
            self.status.set('Audio saved; transcription: '+str(e))
    def check_transcript(self,folder):
        if self.closing or not self.armed or self.proc is None or self.result_folder!=folder:return
        rc=self.proc.poll()
        if rc is None:self.root.after(200,self.check_transcript,folder);return
        self.log.close();self.proc=None
        self.send_button.config(state="normal")
        self.ready_label.config(text='●  Ready' if self.armed else "●  OFF",fg="#b5a5cf")
        self.capture_button.config(state="normal" if self.armed else "disabled")
        if not self.armed:
            self.status.set('OFF — capture disabled')
            return
        try:
            if rc!=0: raise ValueError("ASR failed")
            packet=read_packet(folder)
            if packet.get("speech_requires_review"):
                self.status.set('Mark removed. Review remaining text.')
                self.edit_notes()
                return
            spoken=packet["speech"].strip()
            if spoken:
                numbered="\n".join(f'{g["index"]}. {g["text"]}' for g in packet["commands"] if g["text"])
                self.result_text="\n".join(filter(None,[self.result_text,spoken,('Approximate timing by mark:\n'+numbered) if numbered else ""]))
                self.copy_button.config(state="normal")
                self.preview.config(text=spoken[:380]+("…" if len(spoken)>380 else ""))
                self.place_bottom()
                self.status.set('Task ready. Press Send.')
            else:
                self.status.set('Speech not recognized. Drawing ready to send.')
        except Exception:
            self.status.set('Audio saved; transcription failed.')
        if self.send_after_finish:self.send_to_chat()
    def send_to_chat(self):
        """Send only the explicitly requested local reference to the verified Chrome conversation."""
        if not self.armed or self.proc or self.send_job or not self.result_folder or (self.review and self.review.winfo_exists()):return
        try:
            folder=self.result_folder.resolve()
            if not self.send_after_finish and self.send_attempted!=folder.name:
                self.chat_destination=None
                try:self.chat_destination=self.chat_target()
                except Exception:pass
            if not verify(folder):raise ValueError('Package validation failed')
            packet=read_packet(folder)
            if packet.get("speech_requires_review"):
                self.status.set('Eraser: review remaining voice commands.')
                self.edit_notes()
                return
            if not packet["speech"].strip() and not packet["note"].strip() and not packet["commands"] and not packet.get("pointer"):
                self.status.set('Nothing to send. Draw, point or type.')
                self.send_after_finish=False
                return
            command="PIXEL: "+folder.name+'. Read only the effective packet using "'+str(ROOT/"edit_packet.py")+'" '+folder.name+'. Do not use the raw transcript or WAV. '
            if packet["intent"]=="auto":
                command+=("Use the current conversation and effective commands to infer whether to answer, edit or animate. "
                          "If visual_context is present, the user authorizes reading only its context_view.png; "
                          "subtract visual_context.origin from command coordinates to locate the marks in that view. "
                          "Use the conversation's source image if available. Do not read the full desktop original.png; "
                          "if broader context is needed ask the user to attach the source image explicitly. "
                          "Preserve untouched areas and create a new result, never overwrite the source. "
                          "If coordinates or intent cannot be resolved, state the uncertainty.")
            elif packet["intent"]=="help":
                command+="Helper mode: answer questions about all numbered regions in original.png using command coordinates; do not edit anything."
            else:command+="Apply the targeted instructions using the source and marks; preserve everything else."
            self.preview.config(text=f"ChatGPT • {len(packet['commands'])} marks • local reference")
            self.root.clipboard_clear();self.root.clipboard_append(command)
            self.root.update_idletasks()
            self.send_after_finish=False
            if self.send_attempted==folder.name:
                self.status.set("Already attempted. Check ChatGPT.")
                return
            target=self.chat_destination
            self.chat_destination=None
            if target is None:
                self.status.set("Not sent. Open ChatGPT and press Send.")
                return
            self.status.set("Sending reference to ChatGPT...")
            self.root.update_idletasks()
            self.send_attempted=folder.name
            self.send_log=ROOT/"temp"/("send-"+folder.name+".log")
            with self.send_log.open("wb") as log:
                self.send_job=subprocess.Popen([str(ROOT/"ChatSend.exe"),"--send",target],stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            self.send_job.stdin.write(command.encode("utf-8"))
            self.send_job.stdin.close()
            self.send_deadline=time.monotonic()+15
            self.send_button.config(state="disabled")
            self.root.after(100,self.check_chat_send)
        except Exception as e:
            self.send_after_finish=False
            self.stop_chat_send()
            self.status.set('Send not confirmed: '+str(e)[:100])
    def stop_chat_send(self):
        job=self.send_job
        self.send_job=None
        if job and job.poll() is None:
            try:job.terminate();job.wait(timeout=1)
            except Exception:
                try:job.kill();job.wait(timeout=1)
                except Exception:pass
    def check_chat_send(self):
        job=self.send_job
        if not job:return
        if not self.armed or self.closing:
            self.stop_chat_send();return
        rc=job.poll()
        if rc is None and time.monotonic()<self.send_deadline:
            self.root.after(100,self.check_chat_send);return
        if rc is None:
            self.stop_chat_send()
            self.status.set("Send timed out. Check ChatGPT; no retry.")
            return
        self.send_job=None
        try:out=self.send_log.read_text(encoding="utf-8",errors="replace").strip()
        except OSError:out=""
        if rc==0 and out.endswith("SENT"):
            self.status.set("Sent to ChatGPT.")
        elif rc==3:
            self.send_attempted=None
            self.send_button.config(state="normal")
            self.status.set("Not sent. "+out.removeprefix("NOT_SENT: ")[:110])
        else:
            self.status.set("Check ChatGPT. Send not confirmed; no retry.")
    def edit_notes(self):
        if not self.armed or not self.result_folder or self.proc:return
        if self.review and self.review.winfo_exists():self.review.lift();return
        folder=self.result_folder
        try:packet=read_packet(folder)
        except Exception as e:self.status.set('Could not open edits: '+str(e));return
        w=self.review=tk.Toplevel(self.root);w.title('PIXEL — commands');w.configure(bg="#100d18");w.attributes("-topmost",True)
        w.geometry("630x480")
        tk.Label(w,text='Mark instructions',font=("Segoe UI",14,"bold"),fg="white",bg="#100d18").pack(anchor="w",padx=16,pady=(14,5))
        tk.Label(w,text='Manual text overrides recognized speech.',fg="#cbd5e1",bg="#100d18").pack(anchor="w",padx=16)
        body=tk.Frame(w,bg="#100d18");body.pack(fill="both",expand=True,padx=16,pady=10)
        cv=tk.Canvas(body,bg="#100d18",highlightthickness=0)
        scroll=ttk.Scrollbar(body,orient="vertical",command=cv.yview);scroll.pack(side="right",fill="y")
        cv.pack(side="left",fill="both",expand=True);cv.configure(yscrollcommand=scroll.set)
        rows=tk.Frame(cv,bg="#100d18");win=cv.create_window((0,0),window=rows,anchor="nw")
        rows.bind("<Configure>",lambda e:cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>",lambda e:cv.itemconfigure(win,width=e.width))
        variables={}
        for item in [{"index":0,"text":packet["note"]}]+packet["commands"]:
            idx=item["index"];v=variables[idx]=tk.StringVar(value=item.get("text",""))
            row=tk.Frame(rows,bg="#100d18");row.pack(fill="x",pady=4)
            tk.Label(row,text='General' if idx==0 else f"№ {idx}",width=8,anchor="w",fg="#e2e8f0",bg="#100d18",font=("Segoe UI",11,"bold")).pack(side="left")
            tk.Entry(row,textvariable=v,font=("Segoe UI",11),bg="#251b36",fg="white",insertbackground="white",relief="flat").pack(side="left",fill="x",expand=True,ipady=6)
        def commit(send=False):
            try:
                save_notes(folder,{i:v.get() for i,v in variables.items()},confirmed=True)
                self.result_text="\n".join(f"{i}. {v.get()}" for i,v in variables.items() if v.get())
                self.copy_button.config(state="normal" if self.result_text else "disabled")
                w.destroy();self.review=None
                self.status.set('Instructions saved.')
                if send:self.send_to_chat()
            except Exception as e:messagebox.showerror("PIXEL",str(e),parent=w)
        bar=tk.Frame(w,bg="#100d18");bar.pack(fill="x",padx=16,pady=(0,14))
        tk.Button(bar,text='Save',command=commit).pack(side="left")
        tk.Button(bar,text='Send',command=lambda:commit(True),bg="#c8a6ff",fg="#180c2c",relief="flat",padx=14,pady=6).pack(side="right")
    def copy_image(self):
        if not self.armed or not self.result_folder:return
        try:
            with Image.open(self.result_folder/"sketch.png") as im:native.clipboard(im,self.root.winfo_id())
            self.status.set('Image copied. Ctrl+V to paste.')
        except Exception as e:self.status.set('Clipboard unavailable: '+str(e))
    def copy_text(self):
        if not self.armed or not self.result_folder:return
        try:
            packet=read_packet(self.result_folder)
            if packet.get("speech_requires_review"):
                self.edit_notes();return
            self.result_text="\n".join(filter(None,[packet["note"],packet["speech"],*[c["text"] for c in packet["commands"]]]))
            if not self.result_text:return
            self.root.clipboard_clear()
            self.root.clipboard_append(self.result_text)
            self.root.update_idletasks()
            self.status.set('Text copied. Ctrl+V in chat.')
        except tk.TclError as e:
            self.status.set('Clipboard unavailable: '+str(e))
    def close(self):
        if self.closing:return
        self.closing=True
        try:
            self.stop_activity()
        finally:
            self.root.destroy()

def main():
    native.dpi_aware()
    root=tk.Tk();Pixel(root);root.mainloop()
if __name__=="__main__":main()
