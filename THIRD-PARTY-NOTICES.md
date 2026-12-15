# Third-party software inside SA_Patcher.exe

The release `SA_Patcher.exe` is built with `tools/build_exe.py` and packs these, each under its own licence:

| Software | Licence |
|---|---|
| Python 3 and its standard library | [PSF License](https://docs.python.org/3/license.html) |
| Tcl/Tk | [Tcl/Tk licence](https://www.tcl-lang.org/software/tcltk/license.html) |
| Pillow | [MIT-CMU](https://github.com/python-pillow/Pillow/blob/main/LICENSE) (with the image libraries it bundles) |
| OpenSSL | [Apache 2.0](https://www.openssl.org/source/license.html) |
| zlib, libffi, bzip2, liblzma, zstd, expat, libmpdec | their permissive licences, as listed in the Python licence page |
| Microsoft Visual C++ runtime | Microsoft redistributable terms |
| PyInstaller bootloader | [GPL with the bootloader exception](https://pyinstaller.org/en/stable/license.html) |

**Not** included: `scetool` or any other signing tool, keys, `gtatool`, game files.
