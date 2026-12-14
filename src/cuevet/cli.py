"""Command-line interface for cuevet."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from cuevet import __version__
from cuevet.subtitles import format_ms, lint_cues, load_subtitles, render_srt, render_vtt, transform_cues


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cuevet",
        description="Zero-dependency .srt/.vtt subtitle linter, FPS timecode shifter, overlap fixer, and converter.",
    )
    parser.add_argument("--version", action="version", version=f"cuevet {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # lint
    p_lint = sub.add_parser("lint", help="Lint an .srt or .vtt subtitle file.")
    p_lint.add_argument("file", help="Path to subtitle file.")
    p_lint.add_argument("--max-cps", type=float, default=20.0, help="Max characters per second (default: 20).")
    p_lint.add_argument("--max-cpl", type=int, default=42, help="Max characters per line (default: 42).")
    p_lint.add_argument("--max-lines", type=int, default=2, help="Max lines per cue (default: 2).")
    p_lint.add_argument("--format", choices=("text", "json"), default="text")

    # fix / convert
    p_fix = sub.add_parser("fix", help="Shift, FPS-scale, repair overlaps, and/or convert .srt <-> .vtt.")
    p_fix.add_argument("file", help="Input .srt or .vtt file.")
    p_fix.add_argument("-o", "--output", required=True, help="Output file path.")
    p_fix.add_argument("--shift-ms", type=int, default=0, help="Shift all cues by N milliseconds (can be negative).")
    p_fix.add_argument("--from-fps", type=float, default=None, help="Original video framerate (e.g. 23.976).")
    p_fix.add_argument("--to-fps", type=float, default=None, help="Target video framerate (e.g. 25.0).")
    p_fix.add_argument("--fix-overlaps", action="store_true", help="Trim overlapping cue end times cleanly.")
    p_fix.add_argument("--min-gap-ms", type=int, default=40, help="Minimum gap between cues when fixing overlaps.")
    p_fix.add_argument("--to", choices=("srt", "vtt"), default=None, help="Force output format (default: infer from extension).")

    # stats
    p_stats = sub.add_parser("stats", help="Show timing and readability statistics for a subtitle file.")
    p_stats.add_argument("file", help="Path to subtitle file.")
    p_stats.add_argument("--format", choices=("text", "json"), default="text")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cues = load_subtitles(args.file)
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.command == "lint":
        issues = lint_cues(cues, max_cps=args.max_cps, max_cpl=args.max_cpl, max_lines=args.max_lines)
        if args.format == "json":
            print(json.dumps({"cues": len(cues), "issues": [i.to_dict() for i in issues]}, indent=2))
        else:
            if not issues:
                print(f"PASS: {len(cues)} cue(s) checked, 0 issues found.")
            else:
                for i in issues:
                    print(f"{i.severity.upper():<7} {i.rule_id} cue #{i.cue_index} — {i.message}")
                errors = sum(1 for i in issues if i.severity == "error")
                warns = sum(1 for i in issues if i.severity == "warning")
                print(f"\nSummary: {len(cues)} cue(s), {errors} error(s), {warns} warning(s)")
        return 1 if any(i.severity == "error" for i in issues) else 0

    if args.command == "fix":
        transformed = transform_cues(
            cues,
            shift_ms=args.shift_ms,
            from_fps=args.from_fps,
            to_fps=args.to_fps,
            fix_overlaps=args.fix_overlaps,
            min_gap_ms=args.min_gap_ms,
        )
        out_path = Path(args.output)
        fmt = args.to or ("vtt" if out_path.suffix.lower() == ".vtt" else "srt")
        rendered = render_vtt(transformed) if fmt == "vtt" else render_srt(transformed)
        out_path.write_text(rendered, encoding="utf-8")
        print(f"Wrote {len(transformed)} cue(s) to {out_path} ({fmt.upper()})")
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
            print(f"  Cues:           {data['cues']}")
            print(f"  Words:          {data['words']}")
            print(f"  End Timecode:   {data['duration']}")
            print(f"  Avg / Max CPS:  {data['avg_cps']} / {data['max_cps']}")
            print(f"  Max Line Chars: {data['max_line_chars']}")
        return 0

    return 2
