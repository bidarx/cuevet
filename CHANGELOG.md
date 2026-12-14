# Changelog

## [0.2.0] - 2026-12-14
### Added
- Automatic encoding detection (`utf-8-sig`, `utf-8`, `utf-16`, `cp1254` Turkish, `cp1252`, `latin-1`) with normalized UTF-8 export.
- `cuevet batch` command for batch folder conversion and overlap repair into a separate output directory.
- `cuevet preview` command showing timestamps, CPS, and cue text.
- Non-destructive export protection (refuses to overwrite input files unless `--in-place` is explicitly set).
- Optional lightweight dark-mode Tkinter GUI (`cuevet --gui`).
- Project logo (`assets/logo.svg`) and package-build CI validation.

## [0.1.0] - 2026-12-14
### Added
- Initial release: `.srt`/`.vtt` parsing, linting (`SUB001`–`SUB006`), shifting, FPS scaling, overlap repair, conversion, and stats.
