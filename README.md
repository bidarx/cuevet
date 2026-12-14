# cuevet

> Zero-dependency subtitle (`.srt` / `.vtt`) linter, FPS timecode shifter, overlap fixer, and converter CLI.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: None](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)

**cuevet** is a fast, local-first command-line tool for video editors, captioners, and creators who need to validate, repair, shift, or convert `.srt` and `.vtt` subtitle tracks without opening heavy GUI editors.

## Features

- **Subtitle Quality Linter (`cuevet lint`)**: Checks non-positive durations (`SUB001`), overlapping cues (`SUB002`), reading speed in characters per second (`SUB003`), line length limits (`SUB004`), max line counts (`SUB005`), and empty cues (`SUB006`).
- **One-Pass Repair & Conversion (`cuevet fix`)**:
  - Shift timecodes forward or backward (`--shift-ms`)
  - Scale timecodes for framerate conversions (`--from-fps 23.976 --to-fps 25.0`)
  - Trim overlapping cue end times cleanly (`--fix-overlaps --min-gap-ms 40`)
  - Convert `.srt` ↔ `.vtt` automatically from output extension or `--to`
- **Track Statistics (`cuevet stats`)**: Reports cue count, word count, end timecode, average/max CPS, and max line length (`text` or `json`).

## Installation

```bash
pip install .
```

Or run directly:

```bash
PYTHONPATH=src python -m cuevet --help
```

## Usage Examples

### Lint subtitles against Netflix/YouTube readability standards
```bash
cuevet lint episode01.srt --max-cps 20 --max-cpl 42 --max-lines 2
```

### Repair overlaps, shift +250ms, and convert `.srt` to `.vtt`
```bash
cuevet fix episode01.srt -o episode01.vtt --shift-ms 250 --fix-overlaps
```

### Resync 23.976 fps subtitles to 25 fps
```bash
cuevet fix trailer.srt -o trailer_pal.srt --from-fps 23.976 --to-fps 25.0
```

### Inspect readability stats
```bash
cuevet stats episode01.vtt
```

## Development & Testing

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](LICENSE).
