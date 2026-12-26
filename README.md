# Blender Cat

![A furry brown tabby walking while the camera circles it](docs/cat.gif)

A furry tabby that walks in a seamless loop, built and rendered by a Python script in Blender. Made as a stream
overlay for OBS.

The script takes a plain sculpted cat and adds:

- a lean build: longer legs, a slimmer and longer trunk, a lower neck
- a face with more shape: whisker pads, cheeks, a pink nose and a calm mouth
- a skeleton and a calm four-beat walk, with the legs solved so the paws stay on the floor
- a pause: it slows down, stands, looks at you with a slow blink, and walks on
- a sit: it steps up with its hind feet, sits down, wraps its tail around itself, looks at you, and gets up again
- a tail with moods: it ripples with each step, twitches with the ear, curls into a question mark for you, and taps
  its tip while the cat sits
- 27,000 particle hairs with 20 children each, combed by body region and very short on the face
- glossy eyes with slit pupils, eyelids and a slow blink, whiskers, and an ear flick now and then
- a head that looks around

It makes four videos, each with a transparent background and with a green screen:

| | length | camera |
|---|---|---|
| Side view | 6.9 s | fixed |
| Stop and look | 13.9 s | fixed; made for the walk across the screen |
| Sit down | 17.3 s | fixed; made for the walk across the screen |
| Cinematic | 10.4 s | one full orbit around the cat |

![The cat stops, looks at you with a slow blink, and walks on](docs/look.gif)

![The cat sits down, wraps its tail around itself, looks at you, gets up and walks on](docs/sit.gif)

## What you need

- **The cat model**, a [free download on Sketchfab](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6)
  (choose the original FBX). Unpack it into the `model` folder: see [model/README.md](model/README.md).
- **Blender 5.3** (made with 5.3.1)
- **ffmpeg**, which makes the videos. On Windows: `winget install Gyan.FFmpeg`, then open a new terminal or window
- A graphics card helps a lot. A Radeon RX 6600 takes about 9 seconds a frame: 26 minutes for the side view, 46
  for the pause, 60 for the sit and 48 for the cinematic. Nvidia, Intel and Apple cards should work too, but only AMD on
  Windows has been tested.

## Make the videos

**On Windows**, double-click `render_ui.pyw`. It shows the progress, the time left and the newest frame, and has buttons
to render, stop, continue and play. It needs [Python 3](https://www.python.org/downloads/); `pip install pillow` is
optional and makes the preview smoother.

**Or from a terminal** in this folder:

```
blender -b -P rig_model.py -- --render
blender -b -P rig_model.py -- --pause --render
blender -b -P rig_model.py -- --sit --render
blender -b -P rig_model.py -- --cinematic --render
```

Render the side view first: the pause and the sit reuse its frames. If `blender` isn't on your PATH, use its full path. The results go to `renders/model/`:

| file | for |
|---|---|
| `cat_model_walk_alpha.webm`, and the same with `pause`, `sit` and `cinematic` | OBS Media Source with Loop on; transparent |
| `cat_model_walk_green.mp4`, and the same with `pause`, `sit` and `cinematic` | a Chroma Key filter; the green is `#00ff00` |

The walk across the screen (below) switches between the side view, the pause and the sit. Render them with the same options, or the
cat changes on the way, for example its coat with `--coat`.

## Play them

`play.html` loops the side view on green. Add these to its address, joined with `&`:

| | |
|---|---|
| `?v=cinematic` | the orbiting camera |
| `?v=pause` | the clip in which the cat stops and looks |
| `?v=sit` | the clip in which it sits down |
| `?walk=1` | the cat walks across the window now and then, sometimes stopping or sitting down to look at you. Click the window to call it |
| `&size=30` | with `walk`: the cat's picture is 30 % of the window's height (default 50) |
| `&rest=120` | with `walk`: it stays away for up to 120 seconds between two crossings (default 20) |
| `&on=scene` | with `walk`, in OBS: it crosses only when you change the scene |
| `&on=live` | with `walk`, in OBS: it crosses when the stream or the virtual camera starts. `&on=scene,live` does both |
| `?bg=transparent` | no background, for OBS; or a colour, like `?bg=0000ff` |

To let the cat walk over your stream, add a **Browser** source in OBS as wide as the canvas. Leave **Local file** off,
because it doesn't take the options, and set the URL to
`file:///C:/path/to/blender-cat/play.html?walk=1&bg=transparent`.

For `on=scene`, the same source has to be in every scene where the cat may appear: copy it, then **Paste (Reference)** in
the others. Keep **Shutdown source when not visible** and **Refresh browser when scene becomes active** off, or the page
reloads instead of walking.

Without the "stop and look" or the "sit down" video the cat still crosses, but leaves that part out.

## Options

They go after the `--`:

| option | |
|---|---|
| `--stills 1,27` | just these frames, as pictures |
| `--frames 5` | quick test in its own folder; finished frames and videos stay untouched |
| `--resume` | with `--render`: keep the frames already there |
| `--encode-only` | rebuild the videos from the finished frames |
| `--no-encode` | with `--render`: the frames only, no videos (works without ffmpeg) |
| `--res 1920x1080` | picture size (default 1280x720) |
| `--samples 48` | cleaner picture, slower (default 20) |
| `--coat ginger` | ginger like the model's own paint, instead of the brown tabby |
| `--fur 0` | no fur, much faster |
| `--hairs 10000` | thinner fur (default 22000 for the body, each with 20 children; ears and face get their own on top) |
| `--cam 0` | exact profile (default: turned 12 degrees) |
| `--green 0000ff` | another key colour |
| `--save cat.blend` | keep the Blender scene |
| `--out folder` | another place for the results |
| `--ffmpeg path` | ffmpeg, if it is not on the PATH |

## How it works

- `catrig.py` is the walk: footfalls, leg joints and body for any moment of the stride. It is plain Python, ported
  from an earlier 2D version of this cat called cat44, which is not in this repository.
- `pause.py` plans the stop: the footprints of the last and first steps, the body's speed, the look and the blink.
- `sit.py` plans the sit: the steps on the spot, when each part of the body goes down and comes up, and the pose itself,
  which was set against photos of real cats sitting.
- `tail.py` is the tail: how it is carried, and what it does when.
- `rig_model.py` reshapes the cat, finds the matching joints on the mesh, drives them with that walk, and adds the fur, eyes
  and lights. `LONGER`, `RISE`, `SLIM`, `NECK` and `HEAD` set its build, `RELIEF` and `LIP` shape the face.
- `render_ui.pyw` is the progress window.

Blender grows the hair on the first frame it renders. The script therefore always starts with a tiny throwaway picture of
the same moment; otherwise the fur would change slightly between runs and shimmer in the loop.

## Credits and licence

The cat's sculpted shape and painted coat are not ours; we don't know who first made them. It was published as
[Cat v1](https://free3d.com/3d-model/cat-v1--522281.html) by `printable_models` on Free3D, and downloaded here through
[empire2ofearth's upload](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6) on
Sketchfab. The skeleton, walk, fur, eyes and lighting are added by this project.

The code is under the [MIT licence](LICENSE). That does **not** cover the cat model, or pictures and videos made from
it, including the GIFs above: those depend on the model's own terms.
