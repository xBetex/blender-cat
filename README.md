# Blender Cat

![A furry brown tabby walking while the camera circles it](docs/cat.gif)

A furry tabby that walks in a seamless loop, built and rendered by a Python script in Blender. Made as a stream
overlay for OBS.

The script takes a plain sculpted cat and adds:

- a skeleton and a calm four-beat walk, with the legs solved so the paws stay on the floor
- 22,000 particle hairs with 20 children each, combed by body region
- glossy eyes with slit pupils, eyelids and a slow blink, whiskers, and an ear flick now and then
- a head that looks around, and a raised, swaying tail

It makes two videos, each with a transparent background and with a green screen:

| | length | camera |
|---|---|---|
| Side view | 6.9 s | fixed |
| Cinematic | 10.4 s | one full orbit around the cat |

## What you need

- **The cat model**, a [free download on Sketchfab](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6)
  (choose the original FBX). Unpack it into the `model` folder: see [model/README.md](model/README.md).
- **Blender 5.3** (made with 5.3.1)
- **ffmpeg**, on the PATH
- A graphics card helps a lot. A Radeon RX 6600 takes about 9 seconds a frame: 26 minutes for the side view, 50 for the
  cinematic. Nvidia, Intel and Apple cards should work too, but only AMD on Windows has been tested.

## Make the videos

**On Windows**, double-click `render_ui.pyw` (it needs Python). It shows the progress, the time left and the newest
frame, and has buttons to render, stop, continue and play.

**Or from a terminal** in this folder:

```
blender -b -P rig_model.py -- --render
blender -b -P rig_model.py -- --cinematic --render
```

If `blender` isn't on your PATH, use its full path. The results go to `renders/model/`:

| file | for |
|---|---|
| `cat_model_walk_alpha.webm`, `cat_model_cinematic_alpha.webm` | OBS Media Source with Loop on; transparent |
| `cat_model_walk_green.mp4`, `cat_model_cinematic_green.mp4` | a Chroma Key filter; the green is `#00ff00` |

`play.html` loops the side view on green. Add `?v=cinematic` for the other one, or `?bg=transparent` for no background.

## Options

They go after the `--`:

| option | |
|---|---|
| `--stills 1,27` | just these frames, as pictures |
| `--frames 5` | quick test in its own folder; finished frames and videos stay untouched |
| `--resume` | with `--render`: keep the frames already there |
| `--encode-only` | rebuild the videos from the finished frames |
| `--res 1920x1080` | picture size (default 1280x720) |
| `--samples 48` | cleaner picture, slower (default 20) |
| `--coat ginger` | the model's own colours instead of the brown tabby |
| `--fur 0` | no fur, much faster |
| `--cam 0` | exact profile (default: turned 12 degrees) |
| `--green 0000ff` | another key colour |
| `--save cat.blend` | keep the Blender scene |

## How it works

- `catrig.py` is the walk: footfalls, leg joints, body and tail for any moment of the stride. It is plain Python, ported
  from an earlier 2D version of this cat called cat44.
- `rig_model.py` finds the matching joints on the mesh, drives them with that walk, and adds the fur, eyes and lights.
- `render_ui.pyw` is the progress window.

Blender grows the hair on the first frame it renders. The script therefore always starts at frame 1; otherwise the
fur would change slightly between runs and shimmer in the loop.

## Credits and licence

The cat's sculpted shape and painted coat are not ours; we don't know who first made them. It was published as
[Cat v1](https://free3d.com/3d-model/cat-v1--522281.html) by `printable_models` on Free3D, and downloaded here through
[empire2ofearth's upload](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6) on
Sketchfab. The skeleton, walk, fur, eyes and lighting are added by this project.

The code is under the [MIT licence](LICENSE). That does **not** cover the cat model, or pictures and videos made from
it, including the GIF above: those depend on the model's own terms.
