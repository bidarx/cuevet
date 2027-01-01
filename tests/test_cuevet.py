"""Unit and CLI tests for cuevet (universal Unicode/UTF-8, legacy encodings, batch, preview, overwrite guard)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from cuevet.cli import main
from cuevet.subtitles import (
    lint_cues,
    load_subtitles_with_encoding,
    parse_subtitles,
    render_srt,
    render_vtt,
    transform_cues,
)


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
        vtt = render_vtt(cues)
        self.assertTrue(vtt.startswith("WEBVTT"))
        self.assertEqual(parse_subtitles(vtt)[0].plain_text, "Hello world!")

    def test_identifier_prefixes_are_not_metadata(self) -> None:
        timing = "00:01.000 --> 00:02.000"
        for identifier in ("NOTEBOOK", "REGION-2", "STYLE42", "WEBVTT-1"):
            with self.subTest(identifier=identifier):
                text = (
                    f"WEBVTT Example\n\nNOTE comment\n{timing}\nIgnore\n\n"
                    f"{identifier}\n{timing}\nKeep\n"
                )
                self.assertEqual([c.plain_text for c in parse_subtitles(text)], ["Keep"])

    def test_unicode_utf8_and_legacy_encoding_detection(self) -> None:
        # Multilingual Unicode sample (accents, diacritics, CJK) for UTF-8 verification
        utf8_sample = "1\n00:00:01,000 --> 00:00:04,000\nCafé résumé naïve — 日本語 & global UTF-8.\n"
        utf8_file = self.root / "unicode_utf8.srt"
        utf8_file.write_text(utf8_sample, encoding="utf-8")

        cues_u, enc_u = load_subtitles_with_encoding(utf8_file)
        self.assertEqual(enc_u, "utf-8")
        self.assertIn("Café", cues_u[0].plain_text)
        self.assertIn("日本語", cues_u[0].plain_text)

        # Legacy single-byte encoding fallback verification (cp1254 bytes decoded cleanly)
        legacy_text = "1\n00:00:01,000 --> 00:00:04,000\nInternational diacritics: \u011f \u015f \u0131 \u0130 \u00f6 \u00fc \u00e7.\n"
        legacy_file = self.root / "legacy_cp1254.srt"
        legacy_file.write_bytes(legacy_text.encode("cp1254"))
        cues_l, enc_l = load_subtitles_with_encoding(legacy_file)
        self.assertEqual(enc_l, "cp1254")
        self.assertIn("\u011f \u015f \u0131", cues_l[0].plain_text)

    def test_lint_rules_and_transform(self) -> None:
        bad_srt = (
            "1\n00:00:01,000 --> 00:00:04,000\n"
            "This single subtitle line is deliberately much longer than forty two characters.\n"
            "Line two\nLine three\n\n"
            "2\n00:00:03,000 --> 00:00:03,100\nWay too fast reading speed right here!\n\n"
            "3\n00:00:05,000 --> 00:00:05,000\n\n"
        )
        cues = parse_subtitles(bad_srt)
        rules = {i.rule_id for i in lint_cues(cues, max_cps=20.0, max_cpl=42, max_lines=2)}
        self.assertTrue({"SUB001", "SUB002", "SUB003", "SUB004", "SUB005", "SUB006"}.issubset(rules))

        fixed = transform_cues(cues[:2], shift_ms=500, fix_overlaps=True, min_gap_ms=50)
        self.assertEqual(fixed[0].end_ms, fixed[1].start_ms - 50)
        self.assertIn("00:00:01,500", render_srt(fixed))

    def test_batch_preview_and_overwrite_protection(self) -> None:
        in_dir = self.root / "in"
        out_dir = self.root / "out"
        in_dir.mkdir()
        src = in_dir / "ep1.srt"
        src.write_text(
            "1\n00:00:01,000 --> 00:00:03,000\nHello global editors!\n\n"
            "2\n00:00:02,500 --> 00:00:04,500\nOverlapping subtitle cue.\n",
            encoding="utf-8",
        )

        # Overwriting input without --in-place must fail
        with redirect_stdout(io.StringIO()):
            code_guard = main(["fix", str(src), "-o", str(src)])
        self.assertEqual(code_guard, 2)

        # Batch conversion preserves original and writes UTF-8 VTT
        with redirect_stdout(io.StringIO()):
            code_batch = main(["batch", str(in_dir), "--out-dir", str(out_dir), "--to", "vtt", "--fix-overlaps"])
        self.assertEqual(code_batch, 0)
        converted = out_dir / "ep1.vtt"
        self.assertTrue(converted.is_file())
        self.assertTrue(converted.read_text(encoding="utf-8").startswith("WEBVTT"))

        buf_prev = io.StringIO()
        with redirect_stdout(buf_prev):
            code_prev = main(["preview", str(converted)])
        self.assertEqual(code_prev, 0)
        self.assertIn("Hello global editors!", buf_prev.getvalue())

        buf_stats = io.StringIO()
        with redirect_stdout(buf_stats):
            code_stats = main(["stats", str(converted), "--format", "json"])
        self.assertEqual(code_stats, 0)
        self.assertEqual(json.loads(buf_stats.getvalue())["encoding"], "utf-8")

    def test_edge_cases_fps_validation_empty_html_tag_and_corrupt_utf16(self) -> None:
        # 1. Cue containing only empty HTML tags must trigger SUB006
        cues = parse_subtitles("1\n00:00:01,000 --> 00:00:03,000\n<i></i>\n")
        self.assertIn("SUB006", {i.rule_id for i in lint_cues(cues)})

        # 2. Mismatched or non-positive FPS values must raise ValueError
        with self.assertRaises(ValueError):
            transform_cues(cues, from_fps=23.976)
        with self.assertRaises(ValueError):
            transform_cues(cues, from_fps=24.0, to_fps=0.0)
        with self.assertRaises(ValueError):
            transform_cues(cues, min_gap_ms=-5)

        # 3. 23.976 -> 25.0 fps scaling precision check (10000ms * 23.976 / 25.0 = 9590ms)
        sample = parse_subtitles("1\n00:00:10,000 --> 00:00:20,000\nSync check\n")
        scaled = transform_cues(sample, from_fps=23.976, to_fps=25.0)
        self.assertEqual(scaled[0].start_ms, 9590)
        self.assertEqual(scaled[0].end_ms, 19181)

        # 4. Truncated odd-byte UTF-16 BOM file must not crash
        odd_utf16 = self.root / "odd_utf16.srt"
        odd_utf16.write_bytes(b"\xff\xfeA")
        cues_odd, _ = load_subtitles_with_encoding(odd_utf16)
        self.assertEqual(cues_odd, [])


if __name__ == "__main__":
    unittest.main()
