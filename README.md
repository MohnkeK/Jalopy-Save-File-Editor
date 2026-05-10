# Jalopy Save Editor

A GUI save file editor for the game [Jalopy](https://store.steampowered.com/app/349050/Jalopy/) by Minskworks. Edit car parts, conditions, money, dirt, and more without touching a hex editor.

![Python](https://img.shields.io/badge/Python-3.8+-blue) ![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey) ![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- Load and save `.sfminsk` save files directly
- Named dropdowns for all car parts (Engine, Fuel Tank, Carburettor, Air Filter, Ignition Coil, Water Tank, Battery, Tyres)
- Condition fields capped to the correct max for each installed part
- Car Overview dashboard showing effective top speed, part health bars, fuel stats, and journey stats
- One-click buttons: Max Conditions, Clean Car, Max Money, Best Parts
- Automatic `.bak` backup before every save
- No external dependencies — uses Python's built-in `tkinter`

## Requirements

- Python 3.8 or newer
- No pip installs needed

## Usage

```bash
python jalopy_gui.py
```

Then click **OPEN** and navigate to your save file, usually located at:

```
C:\Users\<YourName>\AppData\LocalLow\MinskWorks\Jalopy\Saves\Save.sfminsk
```

## Notes

- Always keep a backup of your save before editing. The tool creates one automatically as `Save.sfminsk.bak` on first save.
- Part IDs and variant mappings were reverse-engineered from the game's binary save format and verified in-game. Some edge cases may still exist.
- The save format is a .NET `BinaryFormatter` (NRBF) binary stream. This tool parses it directly without requiring any .NET runtime.

## License

MIT License

Copyright (c) 2026 [Frownz](https://github.com/Frownz)

This project was developed with the assistance of [Claude](https://claude.ai) (Anthropic). The code was written collaboratively — all final decisions, testing, and verification were done by the author.

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
