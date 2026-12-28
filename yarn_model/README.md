# The ball of yarn

This model comes with the project, so there is nothing to download.

It is made from "[Yarn Photogrammetry](https://sketchfab.com/3d-models/yarn-photogrammetry-45081a59cf20432cb9a99cd746937240)" by
[Mandymat](https://sketchfab.com/Mandymat) on Sketchfab, a scan of real yarn, licensed under
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0). You may use, change and share it,
also commercially, as long as you credit Mandymat. That goes for pictures and videos of it, too.

`yarn_ball.glb` is a changed version of the scan. The original stood on a table, so it is lopsided and open underneath, and it has
770,000 faces. `make_yarn.py` evens out the big dents, closes the hole with a piece of the scan's own top, winds bands of thread
around it, and leaves out most of the faces. To make it anew, put the original GLB (30 MB) into this folder and run
`blender -b -P make_yarn.py`.

The loose thread isn't part of the scan: `yarn.py` works out how it falls and drags.
