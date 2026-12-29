# Tanks

Everything here is written by `tools/sprocket/export.py`; do not edit it by hand.

- **Hulls, turrets, mantlets, skirts, armour and gun shapes**: the author of this
  game, from their own vehicle blueprints for Sprocket (faction `cz-tree` and the
  files listed in `tools/sprocket/roster.py`).
- **Wheels, tracks, hatches, lights, tools, stowage, machine guns and all other
  fittings**: modelled for this project as code in `tools/sprocket/parts.py` and
  `tools/sprocket/running.py`. They stand for parts of Sprocket at about the same
  size. None of Sprocket's meshes, textures or decals are used.
- **Paint, camouflage, dust and wear**: vertex colours made by
  `tools/sprocket/paintwork.py`, in our own patterns.
- **Track texture** (256 x 256, inside each glb): made by the same file.
- **Paint texture** (1536 x 1536, inside each glb): the same colours with shade,
  wear and dust, computed from the model by `tools/sprocket/bake.py`.
- **National markings** (Czechoslovakia, Germany, Switzerland, Romania,
  Lithuania, Iran, Turkey, France, Brazil, the Soviet Union, the United States): drawn as triangles by `tools/sprocket/skin.py`.

- **Pictures in `thumbs/`**: renders of these models by `tools/sprocket/thumbs.py`.

Nothing was downloaded. `contact-sheet.png` and `armour-sheet.png` are test
renders by `tools/sprocket/render.py`.
