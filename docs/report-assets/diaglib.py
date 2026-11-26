from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(r"C:\Windows\Fonts")
REG = FONT_DIR / "segoeui.ttf"
BOLD = FONT_DIR / "segoeuib.ttf"
MONO = FONT_DIR / "consola.ttf"

INK = "#1F3864"
ACCENT = "#2E74B5"
GRAY = "#595959"
LIGHT = "#F2F6FB"
PALE = "#DEEAF6"
WHITE = "#FFFFFF"


class Canvas:
    def __init__(self, width: int, height: int) -> None:
        self.w = width
        self.h = height
        self.img = Image.new("RGB", (width, height), WHITE)
        self.d = ImageDraw.Draw(self.img)
        self._fonts: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}

    def font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = (size, bold)
        if key not in self._fonts:
            self._fonts[key] = ImageFont.truetype(str(BOLD if bold else REG), size)
        return self._fonts[key]

    def text(self, x, y, s, size=26, bold=False, fill=INK, anchor="la"):
        self.d.text((x, y), s, font=self.font(size, bold), fill=fill, anchor=anchor)

    def measure(self, s, size=26, bold=False) -> tuple[int, int]:
        box = self.d.textbbox((0, 0), s, font=self.font(size, bold))
        return box[2] - box[0], box[3] - box[1]

    def wrap(self, s: str, size: int, max_width: int, bold: bool = False) -> list[str]:
        words = s.split()
        lines: list[str] = []
        current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            if self.measure(trial, size, bold)[0] <= max_width or not current:
                current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines

    def title(self, s: str, y: int = 26, size: int = 44) -> None:
        self.text(self.w // 2, y, s, size=size, bold=True, anchor="ma")

    def multiline(
        self,
        x,
        y,
        lines,
        size=24,
        bold=False,
        fill=INK,
        anchor="mm",
        spacing=1.25,
    ):

        if isinstance(lines, str):
            lines = [lines]
        line_h = int(size * spacing)
        total = line_h * len(lines)
        start = y - total // 2 + line_h // 2
        for i, line in enumerate(lines):
            self.text(x, start + i * line_h, line, size=size, bold=bold, fill=fill, anchor=anchor)

    def _dash_line(self, p1, p2, fill, width=3, dash=14, gap=10):
        (x1, y1), (x2, y2) = p1, p2
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if length == 0:
            return
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        pos = 0.0
        while pos < length:
            end = min(pos + dash, length)
            self.d.line(
                [(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)],
                fill=fill,
                width=width,
            )
            pos += dash + gap

    def box(
        self,
        x,
        y,
        w,
        h,
        lines=None,
        *,
        size=24,
        bold=False,
        fill=LIGHT,
        outline=INK,
        width=3,
        radius=8,
        dashed=False,
        align="center",
        pad=14,
        title=None,
        title_size=None,
        title_fill=None,
    ):
        if dashed:
            self.d.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=fill, outline=None)
            self._dashed_rect(x, y, w, h, outline, width, radius)
        else:
            self.d.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=fill, outline=outline, width=width)

        top = y + pad
        if title:
            ts = title_size or size
            self.text(x + w // 2, top, title, size=ts, bold=True, fill=title_fill or outline, anchor="ma")
            top += int(ts * 1.4)

        if lines:
            if isinstance(lines, str):
                lines = [lines]
            wrapped: list[str] = []
            for line in lines:
                wrapped.extend(self.wrap(line, size, w - 2 * pad, bold))
            line_h = int(size * 1.28)
            total = line_h * len(wrapped)
            block_top = top if title else y + (h - total) // 2
            if title:
                block_top = y + pad + int((title_size or size) * 1.4)
                block_top = max(block_top, y + (h - total) // 2 - 4)
            for i, line in enumerate(wrapped):
                if align == "center":
                    self.text(x + w // 2, block_top + i * line_h, line, size=size, bold=bold, anchor="ma")
                else:
                    self.text(x + pad, block_top + i * line_h, line, size=size, bold=bold, anchor="la")
        return (x, y, w, h)

    def _dashed_rect(self, x, y, w, h, color, width, radius):

        self._dash_line((x + radius, y), (x + w - radius, y), color, width)
        self._dash_line((x + radius, y + h), (x + w - radius, y + h), color, width)
        self._dash_line((x, y + radius), (x, y + h - radius), color, width)
        self._dash_line((x + w, y + radius), (x + w, y + h - radius), color, width)

    def ellipse(self, cx, cy, rx, ry, lines, *, size=23, fill=WHITE, outline=INK, width=3, bold=False):
        self.d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=fill, outline=outline, width=width)
        if isinstance(lines, str):
            lines = [lines]
        wrapped: list[str] = []
        for line in lines:
            wrapped.extend(self.wrap(line, size, int(rx * 1.75), bold))
        self.multiline(cx, cy, wrapped, size=size, bold=bold, spacing=1.22)

    def diamond(self, cx, cy, w, h, lines, *, size=22, fill=WHITE, outline=INK, width=3):
        self.d.polygon(
            [(cx, cy - h // 2), (cx + w // 2, cy), (cx, cy + h // 2), (cx - w // 2, cy)],
            fill=fill,
            outline=outline,
            width=width,
        )
        if isinstance(lines, str):
            lines = [lines]
        wrapped: list[str] = []
        for line in lines:
            wrapped.extend(self.wrap(line, size, int(w * 0.55)))
        self.multiline(cx, cy, wrapped, size=size, spacing=1.2)

    def arrow(
        self,
        pts,
        label=None,
        *,
        color=INK,
        width=3,
        dashed=False,
        head=16,
        label_size=21,
        label_at=None,
        label_bg=True,
        both=False,
    ):
        if len(pts) < 2:
            return
        if dashed:
            for a, b in zip(pts, pts[1:]):
                self._dash_line(a, b, color, width)
        else:
            self.d.line(pts, fill=color, width=width, joint="curve")

        def draw_head(tip, prev):
            (x1, y1), (x2, y2) = prev, tip
            dx, dy = x2 - x1, y2 - y1
            length = (dx * dx + dy * dy) ** 0.5 or 1
            ux, uy = dx / length, dy / length
            px, py = -uy, ux
            base = (x2 - ux * head, y2 - uy * head)
            self.d.polygon(
                [
                    tip,
                    (base[0] + px * head * 0.55, base[1] + py * head * 0.55),
                    (base[0] - px * head * 0.55, base[1] - py * head * 0.55),
                ],
                fill=color,
            )

        draw_head(pts[-1], pts[-2])
        if both:
            draw_head(pts[0], pts[1])

        if label:
            if label_at:
                lx, ly = label_at
            else:
                mid = pts[len(pts) // 2]
                lx, ly = mid
            tw, th = self.measure(label, label_size)
            if label_bg:
                self.d.rectangle(
                    (lx - tw // 2 - 6, ly - th // 2 - 6, lx + tw // 2 + 6, ly + th // 2 + 8),
                    fill=WHITE,
                )
            self.text(lx, ly, label, size=label_size, fill=color, anchor="mm")

    def actor(self, x, y, label, *, size=24, color=INK, scale=1.0):

        s = scale
        self.d.ellipse((x - 14 * s, y - 14 * s, x + 14 * s, y + 14 * s), outline=color, width=3)
        self.d.line((x, y + 14 * s, x, y + 64 * s), fill=color, width=3)
        self.d.line((x - 28 * s, y + 34 * s, x + 28 * s, y + 34 * s), fill=color, width=3)
        self.d.line((x, y + 64 * s, x - 24 * s, y + 100 * s), fill=color, width=3)
        self.d.line((x, y + 64 * s, x + 24 * s, y + 100 * s), fill=color, width=3)
        self.text(x, y + 108 * s, label, size=size, anchor="ma")

    def store(self, x, y, w, h, code, name, *, size=23):

        self.d.rectangle((x, y, x + w, y + h), fill=LIGHT, outline=INK, width=3)
        self.d.line((x + 56, y, x + 56, y + h), fill=INK, width=3)
        self.text(x + 28, y + h // 2, code, size=size, bold=True, anchor="mm")
        lines = self.wrap(name, size, w - 80)
        self.multiline(x + 56 + (w - 56) // 2, y + h // 2, lines, size=size)

    def idef_box(self, x, y, w, h, num, name, *, size=23, fill=LIGHT):
        self.d.rectangle((x, y, x + w, y + h), fill=fill, outline=INK, width=3)
        lines = self.wrap(name, size, w - 30)
        self.multiline(x + w // 2, y + h // 2 - 8, lines, size=size)
        self.text(x + w - 10, y + h - 10, num, size=size - 3, bold=True, anchor="rs")

    def band(self, x, y, w, h, label, *, size=24, fill="#EAF1F9"):
        self.d.rectangle((x, y, x + w, y + h), fill=fill, outline="#B4C6E7", width=2)
        self.text(x + 16, y + 12, label, size=size, bold=True, fill=GRAY, anchor="la")

    def save(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.img.save(path, dpi=(200, 200))
        return path
