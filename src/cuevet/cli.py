"""Command-line interface for cuevet."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from cuevet import __version__
from cuevet.subtitles import (
    format_ms,
    format_preview,
    lint_cues,
    load_subtitles_with_encoding,
    render_srt,
    render_vtt,
    transform_cues,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cuevet",
        description="Zero-dependency .srt/.vtt subtitle linter, encoding-aware batch converter, shifter, and overlap fixer.",
    )
    parser.add_argument("--version", action="version", version=f"cuevet {__version__}")
    parser.add_argument("--gui", action="store_true", help="Launch lightweight dark-mode Tkinter GUI.")
    sub = parser.add_subparsers(dest="command")

    p_lint = sub.add_parser("lint", help="Lint an .srt or .vtt subtitle file.")
    p_lint.add_argument("file", help="Path to subtitle file.")
    p_lint.add_argument("--max-cps", type=float, default=20.0, help="Max characters per second (default: 20).")
    p_lint.add_argument("--max-cpl", type=int, default=42, help="Max characters per line (default: 42).")
    p_lint.add_argument("--max-lines", type=int, default=2, help="Max lines per cue (default: 2).")
    p_lint.add_argument("--format", choices=("text", "json"), default="text")

    p_fix = sub.add_parser("fix", help="Shift, FPS-scale, repair overlaps, and/or convert .srt <-> .vtt (preserves original).")
    p_fix.add_argument("file", help="Input .srt or .vtt file.")
    p_fix.add_argument("-o", "--output", required=True, help="Output file path (must differ from input unless --in-place).")
    p_fix.add_argument("--in-place", action="store_true", help="Allow overwriting the input file.")
    p_fix.add_argument("--shift-ms", type=int, default=0, help="Shift all cues by N milliseconds.")
    p_fix.add_argument("--from-fps", type=float, default=None, help="Original framerate (e.g. 23.976).")
    p_fix.add_argument("--to-fps", type=float, default=None, help="Target framerate (e.g. 25.0).")
    p_fix.add_argument("--fix-overlaps", action="store_true", help="Trim overlapping cue end times cleanly.")
    p_fix.add_argument("--min-gap-ms", type=int, default=40, help="Minimum gap between cues when fixing overlaps.")
    p_fix.add_argument("--to", choices=("srt", "vtt"), default=None, help="Force output format.")
    p_fix.add_argument("--strip-html", action="store_true", help="Remove inline i, b, and font formatting tags during export.")

    p_batch = sub.add_parser("batch", help="Batch convert/repair all .srt/.vtt files in a folder into a new output directory.")
    p_batch.add_argument("input_dir", help="Input directory containing subtitle files.")
    p_batch.add_argument("--out-dir", required=True, help="Output directory (originals remain untouched).")
    p_batch.add_argument("--to", choices=("srt", "vtt"), required=True, help="Target format.")
    p_batch.add_argument("--shift-ms", type=int, default=0)
    p_batch.add_argument("--fix-overlaps", action="store_true")
    p_batch.add_argument("--strip-html", action="store_true", help="Remove inline i, b, and font formatting tags during export.")

    p_prev = sub.add_parser("preview", help="Preview parsed cues with timestamps and CPS.")
    p_prev.add_argument("file", help="Path to subtitle file.")
    p_prev.add_argument("--limit", type=int, default=12, help="Maximum cues to display (default: 12).")

    p_stats = sub.add_parser("stats", help="Show timing, encoding, and readability statistics.")
    p_stats.add_argument("file", help="Path to subtitle file.")
    p_stats.add_argument("--format", choices=("text", "json"), default="text")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from cuevet.gui import launch_gui

        return launch_gui()

    if not args.command:
        parser.print_help()
        return 2

    if args.command == "batch":
        in_dir = Path(args.input_dir).resolve()
        out_dir = Path(args.out_dir).resolve()
        if not in_dir.is_dir():
            print(f"Error: Input directory not found: {in_dir}", file=sys.stderr)
            return 2
        if in_dir == out_dir:
            print("Error: --out-dir must differ from input_dir to preserve original files.", file=sys.stderr)
            return 2
        out_dir.mkdir(parents=True, exist_ok=True)
        files = [p for p in sorted(in_dir.iterdir()) if p.is_file() and p.suffix.lower() in (".srt", ".vtt")]
        if not files:
            print("No .srt or .vtt files found in input directory.", file=sys.stderr)
            return 2
        for src in files:
            cues, _ = load_subtitles_with_encoding(src)
            updated = transform_cues(
                cues, shift_ms=args.shift_ms, fix_overlaps=args.fix_overlaps, strip_html=args.strip_html
            )
            rendered = render_vtt(updated) if args.to == "vtt" else render_srt(updated)
            dest = out_dir / f"{src.stem}.{args.to}"
            dest.write_text(rendered, encoding="utf-8")
        print(f"Batch exported {len(files)} file(s) to {out_dir} (UTF-8 {args.to.upper()})")
        return 0

    try:
        cues, encoding = load_subtitles_with_encoding(args.file)
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.command == "lint":
        issues = lint_cues(cues, max_cps=args.max_cps, max_cpl=args.max_cpl, max_lines=args.max_lines)
        if args.format == "json":
            print(json.dumps({"cues": len(cues), "encoding": encoding, "issues": [i.to_dict() for i in issues]}, indent=2))
        else:
            if not issues:
                print(f"PASS: {len(cues)} cue(s) checked (encoding: {encoding}), 0 issues found.")
            else:
                for i in issues:
                    print(f"{i.severity.upper():<7} {i.rule_id} cue #{i.cue_index} — {i.message}")
                errors = sum(1 for i in issues if i.severity == "error")
                warns = sum(1 for i in issues if i.severity == "warning")
                print(f"\nSummary: {len(cues)} cue(s), {errors} error(s), {warns} warning(s), encoding={encoding}")
        return 1 if any(i.severity == "error" for i in issues) else 0

    if args.command == "fix":
        in_path = Path(args.file).resolve()
        out_path = Path(args.output).resolve()
        if in_path == out_path and not args.in_place:
            print("Error: Output path matches input file. Use a different -o path or pass --in-place.", file=sys.stderr)
            return 2
        try:
            transformed = transform_cues(
                cues,
                shift_ms=args.shift_ms,
                from_fps=args.from_fps,
                to_fps=args.to_fps,
                fix_overlaps=args.fix_overlaps,
                min_gap_ms=args.min_gap_ms,
                strip_html=args.strip_html,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        fmt = args.to or ("vtt" if out_path.suffix.lower() == ".vtt" else "srt")
        rendered = render_vtt(transformed) if fmt == "vtt" else render_srt(transformed)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote {len(transformed)} cue(s) to {out_path} (UTF-8 {fmt.upper()})")
        return 0

    if args.command == "preview":
        print(f"cuevet preview ({len(cues)} cue(s), encoding={encoding}):")
        print(format_preview(cues, limit=args.limit))
        return 0

    if args.command == "stats":
        valid_cps = [c.cps for c in cues if c.duration_ms > 0]
        avg_cps = round(sum(valid_cps) / len(valid_cps), 2) if valid_cps else 0.0
        max_cps = round(max(valid_cps), 2) if valid_cps else 0.0
        max_cpl = max((len(ln) for c in cues for ln in c.plain_text.splitlines()), default=0)
        words = sum(len(c.plain_text.split()) for c in cues)
        total_span = cues[-1].end_ms if cues else 0

        data = {
            "cues": len(cues),
            "encoding": encoding,
            "words": words,
            "duration": format_ms(total_span, sep="."),
            "avg_cps": avg_cps,
            "max_cps": max_cps,
            "max_line_chars": max_cpl,
        }
        if args.format == "json":
            print(json.dumps(data, indent=2))
        else:
            print(f"cuevet v{__version__} — {args.file}")
            print(f"  Encoding:       {data['encoding']}")
            print(f"  Cues:           {data['cues']}")
            print(f"  Words:          {data['words']}")
            print(f"  End Timecode:   {data['duration']}")
            print(f"  Avg / Max CPS:  {data['avg_cps']} / {data['max_cps']}")
            print(f"  Max Line Chars: {data['max_line_chars']}")
        return 0

    return 2
