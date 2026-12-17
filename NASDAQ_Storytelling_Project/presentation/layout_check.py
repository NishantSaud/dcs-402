"""Measure the deck's layout without a slide renderer.

Wraps every text box's text with Arial's real font metrics and reports:
* text that needs more height than its box (overflow onto whatever sits below);
* a single word or number wider than its box (it would break mid-word);
* shapes closer than 0.45" to the slide's side edges or outside the slide;
* shapes that overlap without one containing the other (e.g. a text box running into a chart).

Charts are checked as boxes only; labels drawn inside a chart are laid out by PowerPoint.

    .venv/bin/python -m presentation.layout_check presentation/Hindsight_Is_20.pptx
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont
from pptx import Presentation
from pptx.util import Emu

FONT_DIR = Path("/System/Library/Fonts/Supplemental")
FONT_FILES = {(False, False): "Arial.ttf", (True, False): "Arial Bold.ttf",
              (False, True): "Arial Italic.ttf", (True, True): "Arial Bold Italic.ttf"}
LINE_HEIGHT = 1.17            # Arial's ascent + descent + line gap, as a multiple of the font size
EMU_PER_IN = 914400


def fonts_available() -> bool:
    return all((FONT_DIR / f).exists() for f in FONT_FILES.values())


@lru_cache(maxsize=None)
def _font(bold: bool, italic: bool, size_pt: float):
    return ImageFont.truetype(str(FONT_DIR / FONT_FILES[(bold, italic)]), size=int(round(size_pt * 20)))


def text_width_in(text: str, bold: bool, italic: bool, size_pt: float) -> float:
    """Width in inches (fonts are loaded at 20x for sub-point precision)."""
    return _font(bold, italic, size_pt).getlength(text) / 20 / 72


@dataclass
class Box:
    slide: int
    name: str
    left: float
    top: float
    width: float
    height: float
    kind: str
    text_height: float = 0.0

    @property
    def right(self):
        return self.left + self.width

    @property
    def bottom(self):
        return self.top + max(self.height, self.text_height)


def _inherited(shape, attr):
    v = getattr(shape, attr)
    if v is None and shape.is_placeholder:
        layout_ph = shape.part.slide_layout.placeholders.get(idx=shape.placeholder_format.idx)
        if layout_ph is not None:
            v = getattr(layout_ph, attr)
    return v


def _run_props(run, para):
    f = run.font
    size = f.size.pt if f.size is not None else None
    if size is None:
        size = 36.0 if para._parent is not None and False else 18.0
    return bool(f.bold), bool(f.italic), size


def paragraph_lines(para, width_in: float, default_size: float):
    """Greedy word wrap across runs; returns (number of lines, tallest font, widest single word, its width)."""
    tokens = []                                            # (word, trailing space, bold, italic, size)
    for run in para.runs:
        f = run.font
        size = f.size.pt if f.size is not None else default_size
        bold, italic = bool(f.bold), bool(f.italic)
        parts = run.text.split(" ")
        for i, w in enumerate(parts):
            tokens.append((w, i < len(parts) - 1, bold, italic, size))
    if not tokens or all(not t[0] for t in tokens):
        size = max([t[4] for t in tokens], default=default_size)
        return 1, size, "", 0.0
    lines, x, tallest, widest, widest_w = 1, 0.0, 0.0, "", 0.0
    for word, space, bold, italic, size in tokens:
        tallest = max(tallest, size)
        ww = text_width_in(word, bold, italic, size)
        sw = text_width_in(" ", bold, italic, size) if space else 0.0
        if ww > widest_w:
            widest, widest_w = word, ww
        if x > 0 and x + ww > width_in + 1e-3:
            lines += 1
            x = 0.0
        x += ww + sw
    return lines, tallest, widest, widest_w


def measure(shape, default_size: float = 18.0):
    tf = shape.text_frame
    width = Emu(_inherited(shape, "width")).inches
    ins_l = Emu(tf.margin_left).inches if tf.margin_left is not None else 0.1
    ins_r = Emu(tf.margin_right).inches if tf.margin_right is not None else 0.1
    ins_t = Emu(tf.margin_top).inches if tf.margin_top is not None else 0.05
    ins_b = Emu(tf.margin_bottom).inches if tf.margin_bottom is not None else 0.05
    inner = width - ins_l - ins_r
    total, problems = ins_t + ins_b, []
    for para in tf.paragraphs:
        n, size, widest, widest_w = paragraph_lines(para, inner, default_size)
        spacing = para.line_spacing if isinstance(para.line_spacing, float) else 1.0
        after = para.space_after.pt / 72 if para.space_after is not None else 0.0
        total += n * size * LINE_HEIGHT * spacing / 72 + after
        if widest_w > inner + 1e-3:
            problems.append(f"'{widest}' is {widest_w:.2f}\" wide in a {inner:.2f}\" box (breaks mid-word)")
    return total, problems


def check(path: str | Path, side_margin: float = 0.45) -> list[str]:
    prs = Presentation(str(path))
    W, H = prs.slide_width / EMU_PER_IN, prs.slide_height / EMU_PER_IN
    issues = []
    for n, slide in enumerate(prs.slides, 1):
        boxes = []
        for shape in slide.shapes:
            left, top = _inherited(shape, "left"), _inherited(shape, "top")
            width, height = _inherited(shape, "width"), _inherited(shape, "height")
            if None in (left, top, width, height):
                continue
            b = Box(n, shape.name, left / EMU_PER_IN, top / EMU_PER_IN, width / EMU_PER_IN, height / EMU_PER_IN,
                    "chart" if shape.has_chart else "table" if shape.has_table else
                    "text" if shape.shape_type == 17 or shape.is_placeholder else "shape")
            if shape.has_text_frame and shape.text_frame.text.strip():
                default = 36.0 if shape.is_placeholder else 18.0
                b.text_height, probs = measure(shape, default)
                issues += [f"slide {n} · {shape.name}: {p}" for p in probs]
                if b.text_height > b.height + 0.03:
                    issues.append(f"slide {n} · {shape.name}: text needs {b.text_height:.2f}\" but the box is "
                                  f"{b.height:.2f}\" ({shape.text_frame.text[:50]!r})")
            if b.left < side_margin - 1e-3 or b.right > W - side_margin + 1e-3 or b.top < 0.3 or b.top + b.height > H - 0.2:
                issues.append(f"slide {n} · {shape.name}: outside the safe area "
                              f"(x {b.left:.2f}–{b.right:.2f}, y {b.top:.2f}–{b.top + b.height:.2f})")
            boxes.append(b)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                ix = min(a.right, b.right) - max(a.left, b.left)
                iy = min(a.bottom, b.bottom) - max(a.top, b.top)
                if ix <= 0.005 or iy <= 0.005:
                    continue
                contains = lambda o, i_: (o.left <= i_.left + 0.01 and o.right >= i_.right - 0.01 and
                                          o.top <= i_.top + 0.01 and o.bottom >= i_.bottom - 0.01)
                if contains(a, b) or contains(b, a):
                    continue
                issues.append(f"slide {n}: '{a.name}' and '{b.name}' overlap ({ix:.2f}\" × {iy:.2f}\")")
    return issues


if __name__ == "__main__":
    if not fonts_available():
        sys.exit("Arial font files not found; this check needs macOS's Supplemental fonts.")
    found = check(sys.argv[1] if len(sys.argv) > 1 else "presentation/Hindsight_Is_20.pptx")
    print("\n".join(found) if found else "No layout problems found.")
