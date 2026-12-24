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

## 4. Folders and tools

Open **Folders & tools** and choose what you have. Everything stays on your computer.

| Field | What to choose |
|---|---|
| PS3 game folder | your `PS3_GAME` folder (with `USRDIR` and `PARAM.SFO`) |
| PS2 game folder | your extracted PS2 disc (with `DATA` and `MODELS`), for the grass |
| Original EBOOT | only if it is not the one in the game folder |
| Resigner | your `scetool.exe`; without it the result is an unsigned `EBOOT.ELF` |
| GTASAtool | your `GTASAtool.exe`, for the grass files |

GTASAtool ([download](https://github.com/phoonsz/GTASAtool), free) and the resigner are separate programs that are **not** part of this repository.

## 5. Step by step

1. Put `SA_Patcher.exe` in an empty folder and start it. It downloads the current patches.
2. Set the folders (section 4).
3. Choose patches. Each card shows what the patch gives and what it can make worse. Some have a choice of their own on the
   card while they are on: *Player skin* asks for the name of the model.
4. What happens with the game folder:
   - **Put it in my game folder** (next to the build button): the new `EBOOT.BIN` goes into the game folder and the unpatched one is kept as
     `EBOOT.BIN.bak`. Later builds start from that `.bak`. To undo, delete `EBOOT.BIN` and rename `.bak` back.
   - **Block game updates** (a patch under Essentials): sets the version in `PARAM.SFO` to 99.99 so the console does not ask for a game update. The
     original is kept as `PARAM.SFO.bak`; build again with it off to restore it.
   - **Files of the patches**: made by themselves. With the PS2 grass on, for example, GTASAtool makes `mods/texdb/gta3.img`,
     `mods/data/maps/generic/procobj.ide` and the grass texture in `mods/texdb/txd` from your two games. Files that
     were already in `mods` are used as the base and kept once as `.bak`.
5. Press **Build my game**. Every build stays in `EBOOTs\<name>\` with `patches.txt`, the list of its patches. The name is
   under the button: the pencil changes it, the folder opens your builds. Without a name of yours it is `EBOOT_patched`,
   `EBOOT_patched2` and so on. **Log** shows what the program is doing; **Update** (top) looks for new patches.
6. The program changes the game folder **on your computer**. Copy it (EBOOT.BIN, PARAM.SFO, mods) to the console.

## 6. The mods folder

With the *Mods folder* patch, a file in `USRDIR/mods/<path of the game file>` replaces the game's file. Spell the path
as the game's archives do. Keep the `.obb`, `.zip` and `.idx` files.

## 7. If something goes wrong

Put your original `EBOOT.BIN` back and empty `USRDIR/mods`. Then turn patches on a few at a time to find the one.
Report it in the repository's issues with the `patches.txt` of the build.
