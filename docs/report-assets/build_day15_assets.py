from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets" / "diagrams"
PRES = ROOT / "presentation"
TEMP = Path(r"C:\Users\sound\AppData\Local\Temp\opencode")

FONT_DIR = Path(r"C:\Windows\Fonts")
REG = FONT_DIR / "segoeui.ttf"
BOLD = FONT_DIR / "segoeuib.ttf"
MONO = Path(r"C:\Windows\Fonts\consola.ttf")
TREE = Path(matplotlib.__file__).parent / "mpl-data" / "fonts" / "ttf" / "DejaVuSansMono.ttf"

INK = "#111827"
MUTED = "#5B6474"
ACCENT = "#5B6CFF"
ACCENT_DARK = "#3F4ED8"
TEAL = "#0E9F7E"
RED = "#D9534F"
SOFT = "#F3F5FB"
LINE = "#D9DEEA"
WHITE = "#FFFFFF"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(BOLD if bold else REG), size)


def mono(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(MONO), size)


def text(draw, xy, value, size=28, bold=False, fill=INK, anchor="la"):
    draw.text(xy, value, font=font(size, bold), fill=fill, anchor=anchor)


def center_text(draw, box, value, size=28, bold=False, fill=INK):
    x0, y0, x1, y1 = box
    draw.text(((x0 + x1) / 2, (y0 + y1) / 2), value, font=font(size, bold), fill=fill, anchor="mm")


def arrow(draw, start, end, color=ACCENT, width=4):
    draw.line([start, end], fill=color, width=width)
    x0, y0 = start
    x1, y1 = end
    if abs(x1 - x0) >= abs(y1 - y0):
        direction = 1 if x1 > x0 else -1
        points = [(x1, y1), (x1 - 14 * direction, y1 - 8), (x1 - 14 * direction, y1 + 8)]
    else:
        direction = 1 if y1 > y0 else -1
        points = [(x1, y1), (x1 - 8, y1 - 14 * direction), (x1 + 8, y1 - 14 * direction)]
    draw.polygon(points, fill=color)


def card(draw, box, title, subtitle="", fill=WHITE, border=LINE, title_size=24, sub_size=17):
    draw.rounded_rectangle(box, radius=14, fill=fill, outline=border, width=2)
    x0, y0, x1, y1 = box
    if subtitle:
        center_text(draw, (x0, y0 + 8, x1, y0 + 48), title, title_size, True)
        center_text(draw, (x0, y0 + 46, x1, y1 - 6), subtitle, sub_size, False, MUTED)
    else:
        center_text(draw, box, title, title_size, True)


def architecture() -> None:
    image = Image.new("RGB", (1680, 920), WHITE)
    draw = ImageDraw.Draw(image)
    text(draw, (60, 40), "Архитектура muza", 34, True)
    text(draw, (60, 88), "Три интерфейса, общее ядро и подключаемые источники", 20, False, MUTED)

    column = 520
    text(draw, (160, 160), "Интерфейсы", 22, True, ACCENT_DARK)
    text(draw, (column + 20, 160), "Ядро", 22, True, ACCENT_DARK)
    text(draw, (1330, 160), "Хранение", 22, True, ACCENT_DARK)

    interfaces = [
        ("CLI", "search, get, history"),
        ("Веб-панель", "FastAPI, локальный порт"),
        ("Десктоп", "PySide6, три вкладки"),
    ]
    ui_boxes = []
    for index, (title, subtitle) in enumerate(interfaces):
        box = (60, 210 + index * 160, 460, 330 + index * 160)
        card(draw, box, title, subtitle, fill="#F7F8FF", border="#C9CFFF")
        ui_boxes.append(box)

    core_boxes = [
        ("Реестр провайдеров", "единый интерфейс поиска"),
        ("Поиск и дедупликация", "опрос источников"),
        ("Очередь загрузок", "настраиваемое число потоков"),
        ("Теги и имена файлов", "ID3, обложка, шаблон"),
        ("История", "SQLite, проверка дублей"),
    ]
    for index, (title, subtitle) in enumerate(core_boxes):
        box = (column, 210 + index * 112, 1120, 306 + index * 112)
        card(draw, box, title, subtitle, fill="#FFFFFF", border="#C9CFFF", title_size=23, sub_size=16)

    providers_box = (column, 790, 1620, 880)
    draw.rounded_rectangle(providers_box, radius=12, fill="#F2FBF8", outline="#B7E6D8", width=2)
    text(draw, (column + 20, 812), "Провайдеры", 20, True, TEAL)
    chips = ["VK", "Яндекс", "SoundCloud", "Audius", "Jamendo", "Archive", "Deezer", "YouTube"]
    x = column + 230
    for chip in chips:
        width = int(font(15).getlength(chip)) + 26
        draw.rounded_rectangle((x, 832, x + width, 864), radius=9, fill=WHITE, outline="#B7E6D8")
        text(draw, (x + 13, 838), chip, 15, False, "#0B6B55")
        x += width + 10

    storage = [
        ("SQLite", "история и настройки"),
        ("Папка загрузок", "аудио, теги, обложки"),
        ("desktop.json", "параметры интерфейса"),
        (".env", "токены, не в Git"),
    ]
    storage_boxes = []
    for index, (title, subtitle) in enumerate(storage):
        box = (1300, 210 + index * 145, 1620, 330 + index * 145)
        card(draw, box, title, subtitle, fill="#FFFDF5", border="#F0DFA8", title_size=21, sub_size=15)
        storage_boxes.append(box)

    for box in ui_boxes:
        arrow(draw, (box[2] + 2, (box[1] + box[3]) // 2), (column - 8, 430), "#9AA6FF", 3)
    arrow(draw, (1128, 430), (1296, 430), "#9AA6FF", 3)
    arrow(draw, (1128, 286), (1296, 286), "#9AA6FF", 3)
    arrow(draw, (1128, 620), (1296, 740), "#9AA6FF", 3)
    arrow(draw, (760, 770), (760, 788), "#7ED9C0", 3)

    image.save(OUT / "day15-architecture.png")
    print("day15-architecture.png", image.size)


def tree_font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(TREE), size)


def product_structure() -> None:
    image = Image.new("RGB", (1500, 760), WHITE)
    draw = ImageDraw.Draw(image)
    text(draw, (50, 36), "Структура программного продукта", 32, True)
    text(draw, (50, 82), "Код, интерфейсы, тесты и материалы защиты", 18, False, MUTED)
    tree = [
        ("muza/", 0, ACCENT_DARK),
        ("muza/  ядро: провайдеры, загрузка, история", 1, INK),
        ("desktop/  PySide6: окно, вкладки, тема", 1, INK),
        ("tests/  233 основных и 15 десктопных тестов", 1, INK),
        ("docs/  отчёты, метрики, руководства", 1, INK),
        ("presentation/  материалы защиты", 1, ACCENT_DARK),
        ("Project_Presentation.pptx  15 слайдов", 2, MUTED),
        ("Speech.docx  текст на 8 минут", 2, MUTED),
        ("Defense_Questions.docx  20 вопросов", 2, MUTED),
        ("README.md, CHANGELOG.md, pyproject.toml", 1, INK),
    ]
    y = 150
    for label, level, color in tree:
        x = 80 + level * 52
        if level == 0:
            prefix = ""
        elif level == 1:
            prefix = "├── "
        else:
            prefix = "│   └── "
        draw.text((x, y), prefix + label, font=tree_font(23 if level < 2 else 20), fill=color)
        y += 48 if level < 2 else 40
    draw.line((76, 140, 1420, 140), fill=LINE, width=2)
    image.save(OUT / "day15-product-structure.png")
    print("day15-product-structure.png", image.size)


def testing() -> None:
    image = Image.new("RGB", (1500, 720), WHITE)
    draw = ImageDraw.Draw(image)
    text(draw, (50, 36), "Тестирование и результаты", 32, True)
    text(draw, (50, 82), "Проверки запускаются локально и в GitHub Actions", 18, False, MUTED)

    cards = [
        ("233", "основных теста", "модели, провайдеры, загрузка", "#EEF0FF", "#C9CFFF", ACCENT_DARK),
        ("15", "тестов десктопа", "окно, поиск, настройки", "#EAF9F4", "#B7E6D8", TEAL),
        ("57%", "покрытие ядра", "89% в файлах CI", "#FFF7E8", "#F0DFA8", "#9A6A00"),
        ("0", "ошибок Ruff", "стиль и импорты", "#FDEEEE", "#F3C7C6", "#A33A36"),
    ]
    for index, (value, title, subtitle, fill, border, color) in enumerate(cards):
        x0 = 50 + (index % 2) * 360
        y0 = 150 + (index // 2) * 210
        box = (x0, y0, x0 + 330, y0 + 180)
        draw.rounded_rectangle(box, radius=18, fill=fill, outline=border, width=2)
        text(draw, (x0 + 28, y0 + 24), value, 58, True, color)
        text(draw, (x0 + 28, y0 + 100), title, 21, True, INK)
        text(draw, (x0 + 28, y0 + 134), subtitle, 15, False, MUTED)

    chart = (790, 150, 1450, 650)
    draw.rounded_rectangle(chart, radius=18, fill="#FAFBFE", outline=LINE, width=2)
    text(draw, (chart[0] + 26, chart[1] + 20), "Покрытие тестами", 20, True)
    donuts = [
        ("57%", "всего ядра", 0.57, ACCENT),
        ("89%", "файлы в CI", 0.89, TEAL),
    ]
    for index, (value, label, ratio, color) in enumerate(donuts):
        left = chart[0] + 42 + index * 300
        box = (left, chart[1] + 70, left + 210, chart[1] + 280)
        draw.arc(box, start=-90, end=270, fill="#E8EBF4", width=20)
        draw.arc(box, start=-90, end=-90 + int(360 * ratio), fill=color, width=20)
        center_text(draw, box, value, 42, True, color)
        text(draw, (left + 105, chart[1] + 292), label, 18, False, MUTED, anchor="ma")
    text(draw, (chart[0] + 28, chart[1] + 330), "Что покрыто", 18, True)
    checks = ["модели и валидация", "пути и имена файлов", "история и дубли", "загрузка и HLS"]
    for index, item in enumerate(checks):
        y = chart[1] + 362 + index * 32
        draw.ellipse((chart[0] + 30, y + 6, chart[0] + 42, y + 18), fill=TEAL)
        text(draw, (chart[0] + 54, y), item, 17, False, INK)
    image.save(OUT / "day15-testing.png")
    print("day15-testing.png", image.size)


def presentation_tree() -> None:
    files = [
        ("presentation/", "каталог материалов защиты", 0, True),
        ("Project_Presentation.pptx", "15 слайдов, 16:9", 1, False),
        ("Speech.docx", "текст выступления, 8:20", 1, False),
        ("Defense_Questions.docx", "20 вопросов с ответами", 1, False),
        ("assets/", "схемы и скриншоты для слайдов", 1, False),
        ("architecture.png", "схема архитектуры", 2, False),
        ("structure.png", "структура продукта", 2, False),
        ("testing.png", "результаты тестирования", 2, False),
        ("ui-search-results.png", "поиск и выбор треков", 2, False),
        ("ui-downloads.png", "очередь загрузок", 2, False),
        ("ui-settings.png", "настройки", 2, False),
    ]
    width, height = 1500, 880
    image = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(image)
    text(draw, (50, 36), "Структура папки presentation", 32, True)
    text(draw, (50, 82), "Все материалы защиты хранятся в репозитории", 18, False, MUTED)
    y = 150
    for name, note, level, bold in files:
        x = 80 + level * 50
        if level == 0:
            prefix = ""
        elif level == 1:
            prefix = "├── "
        else:
            prefix = "│   ├── "
        color = ACCENT_DARK if level == 0 else (INK if level == 1 else MUTED)
        draw.text((x, y), prefix + name, font=tree_font(24 if level < 2 else 20), fill=color)
        draw.text((820, y + 4), note, font=font(17), fill=MUTED)
        y += 62 if level < 2 else 48
    draw.line((76, 140, 1420, 140), fill=LINE, width=2)
    image.save(OUT / "day15-presentation-tree.png")
    print("day15-presentation-tree.png", image.size)


def rehearsal() -> None:
    width, height = 1600, 1010
    image = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(image)
    text(draw, (50, 36), "Результаты репетиции", 32, True)
    text(draw, (50, 82), "Три прогона, замер времени и работа над замечаниями", 18, False, MUTED)

    headers = ["Прогон", "План", "Факт", "Отклонение", "Главное замечание"]
    rows = [
        ["1", "8:20", "10:12", "+1:52", "Слайд 6 перегружен, темп замедлен"],
        ["2", "8:20", "8:58", "+0:38", "Остались паузы на поиске"],
        ["3", "8:20", "8:24", "+0:04", "Темп ровный, демонстрация уложилась"],
    ]
    x_positions = [70, 300, 470, 650, 880]
    y = 150
    draw.rounded_rectangle((60, y, 1540, y + 60), radius=10, fill="#EEF0FF")
    for x, head in zip(x_positions, headers):
        text(draw, (x, y + 16), head, 20, True, ACCENT_DARK)
    y += 60
    for index, row in enumerate(rows):
        draw.rectangle((60, y, 1540, y + 64), fill=WHITE if index % 2 == 0 else "#FAFBFE")
        for x, value in zip(x_positions, row):
            text(draw, (x, y + 18), value, 20, index == 2, INK)
        y += 64
    draw.rectangle((60, 150, 1540, y), outline=LINE, width=2)

    text(draw, (60, 430), "Замечания и устранение", 24, True)
    notes = [
        ("1. Слайд 6 перегружен", "Сократили описания, увеличили шрифт, детали перенесли в речь."),
        ("2. Переход к папке занимал 20 секунд", "Папка открывается заранее, добавлен ярлык на рабочем столе."),
        ("3. Пауза на поиске", "Во время ожидания звучит объяснение, есть резервные скриншоты."),
        ("4. Резервная запись не проверена", "Запись открыта на проекторе, разрешение и звук в норме."),
    ]
    y = 480
    for title, note in notes:
        draw.rounded_rectangle((60, y, 1540, y + 90), radius=12, fill="#F7F8FF", outline="#D9DEEA", width=2)
        text(draw, (84, y + 18), title, 21, True, INK)
        text(draw, (84, y + 52), note, 18, False, MUTED)
        y += 110

    text(draw, (60, 950), "Итог: 8 минут 24 секунды, отклонение от плана 4 секунды.", 20, True, TEAL)
    image.save(OUT / "day15-rehearsal.png")
    print("day15-rehearsal.png", image.size)


def run(command: list[str]) -> list[str]:
    env = dict(os.environ, NO_COLOR="1", TERM="dumb", COLUMNS="160")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    output = (result.stdout or "") + (result.stderr or "")
    return [line.rstrip() for line in output.splitlines() if line.strip()]


def raw_terminal(name: str, title: str, lines: list[str], size: int = 17) -> None:
    face = mono(size)
    line_h = int(size * 1.55)
    pad = int(size * 1.2)
    width = 1500
    height = pad * 2 + line_h * (len(lines) + 1)
    image = Image.new("RGB", (width, height), WHITE)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width - 1, height - 1), outline="#2E74B5", width=2)
    draw.text((pad, pad), title, font=face, fill="#2E74B5")
    for index, line in enumerate(lines, start=1):
        draw.text((pad, pad + line_h * index), line, font=face, fill="#111111")
    image.save(OUT / name)
    print(f"{name}: {image.size}")


def git_evidence() -> None:
    log = run(["git", "log", "--oneline", "-8"])
    branch = run(["git", "branch", "--show-current"])
    tag = run(["git", "tag", "--list", "v1.0.0"])
    raw_terminal(
        "day15-git.png",
        "Состояние репозитория перед защитой",
        [
            "> git branch --show-current",
            *branch,
            "",
            "> git log --oneline -8",
            *log,
            "",
            "> git tag --list v1.0.0",
            *tag,
        ],
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    PRES.mkdir(parents=True, exist_ok=True)
    (PRES / "assets").mkdir(parents=True, exist_ok=True)
    architecture()
    product_structure()
    testing()
    presentation_tree()
    rehearsal()
    git_evidence()
    for source, target in (
        ("day14-ui-search-results.png", "day15-ui-search.png"),
        ("day14-ui-downloads.png", "day15-ui-downloads.png"),
        ("day14-ui-settings.png", "day15-ui-settings.png"),
        ("day14-ui-collection.png", "day15-ui-collection.png"),
    ):
        shutil.copyfile(OUT / source, OUT / target)
        print(f"{target}: copy")
    print("day15 assets ready")


if __name__ == "__main__":
    main()
