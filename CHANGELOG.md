# Changelog

## [0.2.1] - 2026-12-16
### Fixed
- Added strict validation for paired positive --from-fps / --to-fps and non-negative --min-gap-ms.
- Fixed crash on truncated/odd-byte UTF-16 BOM subtitle files.
- Fixed SUB006 empty-cue detection when lines contain empty HTML tags (e.g. <i></i>).
- Configured uff, mypy --strict, and optional [dev] dependencies (zero runtime dependencies preserved).

## [0.2.0] - 2026-12-14
### Added
- Universal Unicode and UTF-8 support with automatic encoding detection (`utf-8-sig`, `utf-8`, `utf-16`, `cp1254`, `cp1252`, `latin-1`) and normalized UTF-8 export.
- `cuevet batch` command for batch folder conversion and overlap repair into a separate output directory.
- `cuevet preview` command showing timestamps, CPS, and cue text.
- Non-destructive export protection (refuses to overwrite input files unless `--in-place` is explicitly set).
- Optional lightweight dark-mode Tkinter GUI (`cuevet --gui`).
- Project logo (`assets/logo.svg`), real terminal demo GIF, GitHub Pages interactive demo, and package-build CI validation.

## [0.1.0] - 2026-12-14
### Added
- Initial release: `.srt`/`.vtt` parsing, linting (`SUB001`–`SUB006`), shifting, FPS scaling, overlap repair, conversion, and stats.
