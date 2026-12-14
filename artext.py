# -*- coding: utf-8 -*-
"""Arabic text helpers for Kivy (Kivy has no built-in Arabic shaping or RTL)."""
import re
import textwrap

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except Exception:  # library missing: show the raw text instead of crashing
    arabic_reshaper = None
    get_display = None

_ARABIC = re.compile(r"[\u0600-\u06FF]")

# The bundled Tajawal font has no glyphs for isolated presentation forms.
# Isolated forms look exactly like the base letters, so map them back.
_ISOLATED = {
    0xFE80: 0x0621, 0xFE81: 0x0622, 0xFE83: 0x0623, 0xFE85: 0x0624, 0xFE87: 0x0625,
    0xFE89: 0x0626, 0xFE8D: 0x0627, 0xFE8F: 0x0628, 0xFE93: 0x0629, 0xFE95: 0x062A,
    0xFE99: 0x062B, 0xFE9D: 0x062C, 0xFEA1: 0x062D, 0xFEA5: 0x062E, 0xFEA9: 0x062F,
    0xFEAB: 0x0630, 0xFEAD: 0x0631, 0xFEAF: 0x0632, 0xFEB1: 0x0633, 0xFEB5: 0x0634,
    0xFEB9: 0x0635, 0xFEBD: 0x0636, 0xFEC1: 0x0637, 0xFEC5: 0x0638, 0xFEC9: 0x0639,
    0xFECD: 0x063A, 0xFED1: 0x0641, 0xFED5: 0x0642, 0xFED9: 0x0643, 0xFEDD: 0x0644,
    0xFEE1: 0x0645, 0xFEE5: 0x0646, 0xFEE9: 0x0647, 0xFEED: 0x0648, 0xFEEF: 0x0649,
    0xFEF1: 0x064A,
}


def shape_line(line: str) -> str:
    if not line or arabic_reshaper is None or not _ARABIC.search(line):
        return line
    try:
        return get_display(arabic_reshaper.reshape(line)).translate(_ISOLATED)
    except Exception:
        return line


def ar(text, width_chars: int = 0, max_lines: int = 0) -> str:
    """Shape Arabic text. When width_chars is given, wrap lines *before*
    reordering so multi-line paragraphs read top-to-bottom correctly."""
    lines = []
    for para in str(text or "").split("\n"):
        if width_chars and len(para) > width_chars:
            lines.extend(textwrap.wrap(para, width_chars) or [""])
        else:
            lines.append(para)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip()[:max(1, width_chars - 2) if width_chars else None] + "…"
    return "\n".join(shape_line(x) for x in lines)
