<p align="center">
  <img src="assets/logo.svg" alt="cuevet logo" width="96" height="96">
</p>

# cuevet

> Zero-dependency `.srt`/`.vtt` subtitle linter, encoding-aware batch converter with universal Unicode and UTF-8 support, FPS shifter, overlap fixer, previewer, and optional dark-mode GUI.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: None](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)

<p align="center">
  <img src="assets/demo.gif" alt="cuevet terminal demo" width="760">
</p>

**Interactive Browser Demo & Product Site:** https://bidarx.github.io/cuevet/

## Features

- **Universal Unicode and UTF-8 Support**: Automatically detects `UTF-8`, `UTF-8 BOM`, `UTF-16`, and common legacy single-byte encodings (`cp1254`, `cp1252`, `latin-1`), exporting clean, normalized UTF-8 across international languages and scripts.
- **Non-Destructive Exports**: Never overwrites original subtitle files unless `--in-place` is explicitly passed.
- **Quality Linter (`cuevet lint`)**: `SUB001`–`SUB006` (duration, overlaps, reading speed CPS, line length, line count, empty cues).
- **Batch Processing (`cuevet batch`)**: Convert and repair an entire folder into a separate output directory.
- **Terminal Preview (`cuevet preview`)** and **Optional Dark-Mode GUI (`cuevet --gui`)**.

## Quick Start

```bash
pip install .
cuevet lint episode01.srt
cuevet preview episode01.srt --limit 15
cuevet fix episode01.srt -o episode01_fixed.vtt --shift-ms 250 --fix-overlaps
cuevet batch ./subs_in --out-dir ./subs_out --to vtt --fix-overlaps
cuevet fix styled.srt -o plain.srt --strip-html
cuevet --gui
```

`--strip-html` is available on `fix` and `batch`. It removes inline `<i>`, `<b>`, and `<font>` formatting tags while preserving dialogue, Unicode text, and cue timing. Omit it to keep existing formatting.

## Verify repaired subtitles before delivery

Export to a separate file first. Check the first and last cues against the source video and sample dialogue around scene cuts. A constant timing offset differs from progressive drift caused by a frame-rate mismatch; verify synchronization across the full runtime before applying a batch correction.

## Known Limitations
- Complex ASS/SSA styling tags and positioning overrides are out of scope (focused on clean `.srt` and `.vtt` workflows).

## License

MIT License — see [LICENSE](LICENSE).
