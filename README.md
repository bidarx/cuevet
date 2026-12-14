<p align="center">
  <img src="assets/logo.svg" alt="cuevet logo" width="96" height="96">
</p>

# cuevet

> Zero-dependency `.srt`/`.vtt` subtitle linter, encoding-aware batch converter (UTF-8 & Turkish `cp1254`), FPS shifter, overlap fixer, previewer, and optional dark-mode GUI.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: None](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)

<p align="center">
  <img src="assets/demo.gif" alt="cuevet terminal demo" width="760">
</p>

**Interactive Browser Demo & Product Site:** https://bidarx.github.io/cuevet/

## Features

- **Automatic Encoding Detection**: Safely reads `UTF-8`, `UTF-8 BOM`, `UTF-16`, `Windows-1254` (Turkish `ğ, ş, ı, İ, ö, ü, ç`), and `Latin-1`, exporting clean UTF-8.
- **Non-Destructive Exports**: Never overwrites original subtitle files unless `--in-place` is explicitly passed.
- **Quality Linter (`cuevet lint`)**: `SUB001`–`SUB006` (duration, overlaps, CPS, line length, line count, empty cues).
- **Batch Processing (`cuevet batch`)**: Convert & repair an entire folder into a new output directory.
- **Terminal Preview (`cuevet preview`)** & **Optional Dark-Mode GUI (`cuevet --gui`)**.

## Quick Start

```bash
pip install .
cuevet lint episode01.srt
cuevet preview episode01.srt --limit 15
cuevet fix episode01.srt -o episode01_fixed.vtt --shift-ms 250 --fix-overlaps
cuevet batch ./subs_in --out-dir ./subs_out --to vtt --fix-overlaps
cuevet --gui
```

## Known Limitations
- Complex ASS/SSA styling tags and positioning overrides are out of scope (focused on clean `.srt` and `.vtt` workflows).

## License

MIT License — see [LICENSE](LICENSE).
