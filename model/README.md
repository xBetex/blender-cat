# Put the cat model here

The model is not part of this project, so you need to download it once.

1. Open **[Cat 3D Model (FREE) on Sketchfab](https://sketchfab.com/3d-models/cat-3d-model-free-0db8c53b5b3d474b8a7c90e2350994f6)**,
   uploaded by `empire2ofearth`. Downloading needs a Sketchfab account.
2. Choose the **original format (FBX)**, 3.4 MB. The converted ones (glTF, GLB, USDZ) won't work here.
3. Unpack it into this folder. It should look like this:

```
model/
  source/cat.fbx
  textures/Cat_diffuse.jpeg
```

This project was made and tested with exactly these files.

It has to be this cat, with 35,290 vertices. The skeleton, eyes and fur are placed at points measured on this mesh, so
the script stops if it finds a different one.

## The same cat elsewhere

[Cat v1 on Free3D](https://free3d.com/3d-model/cat-v1--522281.html), by `printable_models`, shows the same cat, and
is the earliest page we found for it (2018). Its downloads were failing in December 2026, so that file is untested.
The script also reads the older `12221_Cat_v1_l3.obj` with its `Cat_diffuse.jpg`, which we have tested.

## About the licence

The pages disagree. Sketchfab shows Creative Commons Attribution, chosen by the uploader; Free3D shows a **personal
use** licence; and a copy of the original file is dated 2011, before both. Until that is clear, the safe course is to
treat the cat as personal use only, and not to share the mesh, its texture, or the `.blend` files the script saves
(they contain both).

Git ignores everything in this folder except this file. Please keep it that way.
