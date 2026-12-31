# Blender Cat

![A furry gray tabby walking while the camera swings round to its front and returns](docs/cat.gif)

A furry tabby that walks in a seamless loop, built and rendered by a Python script in Blender. Made as a stream
overlay for OBS.

The script takes a plain sculpted cat and adds:

- a lean build: longer legs, a slimmer and longer trunk, a lower neck
- a face with more shape: whisker pads, cheeks, a pink nose and a calm mouth
- a skeleton and a calm four-beat walk in its own footprints: each back paw lands in the print the front paw has just left,
  the hips swing over the leg that carries them, and the shoulder blades rise and fall
- a pause: it slows down, stands, looks at you, tilts its head, blinks slowly, and walks on
- a sit: it sits back over its planted hind feet while the front paws walk back after it, wraps its tail around itself, treads
  and pats with its front paws, looks at you, tilts its head, blinks, and pushes itself up again with its thighs
- a flop: it sniffs at something on the floor and dabs at it, looks at you with a tilted head, drops onto its shoulder, stretches,
  and rolls belly up, shoulders first and hips after them; there it wriggles, bats at the air and looks at you upside down
- a box: it falls from above, the cat looks over the rim, wiggles its rump and leaps in; two eyes come up and look round, it sits up and
  looks at you, and ducks. Then the box turns over, gets up on four paws and walks off
- a ball of yarn: it rolls in, trailing its thread; the cat stalks and pounces, bats it, hooks it back, taps it with one paw and the
  other, takes it into its arms, drops onto its side and kicks it with both hind legs, until it gets away and the cat runs after it
- a run: a gallop in which the back rounds and stretches as much as the legs, after a mouse that scurries in, sits up to sniff
  the air, hears the cat, looks round and bolts
- a tail with moods: it ripples with each step, twitches with the ear, curls into a question mark for you, and taps
  its tip while the cat sits
- 27,000 particle hairs with 20 children each, combed by body region and very short on the face
- living eyes: they dart to a new spot before the head follows, the pupils widen when something catches its interest, and
  furry lids close over them in quick blinks and slow, friendly ones
- whiskers, and an ear flick now and then
- four coats: brown tabby with turquoise eyes, gray and ginger with gold ones, and gray tabby with green ones

It makes these videos of each cat, each with a transparent background and with a green screen:

| | length | camera |
|---|---|---|
| Side view | 6.9 s | fixed |
| Stop and look | 13.9 s | fixed; made for the walk across the screen |
| Sit down | 17.3 s | fixed; made for the walk across the screen |
| Belly up | 20.8 s | fixed; made for the walk across the screen |
| In the box | 27.7 s | fixed, and twice as wide; made for the walk across the screen |
| Ball of yarn | 18.5 s | fixed, and twice as wide; made for the walk across the screen |
| Run | 4 s | fixed, 60 frames a second; made for the chase across the screen |
| Mouse | 7.3 s | the same, but closer. One mouse for all cats |
| Cinematic | 10.4 s | leaves the side view and comes back to it: swings to the front of the cat and beyond; or goes a little behind it, round its front to the far side and back (13.9 s); or circles it once |

![The cat stops, looks at you with a slow blink, and walks on](docs/look.gif)

![The cat sits down, wraps its tail around itself, looks at you, gets up and walks on](docs/sit.gif)

![The cat sniffs at the floor and dabs at it, looks at you, lies down, rolls belly up with its paws in the air, gets up and walks on](docs/flop.gif)

![A box falls from above; the cat looks into it, leaps in, peeks over the rim and sits up; then the box turns over and walks off on four paws](docs/box.gif)

![A red ball of yarn rolls in; the cat stalks it, pounces, bats it about, hugs it lying on its side and kicks it with its hind legs; the ball gets away and the cat runs after it](docs/yarn.gif)

![A mouse scurries in, sits up and sniffs, and bolts as the cat comes running after it; then both race back](docs/chase.gif)

## What you need

- **The cat model**, a [free download on Sketchfab](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6)
  (choose the original FBX). Unpack it into the `model` folder: see [model/README.md](model/README.md).
- **The mouse model**, only for the chase: see [mouse_model/README.md](mouse_model/README.md).
- The box and the ball of yarn come with the project: see [box_model/README.md](box_model/README.md) and
  [yarn_model/README.md](yarn_model/README.md).
- **Blender 5.3** (made with 5.3.1)
- **ffmpeg**, which makes the videos. On Windows: `winget install Gyan.FFmpeg`, then open a new terminal or window
- A graphics card helps a lot. A Radeon RX 6600 takes about 5 seconds a frame: about 15 minutes for the side view, 28
  for the pause, 37 for the sit, 45 for the flop, 29 for the cinematic, and about 80 each for the box and the yarn; nearly twice that with `--clean fine`. Nvidia, Intel and Apple
  cards should work too, but only AMD on Windows has been tested.

## Make the videos

**On Windows**, double-click `render_ui.pyw`. Choose a cat, then ask for a video, a quick preview of it (a few minutes, half
size) or four test pictures (about a minute). **Render all eleven** asks for everything the cat has, with all three cameras, and
leaves out what is up to date. **For the stream** makes smaller videos, which is enough for a cat that walks across a
1280x720 stream and takes a third less time.

Each video says whether you have it in the quality and size you chose: **Ready ✓**, or what it lacks, such as **Not in 1280×720**,
with the size you do have and how long the other takes. Behind each size stands how many of the cat's eleven videos are ready in it. A larger
video also counts for the smaller size. Only one of each is kept: a new render replaces it when it is finished.

One thing renders at a time and the rest waits in line. The window shows when the line will be done, and its list lets you take
out a video, a whole cat or everything, or give all that waits the same quality and size. It also shows the progress and the
newest frame, and can stop, continue and play. **Free up space** deletes the single frames of finished videos (60 to 870 MB
each), after asking, and leaves those a render can still use. The window needs
[Python 3](https://www.python.org/downloads/); `pip install pillow` is optional and makes the pictures smoother.

**Or from a terminal** in this folder:

```
blender -b -P rig_model.py -- --render
blender -b -P rig_model.py -- --pause --render
blender -b -P rig_model.py -- --sit --render
blender -b -P rig_model.py -- --flop --render
blender -b -P rig_model.py -- --box --render
blender -b -P rig_model.py -- --yarn --render
blender -b -P rig_model.py -- --cinematic --render
blender -b -P rig_model.py -- --run --render
blender -b -P rig_model.py -- --mouse --render --res 640x360 --samples 40
```

The side view, the pause, the sit and the flop begin with the same walk. Whichever you render first, the others take those frames from it if
the settings are the same. If `blender` isn't on your PATH, use its full path.
The results go to `renders/model/`, for the other cats to `renders/gray/`, `renders/gray-tabby/` and `renders/ginger/`,
and the mouse's to `renders/mouse/`:

| file | for |
|---|---|
| `cat_model_walk_alpha.webm`, and the same with `pause`, `sit`, `flop`, `box`, `yarn`, `run`, `mouse` and `cinematic` | OBS Media Source with Loop on; transparent |
| `cat_model_walk_green.mp4`, and the same with `pause`, `sit`, `flop`, `box`, `yarn`, `run`, `mouse` and `cinematic` | a Chroma Key filter; the green is `#00ff00` |
| `cat_model_walk.js`, and the same with `pause`, `sit`, `flop`, `box`, `yarn`, `run`, `mouse` and the `cinematic` ones | `play.html`: how long the steps are in that video. Keep it next to it |

The cinematic has a video for each camera: `cinematic_swing`, `cinematic_back`, and plain `cinematic` for the circle.

The walk across the screen (below) switches between the side view, the pause, the sit, the flop and the cinematics, whose cameras begin
and end at the side view. Render them with the same options, or the cat changes a little on the way.

## Play them

`play.html` loops the side view on green; while that isn't rendered, the stop and look. Add these to its address, joined with `&`:

| | |
|---|---|
| `?cat=gray` | another cat: `gray`, `gray-tabby` or `ginger` (default: the brown one) |
| `?v=cinematic` | the camera that swings in front of the cat, or if that isn't rendered one of the other two |
| `?v=cinematic&camera=back` | the one that goes round and comes back; `camera=circle`: the one that circles it; `camera=swing`: only the one in front |
| `?v=pause` | the clip in which the cat stops and looks |
| `?v=sit` | the clip in which it sits down |
| `?v=flop` | the clip in which it rolls belly up |
| `?v=box` | the clip with the box |
| `?v=yarn` | the clip with the ball of yarn |
| `?v=run`, `?v=mouse` | the cat's run, and what the mouse does |
| `?walk=1` | the cat walks across the window now and then. Sometimes it stops, sits down or rolls belly up to look at you, or the camera goes around it. About one time in five a mouse comes by first, and the cat runs after it. About one time in eight a box falls from above, and the cat leaps in. And just as often a ball of yarn rolls in to play with. It never does the same twice in a row. Click the window to call it |
| `&size=30` | with `walk`: the cat's picture is 30 % of the window's height (default 50) |
| `&stop=look` | with `walk`: it stops and looks at you on every crossing. `stop=sit`: it sits down every time; `stop=flop`: it rolls belly up; `stop=cinematic`: the camera goes around it, each time in one of the ways you have rendered (`&camera=swing`, `back` or `circle`: always in that one); `stop=chase`: it runs after the mouse; `stop=box`: the box falls in; `stop=yarn`: the ball of yarn rolls in; `stop=no`: it just walks |
| `&rest=120` | with `walk`: it stays away for up to 120 seconds between two crossings (default 20) |
| `&on=scene` | with `walk`, in OBS: it crosses only when you change the scene |
| `&on=live` | with `walk`, in OBS: it crosses when the stream or the virtual camera starts. `&on=scene,live` does both |
| `&goal=1` | with `walk`: it runs across and back as soon as you score in Rocket League. That takes the run, and Goal Reactor, a separate program that tells the page about your goals on this PC (`http://127.0.0.1:8766/goals`). `&on=goal`: it comes only then |
| `?bg=transparent` | no background, for OBS; or a colour, like `?bg=0000ff` |

To let the cat walk over your stream, add a **Browser** source in OBS as wide as the canvas. Leave **Local file** off,
because it doesn't take the options, and set the URL to
`file:///C:/path/to/blender-cat/play.html?walk=1&bg=transparent`.

For `on=scene`, the same source has to be in every scene where the cat may appear: copy it, then **Paste (Reference)** in
the others. Keep **Shutdown source when not visible** and **Refresh browser when scene becomes active** off, or the page
reloads instead of walking.

Without the "stop and look", the "sit down", the "belly up", the "in the box", the "ball of yarn" or the cinematic video the cat still crosses, but leaves that part out. The chase
takes both the run and the mouse. "Stop and look" also
works without the side view, because it brings a walk of its own.

## Options

They go after the `--`:

| option | |
|---|---|
| `--stills 1,27` | just these frames, as pictures |
| `--preview` | instead of `--render`: a quick preview of the video, half size and every other frame |
| `--pictures` | instead of `--render`: four moments of the video in full quality, on one sheet |
| `--frames 5` | just the first frames, in a folder of their own; finished frames and videos stay untouched |
| `--resume` | with `--render`: keep the frames already there, if they were made with the same options |
| `--encode-only` | rebuild the videos from the finished frames |
| `--no-encode` | with `--render`: the frames only, no videos (works without ffmpeg) |
| `--res 1920x1080` | picture size (default 1280x720) |
| `--res 800x450 --samples 40` | what the window calls "For the stream" |
| `--samples 48` | cleaner picture, slower (default 20) |
| `--clean fine` | take the last grain out more carefully: a little calmer, nearly twice as slow (default `fast`) |
| `--coat gray` | another cat: `gray`, `gray-tabby` or `ginger` (default `brown`) |
| `--orbit back` | the cinematic's camera: `swing`, `back` or `circle` (default `swing`) |
| `--fur 0` | no fur, much faster |
| `--hairs 10000` | thinner fur (default 22000 for the body, each with 20 children; ears and face get their own on top) |
| `--cam 0` | exact profile (default: turned 12 degrees) |
| `--green 0000ff` | another key colour |
| `--save cat.blend` | keep the Blender scene |
| `--out folder` | another place for the results |
| `--ffmpeg path` | ffmpeg, if it is not on the PATH |

## How it works

- `gait.py` is the walk: where each paw is at any moment, how it rolls over its toes, and how the body swings. The length of
  the stride follows from the footprints.
- `pause.py` plans the stop: the footprints of the last and first steps, the body's speed, the look and the blink.
- `sit.py` plans the sit: how the body moves back over the hind feet, the steps of the front paws, when each part of the body goes down and comes up, and the pose itself,
  which was set against photos of real cats sitting.
- `flop.py` is the roll: the sniff, the dab, how each leg hangs while the cat lies, and when shoulders, hips and head turn over, each
  in its own time. `rig_model.py` then measures the skin, so that the cat rests on the floor with its shoulders and its rump.
- `box.py` is everything the box does, and what the cat does with it: the fall, the leap, where it hides, and the walk under the box.
  `rig_box.py` builds the box: its flaps, the cardboard and the print. `play.html` lets it fall from the top of the window.
- `yarn.py` is the play with the ball of yarn: where ball and paws are at any moment, how the ball rolls, and how its loose thread falls
  and drags. The leap comes from `box.py` and the roll from `flop.py`, with other timings. `rig_yarn.py` puts ball and thread into the scene.
- `run.py` is the gallop: when each paw lands, how the back bends, and how the thigh muscles follow the knees.
- `mouse.py` is everything the mouse does, and `rig_mouse.py` builds it: skeleton, fur, eyes and whiskers. The chase itself is in
  `play.html`, which draws both videos into one picture and lets the cat start so that it is right behind the mouse at the end.
- `eyes.py` decides where the cat looks, how wide its pupils are, and how the lids move.
- `tail.py` is the tail: how it is carried, and what it does when.
- `rig_model.py` reshapes the cat, finds the matching joints on the mesh, drives them with that walk, and adds the fur, eyes
  and lights. `COATS` holds the colours, `IRISES` and `EYES` those of the eyes. `LONGER`, `RISE`, `SLIM`, `NECK` and `HEAD` set its build, `RELIEF` and `LIP` shape the face.
- `render_ui.pyw` is the window that starts and follows the renders.

Blender grows the hair on the first frame it renders. The script therefore always starts with a tiny throwaway picture of
the same moment; otherwise the fur would change slightly between runs and shimmer in the loop.

## Credits and licence

The cat's sculpted shape and painted coat are not ours; we don't know who first made them. It was published as
[Cat v1](https://free3d.com/3d-model/cat-v1--522281.html) by `printable_models` on Free3D, and downloaded here through
[empire2ofearth's upload](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6) on
Sketchfab. The skeleton, walk, fur, eyes and lighting are added by this project.

The mouse is [Rat - 3D printable](https://www.cgtrader.com/free-3d-models/animal/mammal/rat-3d-printable) by `danilodivendra` on
CGTrader, under its Royalty Free License, No AI: see [mouse_model/README.md](mouse_model/README.md).

The box is [Cardboard Box – PSX Style](https://sketchfab.com/3d-models/cardboard-box-psx-style-e8e936db3531424ca27da68ae43385f8) by
[Claudjr96](https://sketchfab.com/Claudjr96) on Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Its flaps are shorter here,
and it has new paint.

The ball of yarn is made from [Yarn Photogrammetry](https://sketchfab.com/3d-models/yarn-photogrammetry-45081a59cf20432cb9a99cd746937240)
by [Mandymat](https://sketchfab.com/Mandymat) on Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): rounded, closed
and made lighter here.

The code is under the [MIT licence](LICENSE). That does **not** cover the cat and mouse models, or pictures and videos made from
them, including the GIFs above: those depend on the models' own terms.
