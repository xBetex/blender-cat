"""Cat render: a window that starts, queues, follows and stops everything Blender makes for this project.

Double-click to open. Choose a cat, then ask for a video, a quick preview or four test pictures. One thing renders at a
time; the rest waits in line and starts by itself while this window is open. Closing the window does not stop a render.

It follows any run of rig_model.py, however it was started: a render writes progress_<video>.json into the cat's folder
after every frame, a quick look writes a note, previews/<name>.json:
{"name": "Front swing", "total": 312, "frames": "C:/folder/swing_*.png", "video": "C:/folder/swing.mp4",
"pid": the Blender process}. For quick looks the window counts the frames itself.
Options for tests: --dir FOLDER (instead of renders), --args "..." (extra rig_model.py options).
"""
import argparse
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import time
import tkinter as tk
import webbrowser
from tkinter import font, messagebox, ttk

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None                                    # the pictures are a little rougher without Pillow

HERE = os.path.dirname(os.path.abspath(__file__))
opt = argparse.ArgumentParser()
opt.add_argument("--dir", default=os.path.join(HERE, "renders"))
opt.add_argument("--args", default="")
opt = opt.parse_args()

BG, CARD, TROUGH, INK, SOFT = "#1f2329", "#292e36", "#3a404a", "#eceef1", "#a3abb6"
AMBER, GREEN, GOLD = "#d3a850", "#8fae6b", "#6b5730"
CATS = {"brown": "Brown tabby", "gray": "Gray", "gray-tabby": "Gray tabby", "ginger": "Ginger"}
CLEAN = {"fast": "Faster", "fine": "Finest"}
# Walking across a 1280x720 stream the cat's picture is 640x360, so a smaller one does. More samples keep its whiskers clean.
SIZE = {"stream": "For the stream", "full": "Full"}
PICTURE = {"stream": ((800, 450), 40), "full": ((1280, 720), 20)}                # width and height, and samples
ORBITS = {"swing": "Swing in front", "back": "Round and back", "circle": "Circle"}
QUICK = {"preview": "Quick preview", "pictures": "4 pictures"}
VIDEOS = [                                          # poses: how many frames Blender really has to make, on its own
    dict(key="loop", name="Side view", total=208, poses=156, file="cat_model_walk", still=27,
         play=[("Play", ""), ("Walk across", "walk=1")], args=[]),
    dict(key="pause", name="Stop and look", total=416, poses=407, file="cat_model_pause", still=233,
         play=[("Play", "v=pause"), ("Walk across", "walk=1&stop=look")], args=["--pause"]),
    dict(key="sit", name="Sit down", total=520, poses=520, file="cat_model_sit", still=295,
         play=[("Play", "v=sit"), ("Walk across", "walk=1&stop=sit")], args=["--sit"]),
    dict(key="flop", name="Belly up", total=624, poses=613, file="cat_model_flop", still=383,
         play=[("Play", "v=flop"), ("Walk across", "walk=1&stop=flop")], args=["--flop"]),
    dict(key="box", name="In the box", total=832, poses=790, file="cat_model_box", still=450,
         play=[("Play", "v=box"), ("Walk across", "walk=1&stop=box")], args=["--box"]),
    dict(key="yarn", name="Ball of yarn", total=556, poses=504, file="cat_model_yarn", still=286,
         play=[("Play", "v=yarn"), ("Walk across", "walk=1&stop=yarn")], args=["--yarn"]),
    dict(key="run", name="Run", total=240, poses=30, file="cat_model_run", still=8,
         play=[("Play", "v=run"), ("Chase", "walk=1&stop=chase")], args=["--run"]),
    dict(key="mouse", name="Mouse", total=438, poses=184, file="cat_model_mouse", still=240,
         play=[("Play", "v=mouse"), ("Chase", "walk=1&stop=chase")], args=["--mouse"]),
    dict(key="cinematic", name="Cinematic", total=312, poses=312, file="cat_model_cinematic", still=60,
         play=[("Play", "v=cinematic"), ("Walk across", "walk=1&stop=cinematic")], args=["--cinematic"]),
]
VIDEO = {v["key"]: v for v in VIDEOS}
COUNT = "eleven"                                    # the videos of a cat, with the three cameras of its cinematic
MOUSE = (640, 360), 40, 2.8                         # one mouse for all cats, in one size: its picture is only a part of theirs. Seconds a frame
WIDE, SLOWER = ("box", "yarn"), 1.2                 # these pictures are twice as wide as the cat's, and go by the size of that. They take longer
ROUND_FRAMES = 416                                  # the camera that goes round and back takes longer
WALKS, SHARED = ("loop", "pause", "sit", "flop"), 91        # these begin with the same walk, and take so many frames of it from each other
SECONDS = dict(stream=dict(fast=3.3, fine=5.5), full=dict(fast=5.4, fine=9.7))     # a frame, until this computer has shown its own speed
ENCODE_SECONDS = 60
LIVE = ("building", "rendering", "encoding")
RIG = os.path.join(HERE, "rig_model.py")
NO_WINDOW = 0x08000000


def folder(cat, key=None):
    return os.path.join(opt.dir, "mouse" if key == "mouse" else "model" if cat == "brown" else cat)


def picture(key, size):
    """Width and height, and samples, of this video in this size."""
    return MOUSE[:2] if key == "mouse" else PICTURE[size]


def videos_of(cat):
    """What to look through for this cat. The mouse is counted with the first one only."""
    return [v for v in VIDEOS if v["key"] != "mouse" or cat == next(iter(CATS))]


def shot(key, orbit):
    """The cinematic has a video for each camera; the plain name is the circle's."""
    return f"{key}_{orbit}" if key == "cinematic" and orbit != "circle" else key


def read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            found = json.load(fh)
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def modified(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0


MEASURED = {}


def measure(path):
    """[width, height] of a finished video, from the first bytes of its .webm, or None. The file itself says it best: the note of
    its render is written anew as soon as the next one starts."""
    made = modified(path)
    if MEASURED.get(path, (None,))[0] != made:
        try:
            with open(path, "rb") as fh:
                found = re.search(rb"\xb0\x82(..)\xba\x82(..)", fh.read(4096), re.S)
        except OSError:
            found = None
        MEASURED[path] = made, [int.from_bytes(n, "big") for n in found.groups()] if found else None
    return MEASURED[path][1]


def times(res):
    return f"{res[0]}×{res[1]}"


def version():
    """The number of the cat's present look, and those of the clips' takes (LOOK and TAKE in rig_model.py)."""
    with open(RIG, encoding="utf-8") as fh:
        text = fh.read()
    found, takes = re.search(r"LOOK = dict\(version=(\d+)", text), re.search(r"^TAKE = dict\((.*)\)", text, re.M)
    return int(found[1]) if found else 0, {k: int(n) for k, n in re.findall(r"(\w+)=(\d+)", takes[1] if takes else "")}


def current(look, key, version):
    """Was a video with this look made since the cat, or what it does in this clip, was last changed?"""
    return look.get("take") == version[1].get(key) and (key == "mouse" or look.get("version") == version[0])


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


def look(cat, v, orbit):
    """The state of one video of a cat (the cinematic: with this camera): stage, frames ready, seconds left, newest frame, and the look it was made with."""
    now, frames, name = time.time(), [], shot(v["key"], orbit)
    try:
        with os.scandir(os.path.join(folder(cat, name), name)) as it:
            frames = sorted((e.stat().st_mtime, e.path) for e in it if e.name.startswith("frame_") and e.name.endswith(".png"))
    except OSError:
        pass
    st = read(os.path.join(folder(cat, name), f"progress_{name}.json"))
    film = os.path.join(folder(cat, name), shot_file(v, orbit) + "_alpha.webm")
    video, have = modified(film), measure(film)
    if v["key"] in WIDE and have:
        have = [have[0] // 2, have[1]]
    total = st.get("total", ROUND_FRAMES if name.endswith("_back") else v["total"])
    s = dict(ready=min(len(frames), total), total=total, left=None, pid=None, video=video, frame=frames[-1][1] if frames else None,
             reported=st.get("pid"), look=st.get("look") or {}, have=have)
    unfinished = st.get("stage") not in (None, "done")
    if unfinished and blender_alive(st.get("pid", 0)):
        s.update(stage=st["stage"], pid=st["pid"])
        if st["stage"] == "building" and not st.get("resume"):
            s["ready"] = 0
        if st["stage"] == "rendering" and st["done"] >= 2:
            each = (st["last"] - st["started"]) / st["done"]
            s["left"] = max(0, each * (st["todo"] - st["done"]) - (now - st["last"])) + ENCODE_SECONDS
    elif s["ready"] >= total and (unfinished or video < frames[-1][0]):
        s["stage"] = "unmade"                       # every frame is there, but the videos were not finished
    elif s["ready"] >= total or not frames and video:
        s["stage"] = "done"
    else:
        s["stage"] = "partial" if frames else "none"
    return s


def shot_file(v, orbit):
    return shot(v["key"], orbit).replace(v["key"], v["file"], 1)


def format_of(s):
    """What a video was made in, or its frames so far: "1280×720, Finest"."""
    res = s["stage"] == "done" and s["have"] or s["look"].get("res")
    return ", ".join(filter(None, [times(res) if res else "", CLEAN.get(s["look"].get("clean"))]))


def alike(a, b):
    """The same cat in the same picture? How big and how clean it is hardly shows on a stream."""
    return all(a.get(k) == b.get(k) for k in {*a, *b} - {"clean", "res", "samples", "take"})


def weight(files):
    return sum(os.path.getsize(f) for f in files)


def megabytes(n):
    return f"{n / 2 ** 20:.0f} MB" if n < 1000 * 2 ** 20 else f"{n / 2 ** 30:.1f} GB"


def spare(version):
    """The single frames of all cats, as two lists of (cat, video, camera, frames): those of finished videos, and those a render
    can still use: to go on, to make its videos, or to take the walk from."""
    free, keep = [], []
    for cat in CATS:
        for v in videos_of(cat):
            walks = {k: look(cat, VIDEO[k], "swing") for k in WALKS} if v["key"] in WALKS else {}
            for orbit in ORBITS if v["key"] == "cinematic" else ("swing",):
                s, at = look(cat, v, orbit), os.path.join(folder(cat, v["key"]), shot(v["key"], orbit))
                if not s["ready"]:
                    continue
                files = [os.path.join(at, name) for name in os.listdir(at)]
                lends = s["look"].get("version") == version[0] and any(
                    o["stage"] != "done" or not alike(o["look"], s["look"]) or not current(o["look"], k, version) for k, o in walks.items())
                videos = [os.path.join(folder(cat, v["key"]), shot_file(v, orbit) + end) for end in ("_alpha.webm", "_green.mp4")]
                done = s["stage"] == "done" and all(modified(f) >= modified(s["frame"]) and os.path.getsize(f) for f in videos)
                only = all(re.fullmatch(r"frame_\d{4}\.png", os.path.basename(f)) for f in files)
                (free if done and only and not lends else keep).append((cat, v, orbit, files))
    return free, keep


def running():
    """The renders under way now, of any cat: [(cat, video, camera)]."""
    found = []
    for cat in CATS:
        for v in videos_of(cat):
            for orbit in ORBITS if v["key"] == "cinematic" else ("swing",):
                st = read(os.path.join(folder(cat, v["key"]), f"progress_{shot(v['key'], orbit)}.json"))
                if st.get("stage") in LIVE and blender_alive(st.get("pid", 0)):
                    found.append((cat, v, orbit))
    return found


FINISHED = {}                                       # quick looks that will not change any more


def previews():
    """The quick looks of the last week, the newest first."""
    found = []
    for path in glob.glob(os.path.join(opt.dir, "*", "previews", "*.json")):
        noted = modified(path)
        if path in FINISHED and FINISHED[path]["noted"] == noted and modified(FINISHED[path]["v"]["video"]) == FINISHED[path]["video"]:
            found.append(FINISHED[path])
            continue
        v = read(path)
        try:
            frames = sorted((os.path.getmtime(f), f) for f in glob.glob(v["frames"]))
            n, total, made = min(len(frames), v["total"]), int(v["total"]), modified(v["video"])
            alive = blender_alive(v.get("pid", 0))
            name = v["name"]
        except (OSError, ValueError, KeyError, TypeError):
            continue                                # half written, or its frames were cleaned up just now
        if v.get("coat") in CATS and v.get("shot") in VIDEO:
            name = called(dict(cat=v["coat"], key=v["shot"], kind=v.get("kind"), orbit=v.get("orbit")))
        s = dict(key=path, v=v, name=name, ready=n, total=total, left=None, video=made, noted=noted, pid=None,
                 frame=frames[-1][1] if frames else None)
        if n == total and made >= frames[-1][0]:
            s["stage"] = "done"
            if v["video"].lower().endswith(".png"):
                s["frame"] = v["video"]
            FINISHED[path] = s
        elif alive:
            s.update(stage="encoding" if n == total else "rendering" if frames else "building", pid=v["pid"])
            if n > 5:                               # the first frame is slow, so it says little about the others
                each = (frames[-1][0] - frames[1][0]) / (n - 2)
                s["left"] = max(0, each * (total - n) - (time.time() - frames[-1][0]))
        elif n == total and time.time() - frames[-1][0] < 2 * ENCODE_SECONDS:
            s["stage"] = "encoding"                 # another program may be making the video
        else:
            s["stage"] = "partial"
        found.append(s)
    week = time.time() - 7 * 86400
    return sorted((s for s in found if s["stage"] in LIVE or s["noted"] > week and (s["frame"] or s["video"])),
                  key=lambda s: -s["noted"])


def called(job):
    name = f"{CATS[job['cat']]} · {VIDEO[job['key']]['name']}" if job["key"] != "mouse" else "The mouse"
    if job["key"] == "cinematic" and job["orbit"] in ORBITS:
        name += " · " + ORBITS[job["orbit"]].lower()
    if job["kind"] in QUICK:
        name += " · " + QUICK[job["kind"]].lower()
    return name


def size_of(look):
    """The size (SIZE) of a video with this look, or None if it was made in another one."""
    return next((k for k, (res, samples) in PICTURE.items() if (look.get("res"), look.get("samples")) == (list(res), samples)), None)


def pace(clean, size):
    """Seconds a frame takes here, from the last long render with this clean-up and size."""
    known = []
    for path in glob.glob(os.path.join(opt.dir, "*", "progress_*.json")):
        st = read(path)
        if os.path.basename(path)[9:-5] not in WIDE and (st.get("look") or {}).get("clean") == clean and size_of(st["look"]) == size and st.get("done", 0) > 20 and st.get("last"):
            known.append((st["last"], (st["last"] - st["started"]) / st["done"]))
    return max(known)[1] if known else SECONDS[size][clean]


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


def about(minutes):
    m = max(1, round(minutes))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def clock(t):
    day = "" if time.localtime(t)[:3] == time.localtime()[:3] else time.strftime("%d %b, ", time.localtime(t))
    return day + time.strftime("%H:%M", time.localtime(t))


def says(s):
    """The status line of anything that is being made."""
    if s["stage"] == "building":
        return "Preparing the cat…"
    made = f"{format_of(s)}.  " if s.get("look") else ""
    if s["stage"] == "encoding":
        return made + "All frames are in. Finishing…"
    if s["left"] is None:
        return made + f"Frame {s['ready']} of {s['total']}.  Working out the time left…"
    left = "Less than a minute left" if s["left"] < 30 else f"About {about(s['left'] / 60)} left"
    return made + f"Frame {s['ready']} of {s['total']}.  {left}, ready at {clock(time.time() + s['left'])}"


# ---------------------------------------------------------------- parts of the window
class Box(tk.Frame):
    """What a video's card and a quick look's card share: a picture, a bar and buttons."""
    size = 200, 112                                 # the picture

    def __init__(self, app):
        super().__init__(app.inside, bg=CARD)
        self.app, self.shown, self.part = app, None, 0
        self.blank = tk.PhotoImage(width=app.z(self.size[0]), height=app.z(self.size[1]))
        self.pic = tk.Label(self, bg=BG, bd=0, image=self.blank)

    def add_bar(self, high):
        self.high = self.app.z(high)
        self.bar = tk.Canvas(self, height=self.high, bg=TROUGH, highlightthickness=0, bd=0)
        self.fill = self.bar.create_rectangle(0, 0, 0, self.high, width=0, fill=AMBER)
        self.bar.bind("<Configure>", lambda _: self.draw_bar())
        return self.bar

    def draw_bar(self, part=None, colour=None):
        self.part = self.part if part is None else part
        self.bar.coords(self.fill, 0, 0, self.bar.winfo_width() * self.part, self.high)
        if colour:
            self.bar.itemconfig(self.fill, fill=colour)

    def show(self, path):
        if not path:
            if self.shown:
                self.pic.config(image=self.blank)
                self.shown = None
            return
        try:
            tag = path, os.path.getmtime(path)
            if tag == self.shown:
                return
            w, h = (self.app.z(n) for n in self.size)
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


class Card(Box):
    """One video of the chosen cat."""

    def __init__(self, app, v):
        super().__init__(app)
        self.v, self.state, z = v, {}, app.z
        self.pic.grid(row=0, column=0, rowspan=5, padx=z(12), pady=z(10), sticky="n")
        self.columnconfigure(1, weight=1)
        head = tk.Frame(self, bg=CARD)
        head.grid(row=0, column=1, sticky="ew", padx=(0, z(16)), pady=(z(8), 0))
        app.label(head, v["name"], 13, INK, bold=True).pack(side="left")
        self.pct = app.label(head, "", 13, INK, bold=True)
        self.pct.pack(side="right")
        self.add_bar(8).grid(row=1, column=1, sticky="ew", padx=(0, z(16)), pady=z(6))
        self.line = app.label(self, "", 10, SOFT)
        self.line.grid(row=2, column=1, sticky="ew", padx=(0, z(16)))
        self.line.bind("<Configure>", lambda e: self.line.config(wraplength=e.width))
        if v["key"] == "cinematic":
            row = tk.Frame(self, bg=CARD)
            row.grid(row=3, column=1, sticky="w", pady=(z(5), 0))
            app.label(row, "Camera", 9, SOFT).pack(side="left", padx=(0, z(8)))
            self.cameras = app.chips(row, ORBITS, app.orbit, 9)
            app.button(row, "Render all 3", lambda: app.ask_all(cameras=True), size=9)
        row = tk.Frame(self, bg=CARD)
        row.grid(row=4, column=1, sticky="w", pady=(z(6), z(10)))
        self.main = app.button(row, "", self.act)
        self.anew = app.button(row, "Start over", self.start_over)          # shown when the frames so far are not what is chosen now
        app.light(self.anew, True)
        self.quick = {kind: app.button(row, text, lambda kind=kind: app.ask(self.job(kind))) for kind, text in QUICK.items()}
        tk.Frame(row, bg=CARD, width=z(10)).pack(side="left")
        self.play = [app.button(row, text, lambda page=page: app.open_player(page)) for text, page in v["play"]]

    def job(self, kind, orbit=None, s=None):
        """A line for the queue. An unfinished video goes on with the settings it was started with."""
        old = (s or self.state)["look"] if kind == "resume" else {}
        return dict(cat=self.app.cat.get(), key=self.v["key"], kind=kind, clean=old.get("clean", self.app.clean.get()),
                    size=size_of(old) or self.app.size.get(), orbit=orbit or self.app.orbit.get())

    def lacks(self, s, size=None):
        """What this video falls short of: the size, the quality or both that are chosen in this window. Empty if nothing."""
        res, clean = s["stage"] == "done" and s["have"] or s["look"].get("res") or [0], self.app.clean.get()
        wanted = picture(self.v["key"], size or self.app.size.get())[0]
        return ", ".join([times(wanted)] * (res[0] < wanted[0]) + [CLEAN[clean]] * (s["look"].get("clean") not in (clean, "fine")))

    def fits(self, s, size=None):
        """Was it made with the cat's present look, and at least the quality and size chosen in this window?"""
        return current(s["look"], self.v["key"], self.app.version) and not self.lacks(s, size)

    def kind(self, s=None):
        """What the main button would do."""
        s = s or self.state
        if s["stage"] == "partial" and current(s["look"], self.v["key"], self.app.version):
            return "resume"
        return "encode" if s["stage"] == "unmade" else "render"

    def refresh(self):
        s, app = self.state, self.app
        if app.doing(self.job("render")) and s["reported"] != app.proc.pid:
            s.update(stage="building", ready=0)                             # Blender is still starting up
        stage, n, total, made = s["stage"], s["ready"], s["total"], format_of(s)
        self.live = stage in LIVE
        side, new = app.cards[0].state, current(s["look"], self.v["key"], app.version)
        lacks, again = self.lacks(s), stage in ("partial", "unmade") and new and self.lacks(s)      # begun in another size or quality
        good, part = stage == "done" and self.fits(s), n / total
        takes = lambda: about(app.minutes(self.job("render")))
        if self.live:
            text = says(s)
        elif good:
            wanted = picture(self.v["key"], app.size.get())[0]
            text = f"{made}" + (f", which covers {times(wanted)} too" if s["have"] and s["have"][0] > wanted[0] else "") + f".  Finished {clock(s['video'])}"
            if self.v["key"] in ("pause", "sit", "flop", *WIDE) and side["stage"] == "done" and not alike(s["look"], side["look"]):
                text += ".  Doesn't match the side view, which it is joined to"
        elif stage == "done":
            text = f"You have it in {made or 'an unknown size'}, from {clock(s['video'])}" + (", made before the cat's last change" if not new else "") + (
                f".  {lacks if new else 'A new one'} takes about {takes()}")
        elif stage == "partial":
            text = f"{n} of {total} frames ready" + (f", but in {made}" if again else f" in {made}" if made else "") + (
                "" if new else ", made before the cat's last change")
        elif stage == "unmade":
            text = f"All frames are ready{', but' if again else ''}{f' in {made}' if made else ''}. The videos still need to be made"
        else:
            text = f"Not rendered yet.  {times(picture(self.v['key'], app.size.get())[0])}, {CLEAN[app.clean.get()]} takes about {takes()}"
        if stage == "encoding" or good:
            part = 1.0
        elif stage == "done":
            part = 0                                                        # none of its frames are what is chosen now
        if (self.live or stage in ("partial", "unmade")) and s["have"]:
            text += f".  Until it's ready you have the {times(s['have'])} one from {clock(s['video'])}"
        line = next((j for j in app.queue if app.same(self.job("render"), j)), None)
        if line and line["kind"] == "render":
            text += f".  In line: {self.goal(line)[3:]}"
        self.line.config(text=text)
        self.pct.config(fg=GREEN if good else AMBER if stage == "done" or again else INK, text="Ready ✓" if good else
                        "Older look" if stage == "done" and not new else f"Not in {lacks}" if stage == "done" else
                        "Not rendered" if stage == "none" else f"{int(part * 100)}%" + (f" in {made}" if again else ""))
        self.draw_bar(part, GREEN if good else AMBER)
        waiting = app.waiting(self.job("render"))
        if self.live:
            self.main.config(text="Stop", state="normal" if s["pid"] or app.proc else "disabled")
        else:
            self.main.config(state="normal", text="Waiting ✕" if waiting else {"resume": "Continue", "encode": "Make videos"}.get(
                self.kind(), "Render again" if good else "Render"))
        app.light(self.main, not (self.live or waiting or good or again))
        if again and not waiting and not self.live:
            self.anew.pack(side="left", padx=(0, app.z(6)), after=self.main)
        else:
            self.anew.pack_forget()
        for kind, b in self.quick.items():
            b.config(text="Waiting ✕" if app.waiting(self.job(kind)) else QUICK[kind],
                     state="disabled" if app.doing(self.job(kind)) else "normal")
        for b in self.play:
            b.config(state="normal" if s["video"] else "disabled")
        if self.v["key"] == "cinematic":                                    # older videos begin elsewhere than the side view
            note = os.path.join(folder(app.cat.get()), shot_file(self.v, app.orbit.get()) + ".js")
            self.play[1].config(state="normal" if os.path.exists(note) else "disabled")
        if self.v["key"] in ("run", "mouse"):                               # the chase takes both
            both = all(look(app.cat.get(), VIDEO[k], "swing")["video"] for k in ("run", "mouse"))
            self.play[1].config(state="normal" if both else "disabled")
        at, key = folder(app.cat.get(), self.v["key"]), self.v["key"]
        tried = shot(key, app.orbit.get()) + "_pictures"
        choices = [os.path.join(at, shot(key, app.orbit.get()), "frame_%04d.png" % self.v["still"]), s["frame"],
                   os.path.join(at, shot_file(self.v, app.orbit.get()) + "_still.png"), os.path.join(at, tried, "frame_0003.png")]
        self.show(s["frame"] if self.live else next((f for f in choices if f and os.path.exists(f)), None))

    def act(self):
        app, job = self.app, self.job(self.kind())
        if self.live:
            app.stop(self.v["name"], lambda: look(job["cat"], self.v, job["orbit"])["pid"], "The finished frames are kept, and Continue picks up "
                     "from there.")
        elif app.waiting(job) or self.state["stage"] != "done" or messagebox.askokcancel(
                "Render", f"Render {self.whose(job)} {self.goal(job)}? It takes about "
                f"{about(app.minutes(job))}.\n\n{self.loss(job)}", parent=app.root):
            app.ask(job)

    def whose(self, job):
        return "the mouse" if job["key"] == "mouse" else f"the {self.v['name'].lower()} of the {CATS[job['cat']].lower()} cat"

    def goal(self, job):
        return f"in {times(picture(job['key'], job['size'])[0])}, {CLEAN[job['clean']]}"

    def loss(self, job):
        """Only one video is kept: say what happens to the one there is."""
        have = self.state["have"]
        if have and have[0] > picture(job["key"], job["size"])[0][0]:
            return f"You already have it in {times(have)}, which is sharper. The new one would replace it."
        return f"The {times(have) if have else 'current'} video stays in place until the new one is ready, which then replaces it."

    def start_over(self):
        app, job, s = self.app, self.job("render"), self.state
        if messagebox.askokcancel("Start over", f"Start {self.whose(job)} over {self.goal(job)}? It "
                                  f"takes about {about(app.minutes(job))}.\n\nThe {s['ready']} frames in {format_of(s)} will be deleted.",
                                  icon="warning", parent=app.root):
            app.ask(job)


class Preview(Box):
    """A quick look: the same in small, with one button."""
    size = 96, 54

    def __init__(self, app, s):
        super().__init__(app)
        self.key, self.state, z = s["key"], s, app.z
        self.pic.grid(row=0, column=0, rowspan=3, padx=z(12), pady=z(6))
        self.columnconfigure(1, weight=1)
        app.label(self, s["name"], 10, INK, bold=True).grid(row=0, column=1, sticky="w")
        self.pct = app.label(self, "", 10, INK, bold=True)
        self.pct.grid(row=0, column=2, sticky="e")
        self.add_bar(5).grid(row=1, column=1, columnspan=2, sticky="ew")
        self.line = app.label(self, "", 9, SOFT)
        self.line.grid(row=2, column=1, columnspan=2, sticky="ew")
        side = tk.Frame(self, bg=CARD)
        side.grid(row=0, column=3, rowspan=3, padx=(z(14), z(8)))
        self.main = app.button(side, "", self.act)
        self.main.config(width=5)

    def refresh(self):
        s = self.state
        self.live = s["stage"] in LIVE
        self.line.config(text=f"Finished {clock(s['video'])}" if s["stage"] == "done" else says(s) if self.live else
                         f"Stopped after {s['ready']} of {s['total']} frames")
        self.pct.config(text=f"{int(100 * s['ready'] / s['total'])}%")
        self.draw_bar(s["ready"] / s["total"], GREEN if s["stage"] == "done" else AMBER)
        self.main.config(text="Stop" if self.live else "Open", state="normal" if s["pid"] or s["stage"] == "done" else "disabled")
        self.show(s["frame"])

    def act(self):
        s = self.state
        if s["stage"] == "done":
            os.startfile(s["v"]["video"])
        elif s["pid"]:
            self.app.stop(s["name"], lambda: s["pid"], "A quick look can't be continued, only started again.")


# ---------------------------------------------------------------- the window
class App:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)                  # sharp text on scaled screens
        except (AttributeError, OSError):
            pass
        self.root = root = tk.Tk()
        scale = root.winfo_fpixels("1i") / 96
        self.z = z = lambda px: round(px * scale)
        root.title("Cat render")
        root.configure(bg=BG)
        self.memory = os.path.join(opt.dir, "panel.json")                   # the choices and the queue
        was = read(self.memory)
        choice = lambda name, among, first: tk.StringVar(value=was.get(name) if was.get(name) in among else first)
        self.cat, self.clean, self.orbit = choice("cat", CATS, "brown"), choice("clean", CLEAN, "fast"), choice("orbit", ORBITS, "swing")
        self.size = choice("size", SIZE, "stream")
        sound = lambda j: isinstance(j, dict) and all(j.get(k) in among for k, among in dict(
            cat=CATS, key=VIDEO, clean=CLEAN, size=SIZE, orbit=ORBITS, kind=("render", "resume", "encode", *QUICK)).items())
        self.queue = [j for j in was.get("queue", []) if sound(j)]
        self.hold = bool(self.queue)                                        # left over from last time: wait for a click
        self.proc = self.job = self.log = self.stopped = None
        self.message, self.previews, self.columns, self.version, self.seen = "", [], 0, (0, {}), None

        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", padx=z(14), pady=(z(10), 0))
        self.label(top, "Cat", 10, SOFT).pack(side="left", padx=(0, z(8)))
        self.cats = self.chips(top, CATS, self.cat, 10)
        self.all = self.button(top, f"Render all {COUNT}", self.ask_all, side="right")
        row = tk.Frame(root, bg=BG)
        row.pack(fill="x", padx=z(14), pady=(z(6), 0))
        self.label(row, "Quality", 10, SOFT).pack(side="left", padx=(0, z(8)))
        self.chips(row, CLEAN, self.clean, 10)
        self.label(row, "Size", 10, SOFT).pack(side="left", padx=(z(18), z(8)))
        self.sizes = self.chips(row, {k: f"{name}  {times(PICTURE[k][0])}" for k, name in SIZE.items()}, self.size, 10)
        self.strip = tk.Frame(root, bg=BG)                                  # what is being made, and what waits
        self.strip.pack(fill="x", padx=z(14))
        self.listed, self.unfolded, self.ticks, self.marked = None, False, 0, None
        foot = tk.Frame(root, bg=BG)
        foot.pack(side="bottom", fill="x", padx=z(16), pady=z(8))
        self.free = self.button(foot, "Free up space", self.free_space, side="right", size=9)
        self.note = self.label(foot, "", 9, SOFT)
        self.note.pack(side="left", fill="x", expand=True)
        self.note.bind("<Configure>", lambda e: self.note.config(wraplength=e.width))
        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, pady=(z(4), 0))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Vertical.TScrollbar", background="#5b6472", troughcolor=BG, bordercolor=BG, arrowcolor=INK, lightcolor="#5b6472",
                        darkcolor="#5b6472", width=z(14))
        style.map("Vertical.TScrollbar", background=[("disabled", BG), ("active", "#737d8c")])
        self.view = tk.Canvas(body, bg=BG, highlightthickness=0, bd=0, yscrollincrement=1)
        self.scroll = ttk.Scrollbar(body, orient="vertical", command=self.view.yview)
        self.scroll.pack(side="right", fill="y")
        self.view.pack(side="left", fill="both", expand=True)
        self.view.config(yscrollcommand=self.scroll.set)
        self.inside = tk.Frame(self.view, bg=BG)
        self.window = self.view.create_window(0, 0, window=self.inside, anchor="nw")
        self.view.bind("<Configure>", lambda e: (self.view.itemconfig(self.window, width=e.width), self.arrange()))
        self.inside.bind("<Configure>", lambda _: self.view.config(scrollregion=self.view.bbox("all")))
        root.bind_all("<MouseWheel>", lambda e: self.move(-e.delta * z(90) / 120))
        for key, far in (("<Prior>", -0.9), ("<Next>", 0.9)):
            root.bind(key, lambda _, far=far: self.move(far * self.view.winfo_height()))
        root.bind("<Home>", lambda _: self.view.yview_moveto(0))
        root.bind("<End>", lambda _: self.view.yview_moveto(1))
        root.bind_all("<FocusIn>", self.reveal)

        self.cards = [Card(self, v) for v in VIDEOS]
        self.title = self.label(self.inside, "Quick looks", 11, SOFT)
        for variable in (self.cat, self.clean, self.orbit, self.size):
            variable.trace_add("write", lambda *_: (self.say(""), self.save(), self.tick(again=False)))
        w, h = z(900), min(z(900), root.winfo_screenheight() - z(90))
        root.minsize(z(880), z(320))
        root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+{max(0, root.winfo_screenheight() - z(80) - h) // 3}")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    # -------- looks
    def label(self, parent, text, size, colour, bold=False):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=colour, padx=0, pady=0, bd=0, anchor="w", justify="left",
                        font=("Segoe UI Semibold" if bold else "Segoe UI", size))

    def button(self, row, text, command, side="left", size=10):
        z = self.z
        b = tk.Button(row, text=text, command=command, font=("Segoe UI", size), bg=TROUGH, fg=INK, activebackground="#4a515d",
                      activeforeground=INK, disabledforeground="#717985", relief="flat", bd=0, padx=z(12), pady=z(size - 6),
                      highlightthickness=1, highlightbackground=row["bg"], highlightcolor=AMBER, cursor="hand2")
        b.pack(side=side, padx=(0, z(6)) if side == "left" else (z(6), 0))
        return b

    def light(self, button, on):
        """Make the button stand out: here is something to do."""
        button.config(bg=AMBER if on else TROUGH, fg=BG if on else INK, activebackground="#e2bd6d" if on else "#4a515d", activeforeground=BG if on else INK)

    def chips(self, row, names, variable, size):
        """Choose one of a few."""
        made = {}
        for value, text in names.items():
            made[value] = tk.Radiobutton(
                row, text=text, value=value, variable=variable, indicatoron=False, font=("Segoe UI", size), bg=row["bg"], fg=INK,
                selectcolor=GOLD, activebackground="#4a515d", activeforeground=INK, relief="flat", bd=0, offrelief="flat",
                padx=self.z(10), pady=self.z(3), highlightthickness=1, highlightbackground=TROUGH, highlightcolor=AMBER, cursor="hand2")
            made[value].pack(side="left", padx=(0, self.z(4)))
        return made

    def arrange(self, anew=False):
        """One column of cards, or two in a wide window."""
        z = self.z
        columns = 2 if self.view.winfo_width() >= z(1720) else 1
        if columns == self.columns and not anew:
            return
        self.columns = columns
        for i in (0, 1):
            self.inside.columnconfigure(i, weight=int(i < columns), uniform="cards" if i < columns else "")
        gap = lambda i: dict(sticky="nsew", padx=(z(14) if i % columns == 0 else 0, z(14)), pady=(z(10), 0))
        for i, c in enumerate(self.cards):
            c.grid(row=i // columns, column=i % columns, **gap(i))
        if self.previews:
            self.title.grid(row=10, column=0, columnspan=columns, sticky="w", padx=z(16), pady=(z(16), 0))
        else:
            self.title.grid_remove()
        for i, p in enumerate(self.previews):
            p.grid(row=11 + i // columns, column=i % columns, **gap(i))

    def move(self, pixels):
        if self.inside.winfo_height() > self.view.winfo_height():
            self.view.yview_scroll(round(pixels), "units")

    def reveal(self, event):
        """Tab can reach a button outside the visible part: bring it in."""
        w = event.widget
        if not isinstance(w, (tk.Button, tk.Radiobutton)) or not str(w).startswith(str(self.inside)):
            return
        y, high, seen = w.winfo_rooty() - self.view.winfo_rooty(), w.winfo_height(), self.view.winfo_height()
        if y < 0:
            self.move(y - self.z(20))
        elif y + high > seen:
            self.move(y + high - seen + self.z(20))

    # -------- jobs
    def shares(self, job, before):
        """Will another video have the walk this one begins with? One that is finished, or comes before it in line."""
        others = [k for k in WALKS if k != job["key"]] if job["key"] in WALKS else []
        if any(j["key"] in others and all(j[k] == job[k] for k in ("cat", "clean", "size")) for j in before):
            return True
        made = [look(job["cat"], VIDEO[k], job["orbit"]) for k in others]
        return any(s["ready"] == s["total"] and (s["look"].get("version"), s["look"].get("clean"), size_of(s["look"])) ==
                   (self.version[0], job["clean"], job["size"]) for s in made)

    def minutes(self, job, before=()):
        v, frames = VIDEO[job["key"]], VIDEO[job["key"]]["poses"]
        if job["key"] == "cinematic" and job["orbit"] == "back":
            frames = ROUND_FRAMES
        if job["kind"] in QUICK:
            return 1 + (4 * pace("fast", "full") if job["kind"] == "pictures" else frames / 2 * 2.7) / 60
        if job["kind"] == "encode":
            return 1
        if job["kind"] == "resume":
            s = look(job["cat"], v, job["orbit"])
            frames *= 1 - s["ready"] / s["total"]
        elif job["kind"] == "render" and self.shares(job, before):
            frames -= SHARED
        each = MOUSE[2] if job["key"] == "mouse" else pace(job["clean"], job["size"]) * (SLOWER if job["key"] in WIDE else 1)
        return 1 + (frames * each + ENCODE_SECONDS) / 60

    def same(self, a, b):
        """The same video of the same cat; a render, its continuation and its encoding are one thing."""
        what = lambda j: (j["cat"] if j["key"] != "mouse" else "", shot(j["key"], j["orbit"]), j["kind"] if j["kind"] in QUICK else "render")
        return what(a) == what(b)

    def waiting(self, job):
        return any(self.same(job, j) for j in self.queue)

    def doing(self, job):
        return bool(self.proc and self.same(job, self.job))

    def ask(self, *jobs, start_all=False):
        """Put jobs in line; asking for one that already waits takes it out again."""
        self.say("")
        self.hold = self.hold and bool(self.queue) and not start_all
        for job in jobs:
            if self.waiting(job):
                self.queue = [j for j in self.queue if not self.same(job, j)]
            elif self.hold and not self.busy():                             # this one now; the others still wait for Start
                self.queue.insert(0, job)
                self.start(job)
            else:
                self.queue.insert(0 if job["kind"] == "resume" else len(self.queue), job)
        self.save()
        self.tick(again=False)

    def every(self):
        """The videos of a cat, as (card, camera)."""
        return [(c, "swing") for c in self.cards[:-1]] + [(self.cards[-1], o) for o in ORBITS]

    def missing(self, c, orbit, s):
        """Is this video neither there in the quality and size chosen now, nor on its way?"""
        job = c.job("render", orbit, s)
        return not (s["stage"] in LIVE or s["stage"] == "done" and c.fits(s) or self.waiting(job) or self.doing(job))

    def drop(self, jobs, ask=False):
        """Take jobs out of the line."""
        if ask and not messagebox.askokcancel("Empty the line", f"Take all {len(jobs)} out of the line? What renders now goes on.", parent=self.root):
            return
        self.say("")
        self.queue = [j for j in self.queue if j not in jobs]
        self.hold = self.hold and bool(self.queue)
        self.save()
        self.tick(again=False)

    def odd(self):
        """The renders in line that would be made in another quality or size than the ones chosen now."""
        return [j for j in self.queue if j["kind"] == "render" and (j["clean"], j["size"]) != (self.clean.get(), self.size.get())]

    def even(self):
        """Give them the quality and size chosen now."""
        for j in self.odd():
            j.update(clean=self.clean.get(), size=self.size.get())
        self.save()
        self.tick(again=False)

    def ask_all(self, cameras=False):
        """Line up all videos of the chosen cat, or just the three of its cinematic. What is up to date is left out."""
        cat, wanted = CATS[self.cat.get()].lower(), self.every()[-3 if cameras else 0:]
        jobs, lost = [], []
        for c, orbit in wanted:
            s = look(self.cat.get(), c.v, orbit)
            over = s["stage"] in ("partial", "unmade") and c.lacks(s)       # begun in another size or quality: that would not do
            job = c.job("render" if over else c.kind(s), orbit, s)
            if self.missing(c, orbit, s):
                jobs.append(job)
                lost.append(f", instead of the {s['ready']} frames in {format_of(s)}" if over and s["look"] else "")
        if not jobs and self.queue and self.hold:
            self.go()
            return
        if not jobs:
            self.say(f"These videos of the {cat} cat are finished, or on their way.")
            self.tick(again=False)
            return
        minutes = [self.minutes(j, jobs[:n]) for n, j in enumerate(jobs)]
        if messagebox.askokcancel("Render all", f"Render these videos of the {cat} cat?\n\n" + "\n".join(
                f"•  {called(j).split(' · ', 1)[-1]}, about {about(t)}{less}" for j, t, less in zip(jobs, minutes, lost))
                + f"\n\nTogether about {about(sum(minutes))}, at {CLEAN[self.clean.get()].lower()} quality, "
                f"{times(PICTURE[self.size.get()][0])}. The current "
                "videos stay in place until the new ones are ready.", parent=self.root):
            self.ask(*jobs, start_all=True)

    def free_space(self):
        """Delete the single frames of finished videos, after asking. A folder is renamed first: then its frames go all or not at all."""
        def sweep():
            for path in glob.glob(os.path.join(opt.dir, "*", "*.freed")):
                shutil.rmtree(path, ignore_errors=True)
        name = lambda cat, v, orbit: called(dict(cat=cat, key=v["key"], kind="render", orbit=orbit))
        listed = lambda some: "\n".join(f"•  {name(*what)}, {megabytes(weight(files))}" for *what, files in some)
        sweep()                                     # what an interrupted clean-up left behind
        free, keep = spare(self.version)
        kept = "\n\nThese stay, because a render can still use them:\n\n" + listed(keep) if keep else ""
        if not free:
            messagebox.showinfo("Free up space", "There is nothing to free up." + kept, parent=self.root)
            return
        if not messagebox.askokcancel("Free up space", f"Delete the single frames of these finished videos?\n\n{listed(free)}\n\n"
                                      f"Together {megabytes(sum(weight(f[-1]) for f in free))}. The videos stay, and play as before. This can't be "
                                      "undone: without its frames, a video can only be changed by rendering it again." + kept,
                                      icon="warning", default="cancel", parent=self.root):
            return
        if self.busy():
            self.say("A render has started, so nothing was deleted. Try again when it is finished.")
        else:
            gone, stuck = 0, []
            self.root.config(cursor="watch")
            self.root.update_idletasks()
            for cat, v, orbit, files in free:
                at, much = os.path.join(folder(cat, v["key"]), shot(v["key"], orbit)), weight(files)
                try:                                # one picture stays, for the card
                    shutil.copyfile(os.path.join(at, "frame_%04d.png" % v["still"]), os.path.join(folder(cat, v["key"]), shot_file(v, orbit) + "_still.png"))
                    os.rename(at, at + ".freed")
                    gone += much
                except OSError:                     # another program has one of the frames open
                    stuck.append(name(cat, v, orbit))
            sweep()
            self.root.config(cursor="")
            self.say((f"Freed {megabytes(gone)}. " if gone else "") + (f"Open in another program, so left alone: {', '.join(stuck)}." if stuck else ""))
        self.tick(again=False)

    def busy(self):
        return bool(self.proc or running() or any(s["stage"] in LIVE for s in previews()))

    def start(self, job):
        exe = find_blender()
        if not exe:
            self.hold = True
            self.say("Blender was not found in Program Files.")
            return
        self.queue.remove(job)
        at, v, quick = folder(job["cat"], job["key"]), VIDEO[job["key"]], job["kind"] in QUICK
        os.makedirs(os.path.join(at, "previews"), exist_ok=True)
        self.log = os.path.join(at, "previews", f"{shot(job['key'], job['orbit'])}_{job['kind']}.log") if quick else \
            os.path.join(at, f"progress_{shot(job['key'], job['orbit'])}.log")
        do = {"render": ["--render"], "resume": ["--render", "--resume"], "encode": ["--encode-only"]}.get(job["kind"], ["--" + job["kind"]])
        cmd = [exe, "-b", "--python-exit-code", "1", "-P", RIG, "--", *do, "--out", at, "--coat", job["cat"],
               "--clean", job["clean"], "--orbit", job["orbit"], *v["args"]]
        if not quick:                                                       # a quick look has a size of its own
            res, samples = picture(job["key"], job["size"])
            cmd += ["--res", "%dx%d" % res, "--samples", str(samples)]
        cmd += opt.args.split()
        with open(self.log, "w") as fh:
            self.proc = subprocess.Popen(cmd, cwd=HERE, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                         creationflags=NO_WINDOW)
        self.job, self.stopped = job, False
        self.save()

    def stop(self, name, pid, after):
        more = "\n\nWhat waits in line stays there until you press Start." if self.queue else ""
        if messagebox.askokcancel("Stop", f"Stop {name}?\n\n{after}{more}", parent=self.root):
            self.stopped = self.hold = True
            at = pid()                              # it may have finished while the question was open
            if at and blender_alive(at):
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(at)], creationflags=NO_WINDOW)
            elif self.proc and self.proc.poll() is None:
                self.proc.kill()
            self.tick(again=False)

    def go(self):
        self.hold = False
        self.say("")
        self.tick(again=False)

    def save(self):
        try:
            os.makedirs(opt.dir, exist_ok=True)
            with open(self.memory, "w", encoding="utf-8") as fh:
                json.dump(dict(cat=self.cat.get(), clean=self.clean.get(), orbit=self.orbit.get(), size=self.size.get(), queue=self.queue), fh, indent=1)
        except OSError:
            pass

    def close(self):
        if self.queue and not self.hold:
            stay = messagebox.askyesnocancel("Videos are waiting", f"{len(self.queue)} more in line. They start only while this window is "
                                             "open.\n\nKeep it open, but out of the way?", parent=self.root)
            if stay is None:
                return
            if stay:
                self.root.iconify()
                return
        self.root.destroy()

    def open_player(self, page):
        camera = f"camera={self.orbit.get()}" if "cinematic" in page else ""
        query = "&".join(part for part in (page, camera, f"cat={self.cat.get()}" if self.cat.get() != "brown" else "") if part)
        url = "file:///" + os.path.join(HERE, "play.html").replace("\\", "/") + (f"?{query}" if query else "")
        for root in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
            chrome = os.path.join(root, "Google", "Chrome", "Application", "chrome.exe")
            if os.path.exists(chrome):
                subprocess.Popen([chrome, f"--app={url}", "--window-size=1280,720"])
                return
        webbrowser.open(url)

    # -------- every second
    def say(self, text):
        self.message = text

    def list_queue(self, now):
        """Under the choices: what is being made, and what waits. A long line is one row, which unfolds into the whole list."""
        z, wide = self.z, max(self.z(600), self.root.winfo_width() - self.z(28))
        shown = now and now[0], bool(self.hold), [tuple(j.values()) for j in self.queue], self.unfolded, wide // 16, bool(self.odd()), \
            self.clean.get(), self.size.get()
        if shown != self.listed:
            self.listed = shown
            for w in self.strip.winfo_children():
                w.destroy()
            self.now = self.when = None
            if now:
                row = tk.Frame(self.strip, bg=BG)
                row.pack(fill="x", pady=(z(8), 0))
                self.label(row, "Now", 10, AMBER, bold=True).pack(side="left", padx=(0, z(8)))
                self.label(row, now[0], 10, INK, bold=True).pack(side="left", padx=(0, z(12)))
                self.now = self.label(row, "", 10, SOFT)
                self.now.pack(side="left")
            if self.queue:
                row = tk.Frame(self.strip, bg=BG)
                row.pack(fill="x", pady=(z(6), 0))
                self.label(row, "Next" if not self.hold else "Waiting", 10, AMBER, bold=True).pack(side="left", padx=(0, z(8)))
                if self.hold:
                    self.button(row, "Start", self.go, size=9)
                if len(self.queue) > 3:
                    self.longer = sum(self.minutes(j, self.queue[:n]) for n, j in enumerate(self.queue))
                    self.when = self.label(row, "", 10, INK)
                    self.when.pack(side="left", padx=(0, z(12)))
                    self.button(row, "Hide the list" if self.unfolded else "Show the list", self.fold, size=9)
                    self.button(row, "Empty the line", lambda: self.drop(self.queue, ask=True), size=9)
                else:
                    for j in self.queue:
                        self.button(row, called(j) + "  ✕", lambda j=j: self.drop([j]), size=9)
                if self.odd():
                    row = tk.Frame(self.strip, bg=BG)
                    row.pack(fill="x", pady=(z(6), 0))
                    few = len(self.odd())
                    self.label(row, f"{few} of them {'has' if few == 1 else 'have'} another quality or size.", 9, SOFT).pack(side="left", padx=(0, z(8)))
                    self.button(row, f"Make all {CLEAN[self.clean.get()]}, {times(PICTURE[self.size.get()][0])}", self.even, size=9)
                if self.unfolded and len(self.queue) > 3:
                    self.list_all(wide)
        if now and self.now:
            self.now.config(text=now[1])
        if self.when:
            left = now[2]["left"] if now and now[2] else 0 if not now else None
            self.when.config(text=f"{len(self.queue)} in line, about {about(self.longer)}" + (
                "" if self.hold or left is None else f", ready around {clock(time.time() + left + 60 * self.longer)}"))

    def list_all(self, wide):
        """The whole line: a heading for each run of jobs of one cat in one quality and size, and its videos below."""
        z, face = self.z, font.Font(root=self.root, font=("Segoe UI", 9))
        runs = []
        for j in self.queue:
            what = j["cat"], j["clean"], j["size"], j["kind"] in QUICK
            if not runs or runs[-1][0] != what:
                runs.append((what, []))
            runs[-1][1].append(j)
        for (cat, clean, size, quick), jobs in runs:
            row = tk.Frame(self.strip, bg=BG)
            row.pack(fill="x", pady=(z(7), 0))
            self.label(row, CATS[cat], 10, INK, bold=True).pack(side="left")
            if not quick:
                self.label(row, f"{CLEAN[clean]}, {times(PICTURE[size][0])}", 9, SOFT).pack(side="left", padx=(z(8), 0))
            if len(jobs) > 1:
                self.button(row, f"Remove all {len(jobs)}", lambda jobs=jobs: self.drop(jobs), side="right", size=9)
            row, used = None, wide
            for j in jobs:
                text = (ORBITS[j["orbit"]] if j["key"] == "cinematic" else VIDEO[j["key"]]["name"]) + (
                    ", " + QUICK[j["kind"]].lower() if quick else "") + "  ✕"
                need = face.measure(text) + 2 * z(12) + z(6) + 2
                if used + need > wide:                      # it doesn't fit on this row any more
                    row, used = tk.Frame(self.strip, bg=BG), 0
                    row.pack(fill="x", pady=(z(4), 0))
                self.button(row, text, lambda j=j: self.drop([j]), size=9)
                used += need

    def fold(self):
        self.unfolded = not self.unfolded
        self.tick(again=False)

    def mark(self):
        """What is ready in at least the quality and size chosen now: a tick behind every cat and camera, the number of the cat's
        videos behind each size, and on the button how many are missing."""
        fits = lambda s, c, size=None: s["stage"] == "done" and c.fits(s, size)
        every = self.every()
        for cat, chip in self.cats.items():
            made = [look(cat, c.v, orbit) for c, orbit in every]
            chip.config(text=CATS[cat] + (" ✓" if all(fits(s, c) for s, (c, _) in zip(made, every)) else ""))
            if cat == self.cat.get():
                mine = made
        for size, chip in self.sizes.items():
            n = sum(fits(s, c, size) for s, (c, _) in zip(mine, every))
            chip.config(text=f"{SIZE[size]}  {times(PICTURE[size][0])}   " + ("✓" if n == len(every) else f"{n} of {len(every)} ready"))
        for (c, orbit), s in list(zip(every, mine))[-len(ORBITS):]:
            c.cameras[orbit].config(text=ORBITS[orbit] + (" ✓" if fits(s, c) else ""))
        n = sum(self.missing(c, orbit, s) for (c, orbit), s in zip(every, mine))
        ready = all(fits(s, c) for s, (c, _) in zip(mine, every))
        self.all.config(text=f"All {COUNT} are ready ✓" if ready else "All on their way" if not n else f"Render all {COUNT}" if n == len(every) else
                        f"Render the {n} missing" if n > 1 else "Render the missing one")
        self.light(self.all, n)

    def tick(self, again=True):
        try:
            self.refresh()
        finally:                                                            # whatever happens, look again in a second
            if again:
                self.ticks += 1
                self.root.after(1000, self.tick)

    def refresh(self):
        if self.proc and self.proc.poll() is not None:                      # one we started has ended
            if self.proc.returncode and not self.stopped:
                self.say((self.message + "\n" if " stopped: " in self.message else "")
                         + f"{called(self.job)} stopped: {reason(self.log)}\nFull log: {self.log}")
            self.proc = self.job = None
        if self.seen != modified(RIG):                                      # the cat was changed while this window is open
            self.seen, self.version = modified(RIG), version()
        states, now = previews(), None
        at_work = running()
        live = [s for s in states if s["stage"] in LIVE]
        if self.queue and not self.hold and not (self.proc or at_work or live):
            self.start(self.queue[0])
        for c in self.cards:
            c.state = look(self.cat.get(), c.v, self.orbit.get())
        if [s["key"] for s in states] != [p.key for p in self.previews]:
            for p in self.previews:
                p.destroy()
            self.previews = [Preview(self, s) for s in states]
            self.arrange(anew=True)
        for p, p.state in zip(self.previews, states):
            p.refresh()
        for c in self.cards:
            c.refresh()
        if at_work:
            cat, v, orbit = at_work[0]
            s = look(cat, v, orbit)
            now = called(dict(cat=cat, key=v["key"], kind="render", orbit=orbit)), says(s) if s["stage"] in LIVE else "", s
        elif live:
            now = live[0]["name"], says(live[0]), live[0]
        elif self.proc:
            now = called(self.job), "Starting Blender…", None
        self.list_queue(now)
        shown = self.cat.get(), self.clean.get(), self.size.get(), self.version, now and now[0], len(self.queue)
        if self.ticks % 10 == 0 or self.marked != shown:
            self.marked = shown
            self.mark()
        self.free.config(state="disabled" if now else "normal")
        self.root.title((f"{int(100 * now[2]['ready'] / now[2]['total'])}% " if now and now[2] else "") + (f"{now[0]} · " if now else "") + "Cat render")
        self.note.config(text=self.message or ("You can close this window and the render keeps going. While it is open, it keeps the PC awake "
                                               "and starts what is next in line." if now else "✓ means ready in the quality and size chosen above. "
                                               "One thing renders at a time. Ask for more and they wait in line."))
        # ask Windows not to sleep while a render is running (undone when it ends or the window closes)
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if now else 0x80000000)


if __name__ == "__main__":
    App().root.mainloop()
