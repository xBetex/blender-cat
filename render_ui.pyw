"""Cat render: a small window that shows how the Blender renders are going, and starts or stops them.

Double-click to open. It follows any render of rig_model.py, however it was started: the render writes
renders/model/progress_<video>.json after every frame. Closing the window does not stop a render.
Options for tests: --dir FOLDER (instead of renders/model), --args "..." (extra rig_model.py options).
"""
import argparse
import ctypes
import glob
import json
import os
import subprocess
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None                                    # the preview is a little rougher without Pillow

HERE = os.path.dirname(os.path.abspath(__file__))
opt = argparse.ArgumentParser()
opt.add_argument("--dir", default=os.path.join(HERE, "renders", "model"))
opt.add_argument("--args", default="")
opt = opt.parse_args()

BG, CARD, TROUGH, INK, SOFT = "#1f2329", "#292e36", "#3a404a", "#eceef1", "#a3abb6"
AMBER, GREEN = "#d3a850", "#8fae6b"
VIDEOS = [
    dict(key="loop", name="Side view", total=208, minutes=26, file="cat_model_walk", still=27,
         play=[("Play", ""), ("Walk across", "?walk=1")],
         args=["--save", "cat_model_walk.blend"]),
    dict(key="pause", name="Stop and look", total=416, minutes=46, file="cat_model_pause", still=233,
         play=[("Play", "?v=pause")], args=["--pause"]),
    dict(key="sit", name="Sit down", total=520, minutes=60, file="cat_model_sit", still=295,
         play=[("Play", "?v=sit")], args=["--sit"]),
    dict(key="cinematic", name="Cinematic", total=312, minutes=48, file="cat_model_cinematic", still=60,
         play=[("Play", "?v=cinematic")], args=["--cinematic"]),
]
ENCODE_SECONDS = 60
PREVIEW = 200, 112


# ---------------------------------------------------------------- what is going on
def blender_alive(pid):
    """Is this process still running, and is it Blender? (Windows reuses process numbers.)"""
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))
    if not h:
        return False
    code, size, name = ctypes.c_ulong(), ctypes.c_ulong(1024), ctypes.create_unicode_buffer(1024)
    k.GetExitCodeProcess(h, ctypes.byref(code))
    k.QueryFullProcessImageNameW(h, 0, name, ctypes.byref(size))
    k.CloseHandle(h)
    return code.value == 259 and os.path.basename(name.value).lower() == "blender.exe"


def look(v, now=None):
    """The state of one video: stage, frames ready, seconds left, newest frame."""
    now = now or time.time()
    frames = []
    try:
        with os.scandir(os.path.join(opt.dir, v["key"])) as it:
            frames = sorted((e.stat().st_mtime, e.path) for e in it if e.name.startswith("frame_") and e.name.endswith(".png"))
    except OSError:
        pass
    try:
        with open(os.path.join(opt.dir, f"progress_{v['key']}.json")) as fh:
            st = json.load(fh)
    except (OSError, ValueError):
        st = {}
    try:
        video = os.path.getmtime(os.path.join(opt.dir, v["file"] + "_alpha.webm"))
    except OSError:
        video = 0
    newest = frames[-1][0] if frames else 0
    s = dict(ready=min(len(frames), v["total"]), left=None, pid=None, video=video, frame=frames[-1][1] if frames else None,
             reported=st.get("pid"))
    unfinished = st.get("stage") not in (None, "done")
    if unfinished and blender_alive(st.get("pid", 0)):
        s.update(stage=st["stage"], pid=st["pid"])
        if st["stage"] == "building":
            s["ready"] = 0 if not st.get("resume") else s["ready"]
        if st["stage"] == "rendering" and st["done"] >= 2:
            each = (st["last"] - st["started"]) / st["done"]
            s["left"] = max(0, each * (st["todo"] - st["done"]) - (now - st["last"])) + ENCODE_SECONDS
    elif s["ready"] >= v["total"] and (unfinished or video < newest):
        s["stage"] = "unmade"                       # every frame is there, but the videos were not finished
    elif s["ready"] >= v["total"] or not frames and video:
        s["stage"] = "done"
    else:
        s["stage"] = "partial" if frames else "none"
    return s


def find_blender():
    found = glob.glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Blender Foundation", "*", "blender.exe"))
    return max(found, key=os.path.getmtime) if found else None


def reason(log):
    """Why a render stopped: rig_model.py ends with one ERROR line that says so."""
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            said = [line[7:].strip() for line in fh if line.startswith("ERROR: ")]
    except OSError:
        said = []
    return said[-1] if said else "Blender gave no reason."


def clock(t):
    day = "" if time.localtime(t)[:3] == time.localtime()[:3] else time.strftime("%d %b, ", time.localtime(t))
    return day + time.strftime("%H:%M", time.localtime(t))


# ---------------------------------------------------------------- window
class Card(tk.Frame):
    """One video: preview, progress bar, status and buttons."""

    def __init__(self, app, v):
        super().__init__(app.root, bg=CARD)
        self.app, self.v, self.shown, self.state = app, v, None, {}
        self.proc = self.stopped = None
        z = app.z
        self.pic = tk.Label(self, bg=BG, bd=0)
        self.pic.grid(row=0, column=0, rowspan=4, padx=z(12), pady=z(10))
        self.blank = tk.PhotoImage(width=z(PREVIEW[0]), height=z(PREVIEW[1]))
        self.pic.config(image=self.blank)
        self.columnconfigure(1, weight=1)
        head = tk.Frame(self, bg=CARD)
        head.grid(row=0, column=1, sticky="ew", padx=(0, z(16)), pady=(z(8), 0))
        tk.Label(head, text=v["name"], bg=CARD, fg=INK, padx=0, bd=0, font=("Segoe UI Semibold", 13)).pack(side="left")
        self.pct = tk.Label(head, bg=CARD, fg=INK, padx=0, bd=0, font=("Segoe UI Semibold", 13))
        self.pct.pack(side="right")
        self.bar = tk.Canvas(self, height=z(8), bg=TROUGH, highlightthickness=0, bd=0)
        self.bar.grid(row=1, column=1, sticky="ew", padx=(0, z(16)), pady=(z(6), z(6)))
        self.fill = self.bar.create_rectangle(0, 0, 0, z(8), width=0, fill=AMBER)
        self.part = 0
        self.bar.bind("<Configure>", self.draw_bar)
        self.line = tk.Label(self, bg=CARD, fg=SOFT, padx=0, bd=0, font=("Segoe UI", 10), anchor="w", justify="left")
        self.line.grid(row=2, column=1, sticky="ew", padx=(0, z(16)))
        row = tk.Frame(self, bg=CARD)
        row.grid(row=3, column=1, sticky="w", pady=(z(6), z(10)))
        self.main = self.button(row, self.act)
        self.play = [self.button(row, lambda page=page: self.open_player(page)) for _, page in v["play"]]
        for b, (text, _) in zip(self.play, v["play"]):
            b.config(text=text)

    def draw_bar(self, _=None):
        self.bar.coords(self.fill, 0, 0, self.bar.winfo_width() * self.part, self.app.z(8))

    def button(self, row, command):
        z = self.app.z
        b = tk.Button(row, command=command, font=("Segoe UI", 10), bg=TROUGH, fg=INK, activebackground="#4a515d",
                      activeforeground=INK, disabledforeground="#717985", relief="flat", bd=0, padx=z(14), pady=z(4),
                      highlightthickness=1, highlightbackground=CARD, highlightcolor=AMBER, cursor="hand2")
        b.pack(side="left", padx=(0, z(8)))
        return b

    def refresh(self, busy):
        """busy: some video is rendering, so a second one must wait."""
        v, s = self.v, self.state
        stage, n, total = s["stage"], s["ready"], v["total"]
        if self.proc and self.proc.poll() is not None:                      # one we started has ended
            if self.proc.returncode and not self.stopped:
                self.app.say(f"The {v['name'].lower()} stopped: {reason(self.log)}\nFull log: {self.log}")
            self.proc = None
        if self.proc and s["reported"] != self.proc.pid:
            stage = "building"                                              # Blender is still starting up
        part = 1.0 if stage in ("done", "encoding") else n / total
        self.live = stage in ("building", "rendering", "encoding")
        if stage == "building":
            text = "Preparing the cat…"
        elif stage == "rendering":
            text = f"Frame {n} of {total}.  "
            if s["left"] is None:
                text += "Working out the time left…"
            else:
                m = round(s["left"] / 60)
                text += ("Less than a minute left" if m < 1 else f"About {m} min left") + f", ready at {clock(time.time() + s['left'])}"
        elif stage == "encoding":
            text = "All frames are in. Making the videos…"
        elif stage == "done":
            text = f"Finished {clock(s['video'])}"
        elif stage == "partial":
            text = f"{n} of {total} frames ready"
        elif stage == "unmade":
            text = "All frames are ready, but the videos still need to be made"
        else:
            text = "Not rendered yet"
        self.line.config(text=text)
        self.pct.config(text=f"{int(part * 100)}%")
        self.bar.itemconfig(self.fill, fill=GREEN if stage == "done" else AMBER)
        self.part = part
        self.draw_bar()
        if self.live:
            self.main.config(text="Stop", state="normal" if s["pid"] or self.proc else "disabled")
        else:
            self.main.config(text={"partial": "Continue", "unmade": "Make videos", "none": "Render"}.get(stage, "Render again"),
                             state="disabled" if busy else "normal")
        for b in self.play:
            b.config(state="normal" if s["video"] else "disabled")
        still = os.path.join(opt.dir, v["key"], "frame_%04d.png" % v["still"])
        self.preview(s["frame"] if self.live or not os.path.exists(still) else still)

    def preview(self, path):
        try:
            tag = path and (path, os.path.getmtime(path))
            if not tag or tag == self.shown:
                return
            w, h = (self.app.z(n) for n in PREVIEW)
            if Image:
                im = Image.open(path).convert("RGBA")
                back = Image.new("RGBA", im.size, BG)
                back.alpha_composite(im)
                self.image = ImageTk.PhotoImage(back.convert("RGB").resize((w, h), Image.LANCZOS))
            else:
                im = tk.PhotoImage(file=path)
                self.image = im.subsample(max(1, round(im.width() / w)))
            self.pic.config(image=self.image)
            self.shown = tag
        except (OSError, SyntaxError, ValueError, tk.TclError):
            pass                                                            # still being written: next time

    def act(self):
        v, name = self.v, self.v["name"].lower()
        if self.live:
            if messagebox.askokcancel("Stop the render", f"Stop rendering the {name}?\n\nThe finished frames are kept, "
                                      "and Continue picks up from there.", parent=self.app.root):
                self.stopped = True
                now = look(v)
                if now["pid"]:
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(now["pid"])], creationflags=0x08000000)
                elif self.proc:
                    self.proc.kill()
            return
        job = {"partial": ["--render", "--resume"], "unmade": ["--encode-only"]}.get(self.state["stage"], ["--render"])
        if self.state["stage"] == "done" and not messagebox.askokcancel(
                "Render again", f"Render the {name} again? It takes about {v['minutes']} minutes.\n\nThe current video "
                "stays in place until the new one is ready.", parent=self.app.root):
            return
        exe = find_blender()
        if not exe:
            self.app.say("Blender was not found in Program Files.")
            return
        os.makedirs(opt.dir, exist_ok=True)
        self.log = os.path.join(opt.dir, f"progress_{v['key']}.log")
        cmd = [exe, "-b", "--python-exit-code", "1", "-P", os.path.join(HERE, "rig_model.py"), "--", *job, "--out", opt.dir, *v["args"], *opt.args.split()]
        with open(self.log, "w") as fh:
            self.proc = subprocess.Popen(cmd, cwd=HERE, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         creationflags=0x08000000)          # no console window
        self.stopped = False
        self.app.say("")
        self.app.tick(again=False)

    def open_player(self, page):
        url = "file:///" + os.path.join(HERE, "play.html").replace("\\", "/") + page
        for root in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
            chrome = os.path.join(root, "Google", "Chrome", "Application", "chrome.exe")
            if os.path.exists(chrome):
                subprocess.Popen([chrome, f"--app={url}", "--window-size=1280,720"])
                return
        webbrowser.open(url)


class App:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)                  # sharp text on scaled screens
        except (AttributeError, OSError):
            pass
        self.root = root = tk.Tk()
        scale = root.winfo_fpixels("1i") / 96
        self.z = lambda px: round(px * scale)
        root.title("Cat render")
        root.configure(bg=BG)
        root.minsize(self.z(620), 0)
        self.cards = [Card(self, v) for v in VIDEOS]
        for c in self.cards:
            c.pack(fill="x", padx=self.z(14), pady=(self.z(10), 0))
        self.note = tk.Label(root, bg=BG, fg=SOFT, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=self.z(590))
        self.note.pack(fill="x", padx=self.z(16), pady=self.z(8))
        self.message = ""
        root.update_idletasks()
        w, h = self.z(640), root.winfo_reqheight()
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{max(0, (root.winfo_screenheight() - h) // 3)}")
        root.resizable(True, False)
        self.tick()

    def say(self, text):
        self.message = text

    def tick(self, again=True):
        for c in self.cards:
            c.state = look(c.v)
        busy = [c for c in self.cards if c.state["stage"] in ("building", "rendering", "encoding") or c.proc]
        for c in self.cards:
            c.refresh(any(b is not c for b in busy))
        live = [c for c in self.cards if c.live]
        self.root.title(f"{live[0].pct['text']} {live[0].v['name']} · Cat render" if live else "Cat render")
        self.note.config(text=self.message or ("You can close this window and the render keeps going. While it is open, "
                                               "it keeps the PC awake." if live else "One video renders at a time."))
        self.root.update_idletasks()                                        # a longer message needs a taller window
        if self.root.winfo_height() != self.root.winfo_reqheight():
            self.root.geometry(f"{max(self.root.winfo_width(), self.z(620))}x{self.root.winfo_reqheight()}")
        # ask Windows not to sleep while a render is running (undone when it ends or the window closes)
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if live else 0x80000000)
        if again:
            self.root.after(1000, self.tick)


if __name__ == "__main__":
    App().root.mainloop()
