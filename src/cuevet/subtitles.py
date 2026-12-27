"""Core .srt and .vtt subtitle parsing, linting, shifting, overlap repair, and serialization."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

TIMECODE_LINE_RE = re.compile(
    r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})"
)
HTML_TAG_RE = re.compile(r"<[^>]+>")
# Match only the supported formatting tags, including quoted font attributes.
EXPORT_TAG_RE = re.compile(
    r"""</?(?:i|b|font)(?=[\s>])(?:[^<>"']|"[^"]*"|'[^']*')*>""",
    re.IGNORECASE,
)


@dataclass
class Cue:
    index: int
    start_ms: int
    end_ms: int
    lines: list[str]

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms

    @property
    def plain_text(self) -> str:
        return "\n".join(HTML_TAG_RE.sub("", line).strip() for line in self.lines)

    @property
    def char_count(self) -> int:
        return len(self.plain_text.replace("\n", ""))

    @property
    def cps(self) -> float:
        if self.duration_ms <= 0:
            return float("inf")
        return self.char_count / (self.duration_ms / 1000.0)


@dataclass(frozen=True)
class SubtitleIssue:
    rule_id: str
    severity: str
    cue_index: int
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _to_ms(hours: str | None, minutes: str, seconds: str, millis: str) -> int:
    h = int(hours) if hours is not None else 0
    return ((h * 3600) + (int(minutes) * 60) + int(seconds)) * 1000 + int(millis)


def format_ms(ms: int, *, sep: str = ",") -> str:
    ms = max(0, int(round(ms)))
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{millis:03d}"


def parse_subtitles(text: str) -> list[Cue]:
    """Parse SRT or WebVTT text into a list of Cue objects."""
    cleaned = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", cleaned.strip())
    cues: list[Cue] = []
    auto_idx = 0

    for block in blocks:
        raw_lines = [ln for ln in block.split("\n")]
        if not raw_lines:
            continue
        first = raw_lines[0].strip()
        if first.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue

        tc_line_idx = None
        match = None
        for i, ln in enumerate(raw_lines):
            m = TIMECODE_LINE_RE.match(ln.strip())
            if m:
                tc_line_idx = i
                match = m
                break

        if match is None or tc_line_idx is None:
            continue

        auto_idx += 1
        cue_num = auto_idx
        if tc_line_idx > 0 and raw_lines[tc_line_idx - 1].strip().isdigit():
            cue_num = int(raw_lines[tc_line_idx - 1].strip())

        start_ms = _to_ms(match.group(1), match.group(2), match.group(3), match.group(4))
        end_ms = _to_ms(match.group(5), match.group(6), match.group(7), match.group(8))
        text_lines = raw_lines[tc_line_idx + 1 :]
        cues.append(Cue(index=cue_num, start_ms=start_ms, end_ms=end_ms, lines=text_lines))

    return cues


def detect_and_decode(raw: bytes) -> tuple[str, str]:
    """Decode subtitle bytes with automatic encoding detection (UTF-8, UTF-16, and legacy codepages)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            return raw.decode("utf-8-sig"), "utf-8-sig"
        except UnicodeDecodeError:
            pass
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            pass
    for enc in ("utf-8", "cp1254", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def load_subtitles_with_encoding(path: str | Path) -> tuple[list[Cue], str]:
    """Load subtitles and return (cues, detected_encoding)."""
    raw = Path(path).read_bytes()
    text, encoding = detect_and_decode(raw)
    return parse_subtitles(text), encoding


def load_subtitles(path: str | Path) -> list[Cue]:
    cues, _ = load_subtitles_with_encoding(path)
    return cues


def format_preview(cues: list[Cue], limit: int = 12) -> str:
    """Format a compact terminal preview of cues with timecodes and reading speed."""
    lines: list[str] = []
    for cue in cues[:limit]:
        tc = f"{format_ms(cue.start_ms, sep='.')} --> {format_ms(cue.end_ms, sep='.')}"
        cps_str = f"{cue.cps:.1f} CPS" if cue.duration_ms > 0 else "INVALID"
        snippet = cue.plain_text.replace("\n", " / ")
        lines.append(f"#{cue.index:<4} [{tc}] ({cps_str:>9})  {snippet}")
    if len(cues) > limit:
        lines.append(f"... ({len(cues) - limit} more cue(s))")
    return "\n".join(lines)


def lint_cues(
    cues: list[Cue],
    *,
    max_cps: float = 20.0,
    max_cpl: int = 42,
    max_lines: int = 2,
) -> list[SubtitleIssue]:
    """Lint parsed cues against broadcast/YouTube readability and timing rules."""
    issues: list[SubtitleIssue] = []
    prev_end: int | None = None

    for cue in cues:
        if cue.duration_ms <= 0:
            issues.append(
                SubtitleIssue(
                    "SUB001",
                    "error",
                    cue.index,
                    f"Non-positive duration ({cue.start_ms}ms -> {cue.end_ms}ms).",
                )
            )
        if prev_end is not None and cue.start_ms < prev_end:
            overlap = prev_end - cue.start_ms
            issues.append(
                SubtitleIssue(
                    "SUB002",
                    "error",
                    cue.index,
                    f"Overlaps previous cue by {overlap}ms.",
                )
            )

        non_empty = [
            cleaned
            for ln in cue.lines
            if (cleaned := HTML_TAG_RE.sub("", ln).strip())
        ]
        if not non_empty:
            issues.append(SubtitleIssue("SUB006", "warning", cue.index, "Cue text is empty."))
        else:
            if len(non_empty) > max_lines:
                issues.append(
                    SubtitleIssue(
                        "SUB005",
                        "warning",
                        cue.index,
                        f"Cue has {len(non_empty)} lines (limit: {max_lines}).",
                    )
                )
            for ln in non_empty:
                if len(ln) > max_cpl:
                    issues.append(
                        SubtitleIssue(
                            "SUB004",
                            "warning",
                            cue.index,
                            f"Line length {len(ln)} exceeds {max_cpl} characters.",
                        )
                    )
            if cue.duration_ms > 0 and cue.cps > max_cps:
                issues.append(
                    SubtitleIssue(
                        "SUB003",
                        "warning",
                        cue.index,
                        f"Reading speed {cue.cps:.1f} CPS exceeds {max_cps:.1f} CPS.",
                    )
                )

        prev_end = cue.end_ms

    return issues


def transform_cues(
    cues: list[Cue],
    *,
    shift_ms: int = 0,
    from_fps: float | None = None,
    to_fps: float | None = None,
    fix_overlaps: bool = False,
    min_gap_ms: int = 40,
    strip_html: bool = False,
) -> list[Cue]:
    """Return new cues with timing repairs and optional formatting-tag removal."""
    if (from_fps is None) != (to_fps is None):
        raise ValueError("Both --from-fps and --to-fps must be provided together.")
    if from_fps is not None and to_fps is not None:
        if from_fps <= 0 or to_fps <= 0:
            raise ValueError("Frame rates (--from-fps and --to-fps) must be positive numbers.")
        scale = from_fps / to_fps
    else:
        scale = 1.0
    if min_gap_ms < 0:
        raise ValueError("min_gap_ms must be >= 0.")
    updated: list[Cue] = []

    for idx, cue in enumerate(cues, start=1):
        start = max(0, int(round(cue.start_ms * scale)) + shift_ms)
        end = max(start + 1, int(round(cue.end_ms * scale)) + shift_ms)
        lines = list(cue.lines)
        if strip_html:
            # Formatting-only lines must not introduce an empty cue separator.
            lines = [
                cleaned
                for line in lines
                if (cleaned := EXPORT_TAG_RE.sub("", line)).strip() or cleaned == line
            ]
        updated.append(Cue(index=idx, start_ms=start, end_ms=end, lines=lines))

    if fix_overlaps and len(updated) > 1:
        for i in range(len(updated) - 1):
            cur = updated[i]
            nxt = updated[i + 1]
            if cur.end_ms > nxt.start_ms - min_gap_ms:
                cur.end_ms = max(cur.start_ms + 1, nxt.start_ms - min_gap_ms)

    return updated


def render_srt(cues: list[Cue]) -> str:
    blocks: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        tc = f"{format_ms(cue.start_ms, sep=',')} --> {format_ms(cue.end_ms, sep=',')}"
        body = "\n".join(cue.lines)
        blocks.append(f"{idx}\n{tc}\n{body}")
    return "\n\n".join(blocks) + ("\n" if blocks else "")


def render_vtt(cues: list[Cue]) -> str:
    blocks: list[str] = ["WEBVTT"]
    for cue in cues:
        tc = f"{format_ms(cue.start_ms, sep='.')} --> {format_ms(cue.end_ms, sep='.')}"
        body = "\n".join(cue.lines)
        blocks.append(f"{tc}\n{body}")
    return "\n\n".join(blocks) + "\n"
