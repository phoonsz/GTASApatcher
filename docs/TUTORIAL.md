# Tutorial

**English** · [Português](TUTORIAL.pt-BR.md)

## 1. What the program does

The game's program on the disc is one file, `EBOOT.BIN`. SA_Patcher takes your original one, applies the patches you
tick and writes a new one. Your file is never changed; every build goes to a new folder under `EBOOTs`.

## 2. Why the EBOOT and the resigner are separate

- **The EBOOT is Rockstar's program.** This project may not distribute it, patched or not. That is why it cannot ship a
  ready-made patched file: each person builds their own from their own copy.
- **The patches are not copies of the game.** They are scripts and our own compiled code that say what to change and at
  which address.
- **Signing.** A PS3 executable is encrypted and signed. Turning `EBOOT.BIN` into the readable `EBOOT.ELF` and back
  needs a third-party tool with its own keys (a "resigner"). It is not ours and we have no right to distribute it.

**Your responsibility.** Obtaining the executable, the game files and any resigner or decryption tool, and using them
on your console, is up to you and the law where you live. The developer of this program does not provide them, does not
link to them, does not give support for them and is not responsible for what happens to your console, account or data.

## 3. What you need

1. A PS3 that can run homebrew, and your own copy of GTA San Andreas PS3 (BLUS31584).
2. Your own `EBOOT.BIN` from that game, or the `EBOOT.ELF` you decrypted from it.
3. A way to sign the result (your own resigner).
4. For the PS2 grass only: files from your own PS2 copy of the game (section 5).

## 4. Step by step

1. Put `SA_Patcher.exe` in an empty folder.
2. Put your `EBOOT.BIN` or `EBOOT.ELF` next to it.
3. Optional: if your resigner is `scetool`, put it in a folder named `resigner` next to the program; the program then
   decrypts, signs and checks the result by decrypting it again. It signs with key revision 0A, firmware 3.55.
   Without that folder, give `EBOOT.ELF`; the result is an unsigned `EBOOT.ELF` that you sign yourself.
4. Start the program. It downloads the current patches.
5. Choose patches. The simple view shows what each one gives and what it can make worse.
6. Press **BUILD**. The result is in `EBOOTs\<name>\`, with `patches.txt` listing what is inside.
7. Copy your original EBOOT somewhere safe, then install the new one in the game's `PS3_GAME/USRDIR`.

## 5. Your game files

### 5.1 To build the grass patches

Copy these from your **PS2** game into the `gamefiles` folder next to the program (the button *Your game files* opens
it):

```
gamefiles/DATA/PLANTS.DAT
gamefiles/DATA/SURFINFO.DAT
gamefiles/MODELS/GRASS/GRASS2_1.DFF … GRASS2_4.DFF
gamefiles/MODELS/GRASS/GRASS3_1.DFF … GRASS3_4.DFF
```

The program reads the grass tables and shapes from them while it builds. They never leave your computer.

### 5.2 To see the grass on the console

The EBOOT draws the grass with a texture and ten models that must be in `USRDIR/mods`, made from your own files:

- `mods/texdb/gta3.img` and `mods/data/maps/generic/procobj.ide`: `tools/grassbuild_ps2.py`
- the grass texture in `mods/texdb/txd`: `tools/grasstex_gain.py --atlas`, from the PS2 `txgrass` textures

Both scripts need tools to edit the mobile texture database and IMG files that are **not** part of this repository.
This is the hardest part today; a helper that does it in one step would be a very welcome contribution.

## 6. The mods folder

With the *Mods folder* patch, a file in `USRDIR/mods/<path of the game file>` replaces the game's file. Spell the path
as the game's archives do. Keep the `.obb`, `.zip` and `.idx` files.

## 7. If something goes wrong

Put your original `EBOOT.BIN` back and empty `USRDIR/mods`. Then turn patches on a few at a time to find the one.
Report it in the repository's issues with the `patches.txt` of the build.
