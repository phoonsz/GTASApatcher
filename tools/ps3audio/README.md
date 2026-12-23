# ps3audio: PS2 / PC sound files for the PS3 game
`python tools\ps3audio\build.py OUTDIR --ps2 PS2_GAME --pc PC_GAME --ps3 ORIGINAL_USRDIR` makes `audio\SFX` and `audio\STREAMS` (4.9 GB) from the
owner's own copies; they go in `USRDIR\mods\audio` and need the patches `ps2audio`, `ps2songs` and `modsmem`. Game files: never publish.
Needs Windows, Python and MSYS2's gcc (`C:\msys64\ucrt64\bin`). PS2_GAME is the folder with `AUDIO` (SLUS_209.46 v1.03), PC_GAME the one with `audio`.
- `adpcm2mp3.c`: PS2 track -> MP3 48000 Hz stereo with the encoder of Windows (Media Foundation), nothing to install.
- Blocks are 135168 bytes: with 2 channels the last 4 KB are empty. Some tracks have another order on the disc (`ORDER` in build.py).
- PS2 track: 8000 bytes of beats, 8 x (bytes per channel, rate), channel count, blocks of [2 KB bass L, 2 KB bass R only
  with 4 channels][64 KB L][64 KB R], SPU2 ADPCM at 24000 Hz. The bass pair (750 Hz) is a copy for the bass setting: the patch makes it in
  the game from the track itself. 24000 -> 48000 Hz with the SPU2's interpolation (table in `patches\ghidra\scripts\ps2audio\tables.h`).
- `.osw` = stored zip, `.osw.idx` = count, then (offset of the data, size, name length u16, name) per file.
- Delay of the Windows encoder = 672 samples (+ 529 of the decoder): a track of the disc against its decoded MP3, with the
  stock files as the check of the decoder (LAME, 576). It is in the Info frame, so mpg123 plays exactly the disc's samples.
