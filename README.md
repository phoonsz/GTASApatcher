# SA_Patcher — San Andreas PS3 EBOOT patcher

**English** · [Português](README.pt-BR.md)

A fan project that brings the PS2 look and missing features back to GTA San Andreas on PS3 (BLUS31584). You pick
patches; the program applies them to **your own** copy of the game's executable and writes a new one.

- Simple view: what each patch fixes or adds, and what it can make worse (in red).
- Detailed view: the addresses it changes, what its scripts do, links to the code and how you can help.
- English and Portuguese.

## What is in this repository

| Folder | What |
|---|---|
| `app/` | the program (Python, tkinter) |
| [`patches/`](patches/README.md) | the patches the program downloads, with a list of them |
| `tools/` | `build_exe.py` builds `SA_Patcher.exe` (the ready one is on the [Releases](https://github.com/phoonsz/GTASApatcher/releases) page), `check_repo.py`, `prepare.py` (how the patch files are made) |
| `docs/` | the tutorial, and [what is tested and what is not](docs/TESTED.md), with the known problems |
| `docs/ADDRESSES.md`, `docs/research/` | PS3 and PS2 addresses, function names and research notes, free to use in decompilation projects |
| `AGENTS.md` | handover for agents and contributors: rules, how a build works, status |

## What is **not** here, on purpose

No game executable, no game files, no artwork from the game, no signing tool and no keys. You provide your own; see the
[tutorial](docs/TUTORIAL.md). The developer does not supply them, does not say where to get them and takes no
responsibility for their use.

## Run

```
python -m pip install pillow
python app/app.pyw
```

Pillow is only needed for the header picture and the icon. See [CONTRIBUTING](CONTRIBUTING.md) to help.

Not affiliated with or endorsed by Rockstar Games, Take-Two Interactive or Sony. "Grand Theft Auto" and "PlayStation"
are trademarks of their owners. Use at your own risk; keep a backup of your original files.
