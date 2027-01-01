# Tanks

Everything here is written by `tools/sprocket/export.py`; do not edit it by hand.

- **Hulls, turrets, mantlets, skirts, armour and gun shapes**: the author of this
  game, from their own vehicle blueprints for Sprocket (faction `cz-tree` and the
  files listed in `tools/sprocket/roster.py`).
- **Wheels, tracks, hatches, lights, tools, stowage, machine guns and all other
  fittings**: modelled for this project as code in `tools/sprocket/parts.py` and
  `tools/sprocket/running.py`, and extra ones for plain tanks in
  `tools/sprocket/fittings.py`. They stand for parts of Sprocket at about the same
  size. None of Sprocket's meshes, textures or decals are used.
- **Paint and camouflage**: made by `tools/sprocket/paintwork.py` in our own
  patterns, with colours for each tank in `tools/sprocket/looks.py`.
- **Track textures** (4 of 512 x 512, inside each glb): made by the same file.
- **Skin textures** (colour, normals, material, and occlusion with wear and
  dirt, inside each glb): computed from the model by `tools/sprocket/bake.py`.
- **National markings** (Czechoslovakia, Germany, Switzerland, Romania,
  Lithuania, Iran, Turkey, France, Brazil, the Soviet Union, the United States,
  Belgium, Spain): drawn as triangles by `tools/sprocket/skin.py`.

- **Pictures in `thumbs/`**: renders of these models by `tools/sprocket/thumbs.py`.

Nothing was downloaded. `contact-sheet.png` and `armour-sheet.png` are test
renders by `tools/sprocket/render.py`.
