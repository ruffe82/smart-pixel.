"""SMART PIXEL desktop prototype, manually started, no cloud or auto-start."""
import os, sys, time, tkinter as tk, subprocess, json, wave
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
        (ROOT/"temp").mkdir(exist_ok=True)
        (ROOT/"sessions").mkdir(exist_ok=True)
        self.root.title("SMART PIXEL")
        self.root.configure(bg="#100d18")
        self.root.resizable(False,False)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost",True)
        self.armed=True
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
        self.last=None
        self.triple=TripleClick()
        self.hot=False
        self.voice=tk.BooleanVar(value=True)
        self.middle=tk.BooleanVar(value=False)
        self.mode=tk.StringVar(value="radio")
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
        self.status=tk.StringVar(value="Правый Ctrl — удерживай, говори, показывай.")
        shell=tk.Frame(root,bg="#100d18",padx=12,pady=9)
        shell.pack(fill="both",expand=True)
        header=tk.Frame(shell,bg="#100d18");header.pack(fill="x",pady=(0,7))
        title=tk.Label(header,text="⠿  pixel.",font=("Segoe UI",15,"bold"),fg="#f1f5f9",bg="#100d18",cursor="fleur")
        title.pack(side="left")
        title.bind("<ButtonPress-1>",self.root_drag_start)
        title.bind("<B1-Motion>",self.root_drag_move)
        def action(parent,text,cmd,primary=False,**kw):
            return tk.Button(parent,text=text,command=cmd,relief="flat",bd=0,bg="#c8a6ff" if primary else "#251b36",fg="#180c2c" if primary else "#c8a6ff",activebackground="#ddc5ff" if primary else "#473164",activeforeground="#180c2c" if primary else "white",disabledforeground="#788491",font=("Segoe UI",10,"bold" if primary else "normal"),padx=10,pady=5,**kw)
        action(header,"×",self.close).pack(side="right")
        self.power=action(header,"● ON",self.toggle);self.power.config(fg="#c8a6ff",width=7);self.power.pack(side="right",padx=5)
        settings=tk.Frame(shell,bg="#100d18")
        def settings_toggle():
            if settings.winfo_manager():settings.pack_forget()
            else:settings.pack(fill="x",pady=(8,0))
            self.place_bottom()
        action(header,"⚙",settings_toggle).pack(side="right",padx=2)
        bar=tk.Frame(shell,bg="#100d18");bar.pack(fill="x")
        self.ready_label=tk.Label(bar,text="●  Готов",font=("Segoe UI",10),bg="#251b36",fg="#b5a5cf",padx=10,pady=7,width=11)
        self.ready_label.pack(side="left",padx=(0,8))
        self.main_count=tk.StringVar(value="0 штр.")
        tk.Label(bar,textvariable=self.main_count,font=("Segoe UI",10),bg="#100d18",fg="#b5a5cf",width=8).pack(side="left")
        self.edit_button=action(bar,"✎",self.edit_notes,state="disabled");self.edit_button.pack(side="left",padx=(5,5))
        self.send_button=action(bar,"➤  Отправить",self.send_to_chat,True,state="disabled");self.send_button.pack(side="right",padx=(5,0))
        tk.Label(shell,textvariable=self.status,wraplength=390,anchor="w",justify="left",font=("Segoe UI",9),fg="#b5a5cf",bg="#100d18").pack(fill="x",pady=(7,0))
        self.preview=tk.Label(settings,text="",wraplength=390,anchor="w",justify="left",bg="#100d18",fg="#c8a6ff",font=("Segoe UI",10))
        self.preview.pack(fill="x")
        modes=tk.Frame(settings,bg="#100d18");modes.pack(fill="x",pady=4)
        for label,value in (("Текст","text"),("Рация","radio")):
            tk.Radiobutton(modes,text=label,value=value,variable=self.mode,indicatoron=False,width=8,padx=6,pady=5,selectcolor="#5d3988",bg="#251b36",fg="white",activebackground="#5d3988",activeforeground="white",relief="flat",bd=0,font=("Segoe UI",10),command=self.mode_hint).pack(side="left",padx=2)
        self.capture_button=action(modes,"Показать",self.capture);self.capture_button.pack(side="left",padx=4)
        copies=tk.Frame(settings,bg="#100d18");copies.pack(fill="x",pady=4)
        self.image_button=action(copies,"Кадр",self.copy_image,state="disabled");self.image_button.pack(side="left",padx=4)
        self.copy_button=action(copies,"Текст",self.copy_text,state="disabled");self.copy_button.pack(side="left",padx=4)
        ttk.Combobox(settings,textvariable=self.mic,values=self.mic_choices,state="readonly",width=38).pack(anchor="w",pady=5)
        self.mode_hint()
        self.restore_last_result()
        self.place_bottom()
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.root.after(25,self.poll)
    def restore_last_result(self):
        try:
            folders=sorted((d for d in (ROOT/"sessions").iterdir() if not d.name.startswith(".") and (d/"context.json").exists()),key=lambda d:(d/"context.json").stat().st_mtime,reverse=True)
            for f in folders:
                m=json.loads((f/"context.json").read_text(encoding="utf-8"))
                if m.get("size")==[160,90]:continue
                if not verify(f):continue
                self.result_folder=f
                self.main_count.set(f"{len(m['commands'])} штр.")
                packet=read_packet(f)
                self.result_text="\n".join(filter(None,[packet["note"],packet["speech"],*[c["text"] for c in packet["commands"] if c["text"]]]))
                if packet["intent"]=="help":self.main_count.set("Helper")
                self.image_button.config(state="normal")
                self.edit_button.config(state="normal")
                self.send_button.config(state="normal")
                self.copy_button.config(state="normal" if self.result_text else "disabled")
                break
        except Exception:pass
    def mode_hint(self):
        if self.hook_error:self.status.set("Правый Ctrl недоступен; Ctrl+Alt+J — запасной вызов.")
        elif self.armed:self.status.set("Правый Ctrl — правка · два нажатия — Helper" if self.mode.get()=="radio" else "Правый Ctrl · покажи · введи текст или голос · Enter")
    def toggle(self):
        self.armed=not self.armed; self.triple.reset();self.gesture.reset();self.helper_capture=False
        self.ptt.enabled=self.armed and bool(self.ptt.handle)
        if not self.armed and self.overlay:self.cancel()
        self.power.config(text="● ON" if self.armed else "○ OFF",fg="#c8a6ff" if self.armed else "#b5a5cf")
        self.ready_label.config(text="●  Готов" if self.armed else "●  OFF")
        self.capture_button.config(state="normal" if self.armed and not self.proc else "disabled")
        if not self.armed and self.proc and self.proc.poll() is None:
            self.proc.terminate()
        if self.armed:self.mode_hint()
        else:self.status.set("OFF — захват отключён")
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
        self.root.after(25,self.poll)
    def handle_gesture(self,action):
        if action=="release" and self.ptt_active:
            if self.overlay:self.finish()
            else:self.ptt_active=False;self.busy=False;self.grab_token=None;self.root.deiconify()
        if action not in ("hold","helper"):return
        if not self.armed or self.busy or self.overlay or self.proc or (self.review and self.review.winfo_exists()):return
        self.helper_capture=action=="helper"
        self.ptt_active=action=="hold" and self.mode.get()=="radio"
        self.capture()
    def capture(self):
        if not self.armed or self.busy or self.overlay is not None or self.proc or (self.review and self.review.winfo_exists()): return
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
            if self.ptt_active or self.session.mode=="helper":self.start_voice()
        except Exception as e:
            self.status.set("Ошибка захвата: "+str(e));self.root.deiconify()
        finally: self.busy=False
    def open_frame(self,image,origin=(0,0),testing=False):
        self.session=CommandSession(image,origin)
        self.session.mode="helper" if self.helper_capture else self.mode.get()
        self.helper_capture=False
        self.meter_peak=0
        self.erasing=False;self.grid_on=False;self.ruler_on=False
        self.audio=None;self.rec=None;self.last=None;self.send_after_finish=False
        w=self.overlay=tk.Toplevel(self.root)
        w.title("SMART PIXEL — стоп-кадр")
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
        grip=tk.Label(head,text="⠿  helper." if self.session.mode=="helper" else "⠿  pixel.",font=("Segoe UI",15,"bold"),bg="#100d18",fg="#c8a6ff",cursor="fleur")
        grip.pack(side="left")
        grip.bind("<ButtonPress-1>",self.panel_drag_start)
        grip.bind("<B1-Motion>",self.panel_drag_move)
        def tool(parent,text,cmd,primary=False):
            return tk.Button(parent,text=text,command=cmd,relief="flat",bd=0,bg="#c8a6ff" if primary else "#251b36",fg="#180c2c" if primary else "#c8a6ff",activebackground="#ddc5ff" if primary else "#473164",activeforeground="#180c2c" if primary else "white",font=("Segoe UI",10,"bold" if primary else "normal"),padx=9,pady=5)
        tool(head,"×",self.cancel).pack(side="right")
        self.tools_menu=tk.Menu(head,tearoff=False,bg="#251b36",fg="#c8a6ff",activebackground="#473164",activeforeground="white")
        self.tools_menu.add_command(label="Ластик — удалить команду",command=self.toggle_eraser)
        self.tools_menu.add_command(label="Вернуть / отменить   Ctrl+Z",command=self.undo)
        if self.session.mode!="helper":
            self.tools_menu.add_command(label="Сетка",command=self.toggle_grid)
            self.tools_menu.add_command(label="Рулетка (пиксели)",command=self.toggle_ruler)
        self.tools_menu.add_separator()
        self.tools_menu.add_command(label="Голос",command=self.start_voice)
        self.tools_menu.add_command(label="Отмена   Esc",command=self.cancel)
        gear=tool(head,"⚙",lambda:self.tools_menu.tk_popup(gear.winfo_rootx(),gear.winfo_rooty()+gear.winfo_height()))
        gear.pack(side="right",padx=5)
        top=tk.Frame(bar,bg="#100d18");top.pack(fill="x")
        meter=tk.Frame(top,bg="#251b36",padx=7,pady=4);meter.pack(side="left",padx=(0,8))
        self.ind=tk.StringVar(value="Обведи область · задай вопрос" if self.session.mode=="helper" else "Отпусти Ctrl" if self.ptt_active else "Enter — готово")
        self.rec_label=tk.Label(meter,text="● 00:00",fg="#b5a5cf",bg="#251b36",font=("Segoe UI",10,"bold"),width=9)
        self.rec_label.pack(side="left")
        self.level=LevelMeter(meter);self.level.pack(side="left",padx=(3,0))
        self.count=tk.StringVar(value="0 штр.")
        tk.Label(top,textvariable=self.count,fg="#b5a5cf",bg="#100d18",font=("Segoe UI",10),width=9).pack(side="left")
        self.pencil_button=tool(top,"✎",self.compact_panel);self.pencil_button.pack(side="left",padx=5)
        self.active_send=tool(top,"➤  Спросить" if self.session.mode=="helper" else "➤  Отправить",self.finish_for_chat,True);self.active_send.pack(side="right")
        self.panel_hint=tk.Label(bar,textvariable=self.ind,bg="#100d18",fg="#b5a5cf",font=("Segoe UI",9),anchor="w")
        self.panel_hint.pack(fill="x",pady=(5,0))
        bottom=self.panel_bottom=tk.Frame(bar,bg="#100d18");bottom.pack(fill="x",pady=(6,0))
        self.note_index=tk.StringVar(value="Общее")
        self.stroke_text=tk.StringVar(value="")
        self.note_select=ttk.Combobox(bottom,textvariable=self.note_index,values=["Общее"],state="readonly",width=9)
        self.note_select.pack(side="left",padx=(0,5))
        self.note_select.bind("<<ComboboxSelected>>",self.select_note)
        self.stroke_text.trace_add("write",self.store_note)
        self.note_entry=tk.Entry(bottom,textvariable=self.stroke_text,width=36,font=("Segoe UI",12),bg="#251b36",fg="#f8fafc",insertbackground="white",relief="flat",highlightthickness=1,highlightbackground="#4a5665",highlightcolor="#7faed6")
        self.note_entry.pack(side="left",fill="x",expand=True,padx=(0,9),ipady=7)
        tool(bottom,"Ластик",self.toggle_eraser).pack(side="left",padx=3)
        if self.session.mode in ("radio","helper") and self.radio_compact:
            bottom.pack_forget()
        else:self.radio_compact=False
        self.root.after_idle(lambda:self.position_panel() if self.overlay is w else None)
        self.canvas.bind("<ButtonPress-1>",self.press)
        self.canvas.bind("<B1-Motion>",self.motion)
        self.canvas.bind("<ButtonRelease-1>",self.release)
        w.bind("<Escape>",lambda e:self.cancel())
        w.bind("<Return>",lambda e:self.finish())
        w.bind("<Control-z>",lambda e:self.undo())
        w.protocol("WM_DELETE_WINDOW",self.cancel)
        if not testing:
            if self.session.mode=="text":self.note_entry.focus_force()
            else:self.canvas.focus_force()
    def store_note(self,*args):
        if not self.session:return
        value=self.stroke_text.get()
        selected=self.note_index.get()
        if selected=="Общее":self.note.set(value)
        else:
            try:self.session.spans[int(selected)-1]["text"]=value[:4000]
            except (ValueError,IndexError):pass
    def select_note(self,event=None):
        if not self.session:return
        selected=self.note_index.get()
        value=self.note.get() if selected=="Общее" else self.session.spans[int(selected)-1].get("text","")
        self.stroke_text.set(value)
    def sync_note_select(self,select=None):
        values=["Общее"]+[str(i+1) for i in range(len(self.session.spans))]
        self.note_select.config(values=values)
        if select is not None:self.note_index.set(str(select))
        if self.note_index.get() not in values:self.note_index.set(values[-1])
        self.select_note()
    def start_voice(self):
        if self.rec or not self.session: return
        try:
            if self.mic.get() not in self.mic_choices:raise OSError("Выбери микрофон")
            device=self.inputs[self.mic_choices.index(self.mic.get())][0]
            r=Recorder(device);r.start();self.rec=r
            self.session.mark_audio()
            self.rec_label.config(text="● 00:00",fg="#ef5555",bg="#251b36")
            self.ind.set("Обведи область · задай вопрос" if self.session.mode=="helper" else "Отпусти Ctrl" if self.ptt_active else "Enter — готово")
            beep("start")
            self.update_meter(r)
        except Exception as e: self.ind.set("Микрофон недоступен");self.rec_label.config(text="ОШИБКА",bg="#9a3412")
    def update_meter(self,r):
        if self.rec is not r or self.overlay is None:return
        try:
            self.meter_peak=max(r.meter(),int(self.meter_peak*.7))
            self.level.set(min(100,100*self.meter_peak/600))
            elapsed=(self.session.ms()-self.session.audio_start)//1000
            self.rec_label.config(text=f"● {elapsed//60:02d}:{elapsed%60:02d}",fg="#ef5555")
            if elapsed>=3 and self.meter_peak<20:self.ind.set("Слабый сигнал")
            else:self.ind.set("Отпусти Ctrl" if self.ptt_active else "Enter — готово")
            if elapsed>=600:
                self.finish();return
        except Exception as e:
            self.ind.set("Ошибка микрофона: "+str(e)[:50])
            self.rec_label.config(text="ОШИБКА",bg="#9a3412")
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
        self.ind.set("Ластик: нажми на штрих" if self.erasing else "Рисование")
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
        self.ind.set("Рулетка: протяни от точки до точки" if self.ruler_on else "Рисование")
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
            self.ind.set("Команда удалена · Ctrl+Z вернуть")
            return True
        return False
    def press(self,e):
        self.show_pointer(e)
        if self.erasing:self.erase_at(e.x,e.y);return
        if self.session.mode=="helper":
            self.session.spans.clear();self.session.drawing.strokes.clear();self.session.history.clear();self.session.erased.clear()
            self.canvas.delete("ink");self.sync_note_select("Общее")
        if self.ruler_on:
            self.ruler_start=(e.x,e.y);self.canvas.delete("ruler_tool");return
        if self.voice.get() and self.session.mode=="radio" and self.session.audio_start is None: self.start_voice()
        self.session.begin(e.x,e.y)
        self.count.set(f"{len(self.session.spans)+1} штр.")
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
        self.sync_note_select("Общее" if self.session.mode=="helper" else len(self.session.spans) if self.session.spans else "Общее")
        if self.session.mode=="text":self.note_entry.focus_set()
    def undo(self):
        self.session.undo();self.redraw_ink()
    def redraw_ink(self):
        self.last=None;self.canvas.delete("ink")
        for s in self.session.drawing.strokes:
            x,y=s.points[0]
            self.canvas.create_oval(x-3,y-3,x+3,y+3,fill=s.color,outline="",tags="ink")
            if len(s.points)>1:self.canvas.create_line(*[v for p in s.points for v in p],fill=s.color,width=s.width,capstyle="round",joinstyle="round",tags="ink")
        for i,s in enumerate(self.session.spans,1):self.marker(s["points"][0],i)
        self.count.set(f"{len(self.session.spans)} штр.")
        self.sync_note_select()
    def dismiss(self):
        if self.overlay:self.overlay.destroy()
        self.overlay=None;self.session=None;self.last=None
        self.ptt_active=False;self.helper_capture=False;self.triple.reset();self.root.deiconify();self.place_bottom()
    def cancel(self):
        if self.rec:
            try:self.rec.close()
            except Exception as e:self.status.set("Ошибка остановки: "+str(e))
            self.rec=None
            beep("stop")
        self.dismiss();self.status.set("Отменено. Ничего не отправлено.")
    def finish_for_chat(self):
        self.send_after_finish=True
        self.finish()
    def finish(self):
        if not self.session:return
        box=None
        if self.session.mode=="helper":
            try:
                self.session.end()
                box=region_box(self.session.spans[-1]["points"],self.session.drawing.original.size)
            except (IndexError,ValueError):
                self.ind.set("Обведи область достаточно большим кругом")
                return
        audio_warning=""
        if self.rec:
            rec=self.rec
            try:
                self.audio=rec.stop()
                if self.audio is None:audio_warning="Микрофон не записал звук."
                else:
                    with wave.open(str(self.audio),"rb") as w:
                        if not w.getnframes():self.audio=None;audio_warning="Микрофон не записал звук."
            except Exception as e:
                self.audio=None;audio_warning="Ошибка записи звука: "+str(e)[:80]
                try:rec.close()
                except Exception:pass
            self.rec=None
            beep("stop")
        if audio_warning:
            self.session.events.append({"type":"audio_error","t_ms":self.session.ms(),"detail":audio_warning})
        self.session.end()
        try:
            target=self.session
            if box is not None:
                target=CommandSession(self.session.drawing.original.crop(box),origin=(box[0]+self.session.origin[0],box[1]+self.session.origin[1]))
                target.mode="helper";target.audio_start=self.session.audio_start
            folder=target.save(self.note.get(),self.audio)
            if not verify(folder):raise ValueError("Ошибка проверки пакета")
        except Exception as e:
            self.ind.set("Ошибка сохранения")
            self.rec_label.config(text="ОШИБКА",bg="#9a3412")
            self.panel_hint.pack(fill="x")
            self.panel_bottom.pack(fill="x")
            self.position_panel()
            messagebox.showerror("SMART PIXEL","Не удалось сохранить. Рисунок остаётся открыт. Повтори «Отправить» или нажми Esc.\n"+str(e)[:180],parent=self.overlay)
            return
        try:
            with Image.open(folder/"sketch.png") as im:native.clipboard(im,self.overlay.winfo_id())
            msg="Кадр в буфере обмена. Ctrl+V для вставки."
        except Exception as e:msg="Кадр сохранён; буфер: "+str(e)
        self.result_folder=folder
        self.main_count.set("Helper" if box is not None else f"{len(self.session.spans)} штр.")
        self.send_button.config(state="normal")
        self.image_button.config(state="normal")
        self.edit_button.config(state="normal")
        self.result_text=(folder/"prompt.txt").read_text(encoding="utf-8").strip()
        self.copy_button.config(state="normal" if self.result_text else "disabled")
        self.dismiss()
        if audio_warning:self.status.set(audio_warning+" Рисунок сохранён. Правки — текст по штрихам.")
        else:self.status.set("Задание сохранено. Отправить → вставить в чат.")
        if self.audio:
            with wave.open(str(self.audio),"rb") as w:
                short=w.getnframes()<w.getframerate()*0.8
            if short:
                self.status.set("Запись короче 0,8 с. Рисунок сохранён без расшифровки.")
                if self.send_after_finish:self.send_to_chat()
            else:self.transcribe(folder)
        elif self.send_after_finish:self.send_to_chat()
    def transcribe(self,folder):
        try:
            self.log=(folder/"transcription.log").open("wb")
            self.proc=subprocess.Popen([sys.executable,"-B",str(ROOT/"transcribe.py"),str(folder)],
                cwd=ROOT,stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            self.capture_button.config(state="disabled")
            self.send_button.config(state="disabled")
            self.ready_label.config(text="●  ASR",fg="#b799ff")
            self.status.set("Локальное распознавание речи…")
            self.root.after(200,self.check_transcript,folder)
        except Exception as e:
            if getattr(self,"log",None):self.log.close()
            self.send_button.config(state="normal")
            self.status.set("Голос сохранён; распознавание: "+str(e))
    def check_transcript(self,folder):
        rc=self.proc.poll()
        if rc is None:self.root.after(200,self.check_transcript,folder);return
        self.log.close();self.proc=None
        self.send_button.config(state="normal")
        self.ready_label.config(text="●  Готов" if self.armed else "●  OFF",fg="#b5a5cf")
        self.capture_button.config(state="normal" if self.armed else "disabled")
        if not self.armed:
            self.status.set("OFF — захват отключён")
            return
        try:
            if rc!=0: raise ValueError("ASR failed")
            transcript=json.loads((folder/"transcription.json").read_text(encoding="utf-8"))
            packet=read_packet(folder)
            if packet.get("speech_requires_review"):
                self.status.set("Команда удалена. Проверь оставшийся текст.")
                self.edit_notes()
                return
            spoken=packet["speech"].strip()
            if spoken:
                numbered="\n".join(f'{g["index"]}. {g["text"]}' for g in packet["commands"] if g["text"])
                self.result_text="\n".join(filter(None,[self.result_text,spoken,("По времени штрихов (приблизительно):\n"+numbered) if numbered else ""]))
                self.copy_button.config(state="normal")
                self.preview.config(text=spoken[:380]+("…" if len(spoken)>380 else ""))
                self.place_bottom()
                self.status.set("Задание готово. Нажми «Отправить».")
            else:
                self.status.set("Речь не распознана. Открой «Правки» — текст по штрихам.")
        except Exception:
            self.status.set("ASR недоступно. Установи локальную модель или открой правки.")
        if self.send_after_finish:self.send_to_chat()
    def send_to_chat(self):
        """Prepare a local-session reference; no network or browser automation."""
        if self.proc or not self.result_folder or (self.review and self.review.winfo_exists()):return
        try:
            folder=self.result_folder.resolve()
            if not verify(folder):raise ValueError("Пакет не прошёл проверку")
            packet=read_packet(folder)
            if packet.get("speech_requires_review"):
                self.status.set("Ластик: проверь оставшиеся голосовые команды.")
                self.edit_notes()
                return
            if not packet["speech"].strip() and any(not c["text"].strip() for c in packet["commands"]):
                self.status.set("Нет речи. Добавь текст к каждому штриху.")
                self.edit_notes()
                return
            if not packet["speech"].strip() and not packet["note"].strip() and not packet["commands"]:
                self.status.set("Команда пуста. Введи общий текст.")
                self.edit_notes()
                return
            from public_handoff import build_prompt
            command=build_prompt(packet)
            self.preview.config(text=command)
            self.root.clipboard_clear();self.root.clipboard_append(command)
            self.root.update_idletasks()
            self.send_after_finish=False
            self.status.set("Текст в буфере. Вставь в ИИ; ⚙ → Кадр для изображения.")
        except Exception as e:self.status.set("Не удалось подготовить отправку: "+str(e)[:100])
    def edit_notes(self):
        if not self.result_folder or self.proc:return
        if self.review and self.review.winfo_exists():self.review.lift();return
        folder=self.result_folder
        try:packet=read_packet(folder)
        except Exception as e:self.status.set("Не удалось открыть правки: "+str(e));return
        w=self.review=tk.Toplevel(self.root);w.title("PIXEL — команды");w.configure(bg="#100d18");w.attributes("-topmost",True)
        w.geometry("630x480")
        tk.Label(w,text="Пояснения к штрихам",font=("Segoe UI",14,"bold"),fg="white",bg="#100d18").pack(anchor="w",padx=16,pady=(14,5))
        tk.Label(w,text="Ручной текст имеет приоритет над распознанной речью.",fg="#cbd5e1",bg="#100d18").pack(anchor="w",padx=16)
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
            tk.Label(row,text="Общее" if idx==0 else f"№ {idx}",width=8,anchor="w",fg="#e2e8f0",bg="#100d18",font=("Segoe UI",11,"bold")).pack(side="left")
            tk.Entry(row,textvariable=v,font=("Segoe UI",11),bg="#251b36",fg="white",insertbackground="white",relief="flat").pack(side="left",fill="x",expand=True,ipady=6)
        def commit(send=False):
            try:
                save_notes(folder,{i:v.get() for i,v in variables.items()},confirmed=True)
                self.result_text="\n".join(f"{i}. {v.get()}" for i,v in variables.items() if v.get())
                self.copy_button.config(state="normal" if self.result_text else "disabled")
                w.destroy();self.review=None
                self.status.set("Пояснения сохранены.")
                if send:self.send_to_chat()
            except Exception as e:messagebox.showerror("PIXEL",str(e),parent=w)
        bar=tk.Frame(w,bg="#100d18");bar.pack(fill="x",padx=16,pady=(0,14))
        tk.Button(bar,text="Сохранить",command=commit).pack(side="left")
        tk.Button(bar,text="Отправить",command=lambda:commit(True),bg="#c8a6ff",fg="#180c2c",relief="flat",padx=14,pady=6).pack(side="right")
    def copy_image(self):
        if not self.result_folder:return
        try:
            with Image.open(self.result_folder/"sketch.png") as im:native.clipboard(im,self.root.winfo_id())
            self.status.set("Кадр в буфере. Ctrl+V для вставки.")
        except Exception as e:self.status.set("Буфер недоступен: "+str(e))
    def copy_text(self):
        if not self.result_text: return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.result_text)
            self.root.update_idletasks()
            self.status.set("Текст скопирован. Ctrl+V в чат.")
        except tk.TclError as e:
            self.status.set("Буфер недоступен: "+str(e))
    def close(self):
        self.ptt.close()
        if self.rec:
            try:self.rec.close()
            except Exception:pass
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        self.root.destroy()

def main():
    native.dpi_aware()
    root=tk.Tk();Pixel(root);root.mainloop()
if __name__=="__main__":main()
