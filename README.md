# Kirby's Star Stacker DX

A Game Boy Color colorization of *Kirby's Star Stacker*, HAL Laboratory's 1997 puzzle game for the Game Boy. The majority of the game takes its colors from the Super Famicom version, *Kirby no Kirakira Kids*. The title screen is inspired by the one seen when playing on a Super Game Boy, with some adjustments. The patched game plays on a Game Boy Color only. This is an IPS and BPS patch for the original ROM.

<p align="center"><img src="kss/images/title.png" width="320" height="288" alt="The title screen on a pale sky blue: KIRBY'S in pink with a small DX mark beside it, pink Kirby with red shoes holding a gold star, STAR STACKER in orange, and pink, orange, green, and blue star outlines around them, above a blue copyright band."></p>

## Screenshots

<p align="center">
  <img src="kss/images/rc_play.png" width="320" height="288" alt="Round Clear Normal: orange Rick, blue Kine, purple Coo, and gold star blocks on a pale sky with blue clouds, in a pink frame with blue King Dedede in the side panel."><br>
  <em>Round Clear: Rick, Kine and star blocks, with King Dedede in the side panel.</em>
</p>

<p align="center">
  <img src="kss/images/chal_play.png" width="320" height="288" alt="Challenge: purple Coo, orange Rick, and blue Kine blocks and a gray bomb on a pale mint board with star outlines, in a green frame."><br>
  <em>Challenge: Coo, Rick and Kine blocks and a bomb, in a green frame.</em>
</p>

<p align="center">
  <img src="kss/images/space.png" width="320" height="288" alt="The space ending: Kirby in a blue and white spaceship beside Kine, Rick, and Coo in their own ship, among gold stars in a dark blue sky."><br>
  <em>The space ending: Kirby in a spaceship beside Kine, Rick, and Coo in their own ship.</em>
</p>

## Patching

1. Find your own copy of the ROM.
   - File: `Kirby's Star Stacker (USA, Europe) (SGB Enhanced).gb`
   - CRC32: `91300898`
   - SHA-1: `3999993d31e457bb279efac3e4a65fe4967ba861`
2. Download `kss-dx.bps` or `kss-dx.ips` from the [latest release](https://github.com/DX-Patches/kirbys-star-stacker-dx/releases/latest). Use the BPS patch if your patcher supports it.
3. Apply it with a patcher, such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) in a browser or [Floating IPS](https://github.com/Alcaro/Flips). The BPS patch refuses a ROM that isn't the one above. The IPS patch doesn't check.
4. Check the result. The build names it `kss-dx.gbc`. The current build has CRC32 `FEE05BE9` and SHA-1 `b6867bb6d63940a86fc2b87139b87c5db1e53f12`.

## Playing

The patched ROM is 512 KB, twice the size of the original, and still uses the MBC1 mapper with its battery save. It needs a Game Boy Color, or an emulator or flash cart that runs Game Boy Color games. A Game Boy Advance plays Game Boy Color games too.

## Building

To build the patch yourself, see [BUILDING.md](kss/BUILDING.md).

## Credits

- **Kirby's Star Stacker** by HAL Laboratory and Nintendo
- **Kirby no Kirakira Kids** by HAL Laboratory and Nintendo, the Super Famicom version the block colors come from
- **RGBDS** by gbdev, the assembler and linker
- **mGBA** by endrift, the emulator it was tested in
- **PyBoy** by Mads Ynddal, the emulator that records the game's pictures and runs the random play

## License

Kirby's Star Stacker DX is free software under the [GNU General Public License, version 3 or later](LICENSE).

Kirby's Star Stacker DX isn't affiliated with Nintendo or HAL Laboratory.

---

*This project was made with AI assistance. For more information, see [my AI usage statement](https://github.com/cmyksoda/cmyksoda/blob/main/AI_USAGE.md).*
