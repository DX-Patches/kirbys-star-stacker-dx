# Building Kirby's Star Stacker DX

The build reads the original ROM, records the game's pictures in PyBoy, assembles the color engine with RGBDS, and writes the patched ROM (`kss-dx.gbc`) and both patches to `project-data/kss/build/`. Run the commands from the repository's root folder.

1. Install [RGBDS](https://rgbds.gbdev.io/) (`rgbasm` and `rgblink`), Python 3, [Pillow](https://python-pillow.org/), and [PyBoy](https://github.com/Baekalfen/PyBoy). The patch was built with RGBDS 1.0.4 and PyBoy 2.9.0.
2. Build:

   ```sh
   python3 kss/build.py path/to/rom.gb
   ```

   Put the ROM's path in quotes if its file name has spaces or parentheses. The first run plays the original in PyBoy to record its pictures and keeps them in `project-data/kss/snapshots/`, so later runs are faster.

The build stops if the color data outgrows the ROM. It also applies each patch to the original ROM and compares the result with the ROM it built.
