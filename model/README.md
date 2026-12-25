# Put the cat model here

The model is not part of this project. Its download page marks it for **personal use**, so it can't be shipped here.

1. Open [Cat v1 on Free3D](https://free3d.com/3d-model/cat-v1--522281.html), uploaded by `printable_models`, and read its terms.
2. Download it and unpack everything into this folder. Subfolders are fine.

The script looks for two files:

| what | usual name |
|---|---|
| the mesh | `12221_Cat_v1_l3.obj` (an `.fbx` of the same mesh works too) |
| its painted coat | `Cat_diffuse.jpg` (any image with "diffuse" in its name) |

It has to be this exact cat, with 35,290 vertices. The skeleton, eyes and fur are placed at points measured on this
mesh, so the script stops if it finds a different one.

## About other copies

The same mesh is on Sketchfab and elsewhere under several names, some of them marked Creative Commons. Those uploads
date from 2019 or later, while a copy of the original file is dated December 2011, so the uploaders may not have had
the right to choose that licence. The Free3D page is the earliest source we found.

Git ignores everything in this folder except this file. Please keep it that way, and don't publish the `.blend` files
the script saves: they contain the mesh and its texture.
