"""Unit and CLI tests for cuevet."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from cuevet.cli import main
from cuevet.subtitles import lint_cues, parse_subtitles, render_srt, render_vtt, transform_cues


class TestCueVet(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_parse_srt_and_vtt(self) -> None:
        srt = (
            "1\n00:00:01,000 --> 00:00:03,000\nHello world!\n\n"
            "2\n00:00:03,500 --> 00:00:05,500\nSecond line.\n"
        )
        cues = parse_subtitles(srt)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].start_ms, 1000)
        self.assertEqual(cues[1].end_ms, 5500)

        vtt = render_vtt(cues)
        self.assertTrue(vtt.startswith("WEBVTT"))
        reparsed = parse_subtitles(vtt)
        self.assertEqual(len(reparsed), 2)
        self.assertEqual(reparsed[0].plain_text, "Hello world!")

    def test_lint_rules_detect_all_issues(self) -> None:
        bad_srt = (
            "1\n00:00:01,000 --> 00:00:04,000\n"
            "This single subtitle line is deliberately much longer than forty two characters.\n"
            "Line two\nLine three\n\n"
            "2\n00:00:03,000 --> 00:00:03,100\nWay too fast reading speed right here!\n\n"
            "3\n00:00:05,000 --> 00:00:05,000\n\n"
        )
        cues = parse_subtitles(bad_srt)
        issues = lint_cues(cues, max_cps=20.0, max_cpl=42, max_lines=2)
        rules = {i.rule_id for i in issues}
        self.assertTrue({"SUB001", "SUB002", "SUB003", "SUB004", "SUB005", "SUB006"}.issubset(rules))

    def test_shift_fps_scale_and_fix_overlaps(self) -> None:
        srt = (
            "1\n00:00:01,000 --> 00:00:04,000\nFirst\n\n"
            "2\n00:00:03,000 --> 00:00:05,000\nSecond\n"
        )
        cues = parse_subtitles(srt)
        fixed = transform_cues(cues, shift_ms=500, fix_overlaps=True, min_gap_ms=50)
        self.assertEqual(fixed[0].start_ms, 1500)
        self.assertEqual(fixed[1].start_ms, 3500)
        self.assertEqual(fixed[0].end_ms, 3450)
        self.assertEqual(lint_cues(fixed), [])

        scaled = transform_cues(cues, from_fps=24.0, to_fps=48.0)
        self.assertEqual(scaled[0].start_ms, 500)
        self.assertIn("00:00:00,500", render_srt(scaled))

    def test_cli_lint_fix_and_stats(self) -> None:
        src = self.root / "in.srt"
        out = self.root / "out.vtt"
        src.write_text(
            "1\n00:00:01,000 --> 00:00:03,000\nHello video editors!\n\n"
            "2\n00:00:02,500 --> 00:00:04,500\nOverlapping cue.\n",
            encoding="utf-8",
        )
        with redirect_stdout(io.StringIO()):
            code_lint = main(["lint", str(src)])
        self.assertEqual(code_lint, 1)

        with redirect_stdout(io.StringIO()):
            code_fix = main(["fix", str(src), "-o", str(out), "--fix-overlaps"])
        self.assertEqual(code_fix, 0)
        self.assertTrue(out.read_text(encoding="utf-8").startswith("WEBVTT"))

        buf = io.StringIO()
        with redirect_stdout(buf):
            code_stats = main(["stats", str(out), "--format", "json"])
        self.assertEqual(code_stats, 0)
        self.assertEqual(json.loads(buf.getvalue())["cues"], 2)


if __name__ == "__main__":
    unittest.main()
