from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SLIDES = ROOT / "docs" / "report-assets" / "slides_day15"
OUT = ROOT / "docs" / "report-assets" / "diagrams"


def main() -> None:
    files = sorted(SLIDES.glob("slide-*.png"))
    if len(files) != 15:
        raise RuntimeError(f"ожидалось 15 слайдов, найдено {len(files)}")

    for source, target in (
        ("slide-01.png", "day15-slide-title.png"),
        ("slide-08.png", "day15-slide-architecture.png"),
        ("slide-11.png", "day15-slide-testing.png"),
    ):
        shutil.copyfile(SLIDES / source, OUT / target)

    columns, rows = 3, 5
    thumb = (640, 360)
    pad = 24
    width = columns * thumb[0] + (columns + 1) * pad
    height = rows * thumb[1] + (rows + 1) * pad + 50
    sheet = Image.new("RGB", (width, height), "#E9ECF3")
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 22)
    draw.text((pad, 14), "Project_Presentation.pptx - 15 слайдов", font=title_font, fill="#111827")
    for index, path in enumerate(files):
        image = Image.open(path).convert("RGB").resize(thumb, Image.LANCZOS)
        row, column = divmod(index, columns)
        x = pad + column * (thumb[0] + pad)
        y = 50 + pad + row * (thumb[1] + pad)
        sheet.paste(image, (x, y))
        draw.rectangle((x - 1, y - 1, x + thumb[0], y + thumb[1]), outline="#C3C9D6", width=2)
        draw.text((x + 8, y + 8), str(index + 1), font=title_font, fill="#5B6CFF")
    sheet.save(OUT / "day15-slide-grid.png")
    print(f"day15-slide-grid.png: {sheet.size}")


if __name__ == "__main__":
    main()
