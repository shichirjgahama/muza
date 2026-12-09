from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "presentation"
ASSETS = OUT / "assets"
DIAG = ROOT / "docs" / "report-assets" / "diagrams"

INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x5B, 0x64, 0x74)
ACCENT = RGBColor(0x5B, 0x6C, 0xFF)
ACCENT_DARK = RGBColor(0x3F, 0x4E, 0xD8)
TEAL = RGBColor(0x0E, 0x9F, 0x7E)
SOFT = RGBColor(0xF3, 0xF5, 0xFB)
LINE = RGBColor(0xD9, 0xDE, 0xEA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x0E, 0x15, 0x25)
LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
RED = RGBColor(0xD9, 0x53, 0x4F)
RED_SOFT = RGBColor(0xFD, 0xEE, 0xEE)
GREEN_SOFT = RGBColor(0xEC, 0xF9, 0xF4)
INDIGO_SOFT = RGBColor(0xEE, 0xF0, 0xFF)
AMBER_SOFT = RGBColor(0xFF, 0xF7, 0xE8)

FONT = "Segoe UI"
SW = 13.333
SH = 7.5


def tx(
    slide,
    x,
    y,
    w,
    h,
    text,
    size=18,
    bold=False,
    color=INK,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    spacing=1.0,
    after=0,
    font=FONT,
    italic=False,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    lines = text.split("\n")
    for index, line in enumerate(lines):
        p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(after)
        run = p.add_run()
        run.text = line
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.italic = italic
        run.font.color.rgb = color
    return box


def rect(slide, x, y, w, h, fill, line=None, radius=True, shape=MSO_SHAPE.ROUNDED_RECTANGLE, line_width=1.0):
    kind = shape
    box = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    if line is None:
        box.line.fill.background()
    else:
        box.line.color.rgb = line
        box.line.width = Pt(line_width)
    box.shadow.inherit = False
    if radius and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            box.adjustments[0] = 0.07
        except Exception:
            pass
    if box.has_text_frame:
        box.text_frame.text = ""
    return box


def accent_bar(slide, x, y, w=0.06, h=0.42, color=ACCENT):
    rect(slide, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE)


def footer(slide, number):
    rect(slide, 0.72, 6.98, 11.89, 0.008, LINE, shape=MSO_SHAPE.RECTANGLE)
    tx(slide, 0.72, 7.08, 6.0, 0.25, "muza · 1.0.0", 9, False, MUTED)
    tx(slide, 11.7, 7.08, 1.0, 0.25, str(number), 9, False, MUTED, PP_ALIGN.RIGHT)


def header(slide, number, kicker, title, subtitle=None):
    rect(slide, 0, 0, SW, 0.09, ACCENT, shape=MSO_SHAPE.RECTANGLE)
    tx(slide, 0.72, 0.38, 8.5, 0.28, kicker, 10.5, True, ACCENT_DARK)
    tx(slide, 0.72, 0.68, 11.9, 0.62, title, 30, True, INK)
    if subtitle:
        tx(slide, 0.72, 1.28, 11.9, 0.4, subtitle, 13.5, False, MUTED)
    footer(slide, number)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def new(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def chip(slide, x, y, w, h, label, fill=WHITE, line=LINE, color=INK, size=13, bold=False):
    rect(slide, x, y, w, h, fill, line)
    tx(slide, x, y + 0.02, w, h - 0.04, label, size, bold, color, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)


def crop(src: Path, dst: Path, top: int, bottom: int | None = None):
    image = Image.open(src).convert("RGB")
    image = image.crop((0, top, image.width, bottom or image.height))
    dst.parent.mkdir(parents=True, exist_ok=True)
    image.save(dst)
    return dst


def prepare_assets():
    ASSETS.mkdir(parents=True, exist_ok=True)
    crop(DIAG / "day15-architecture.png", ASSETS / "architecture.png", 132)
    crop(DIAG / "day15-product-structure.png", ASSETS / "structure.png", 158, 620)
    crop(DIAG / "day15-testing.png", ASSETS / "testing.png", 122)
    for name in ("search-results", "downloads", "settings"):
        source = DIAG / f"day14-ui-{name}.png"
        target = ASSETS / f"ui-{name}.png"
        Image.open(source).convert("RGB").save(target)


def slide_1(prs):
    slide = new(prs)
    rect(slide, 0, 0, SW, SH, DARK, shape=MSO_SHAPE.RECTANGLE)
    for index in range(5):
        ring = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            Inches(9.2 + index * 0.0),
            Inches(1.1 + index * 0.0),
            Inches(5.2 - index * 0.8),
            Inches(5.2 - index * 0.8),
        )
        ring.fill.background()
        ring.line.color.rgb = RGBColor(0x25, 0x31, 0x4D)
        ring.line.width = Pt(1.2)
        ring.shadow.inherit = False
    tx(slide, 0.85, 0.75, 6.5, 0.3, "МУЗЫКАЛЬНЫЙ АГРЕГАТОР", 11, True, ACCENT)
    tx(slide, 0.8, 1.45, 7.0, 1.2, "muza", 74, True, WHITE)
    tx(
        slide,
        0.85,
        2.9,
        6.0,
        1.3,
        "Поиск, загрузка и личная библиотека\nиз нескольких источников",
        25,
        False,
        RGBColor(0xD6, 0xDC, 0xEA),
        spacing=1.15,
    )
    rect(slide, 0.85, 4.55, 1.15, 0.06, ACCENT, shape=MSO_SHAPE.RECTANGLE)
    tx(slide, 0.85, 4.85, 4.6, 0.3, "Иркитов И., группа ИСП331", 14, True, WHITE)
    tx(slide, 0.85, 5.25, 5.4, 0.3, "Практика, день 15 · 09.12.2026", 13, False, RGBColor(0xA9, 0xB2, 0xC6))
    tx(slide, 0.85, 6.55, 5.0, 0.3, "Версия 1.0.0", 12, True, TEAL)
    tx(slide, 7.25, 6.55, 5.25, 0.3, "github.com/shichirjgahama/muza", 11, False, RGBColor(0xA9, 0xB2, 0xC6), PP_ALIGN.RIGHT)
    notes(
        slide,
        "Добрый день. Меня зовут Иркитов Ильдар, группа ИСП331. Тема проекта: muza, "
        "музыкальный агрегатор для поиска и загрузки доступных треков из нескольких источников.",
    )


def slide_2(prs):
    slide = new(prs)
    header(
        slide,
        2,
        "02 / АКТУАЛЬНОСТЬ",
        "Музыка есть везде. Единого окна нет.",
        "Пользователь собирает коллекцию из нескольких сервисов и вручную переносит ссылки.",
    )
    tx(
        slide,
        0.75,
        1.95,
        6.2,
        2.0,
        "Каталоги разрознены: трек есть в одном сервисе, альбом в другом, а сохранённая музыка "
        "привязана к аккаунту. Приложения не обмениваются результатами, имена файлов часто нечитаемы, "
        "а история загрузок теряется.",
        17,
        False,
        INK,
        spacing=1.32,
    )
    rect(slide, 7.35, 1.95, 5.2, 2.0, INDIGO_SOFT, RGBColor(0xC9, 0xCF, 0xFF))
    accent_bar(slide, 7.6, 2.18, 0.05, 0.55)
    tx(slide, 7.8, 2.15, 4.5, 0.35, "Что происходит на практике", 15, True, ACCENT_DARK)
    tx(
        slide,
        7.8,
        2.55,
        4.45,
        1.2,
        "Открыть несколько вкладок, найти трек, скопировать ссылку, сохранить файл, "
        "переименовать вручную и не потерять запись о загрузке.",
        14,
        False,
        INK,
        spacing=1.2,
    )
    cards = [
        ("8", "источников", "VK, Яндекс, SoundCloud, Audius, Jamendo, Archive, Deezer, YouTube"),
        ("3", "интерфейса", "CLI, локальная веб-панель и десктопное приложение"),
        ("1", "библиотека", "общая папка, теги, обложки и история в SQLite"),
    ]
    for index, (value, label, text) in enumerate(cards):
        x = 0.75 + index * 4.05
        rect(slide, x, 4.55, 3.75, 1.85, SOFT, LINE)
        tx(slide, x + 0.28, 4.75, 1.2, 0.7, value, 40, True, ACCENT_DARK)
        tx(slide, x + 1.05, 4.9, 2.5, 0.35, label, 16, True, INK)
        tx(slide, x + 1.05, 5.3, 2.45, 0.9, text, 11.5, False, MUTED, spacing=1.15)
    notes(
        slide,
        "Сегодня музыка распределена по разным сервисам. Пользователь тратит время на перенос ссылок "
        "и ручное переименование файлов. muza собирает поиск, загрузку и историю в одном окне.",
    )


def slide_3(prs):
    slide = new(prs)
    header(slide, 3, "03 / ПРОБЛЕМА И РЕШЕНИЕ", "Проблема и её решение")
    rect(slide, 0.75, 1.75, 5.75, 4.95, RED_SOFT, RGBColor(0xF3, 0xC7, 0xC6))
    tx(slide, 1.05, 1.98, 4.8, 0.4, "Проблема", 21, True, RED)
    problems = [
        "Поиск разбросан по сайтам и приложениям",
        "Ссылки и плейлисты переносятся вручную",
        "Имена файлов нечитаемы, теги теряются",
        "Нет единой истории и проверки дублей",
        "Авторизация часто требует пароль и капчу",
    ]
    for index, item in enumerate(problems):
        y = 2.62 + index * 0.72
        rect(slide, 1.05, y + 0.08, 0.12, 0.12, RED, shape=MSO_SHAPE.OVAL)
        tx(slide, 1.3, y, 4.8, 0.55, item, 15, False, INK, spacing=1.1)

    arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(6.6), Inches(3.85), Inches(0.55), Inches(0.65))
    arrow.fill.solid()
    arrow.fill.fore_color.rgb = ACCENT
    arrow.line.fill.background()
    arrow.shadow.inherit = False

    rect(slide, 7.3, 1.75, 5.25, 4.95, GREEN_SOFT, RGBColor(0xB7, 0xE6, 0xD8))
    tx(slide, 7.6, 1.98, 4.5, 0.4, "Решение muza", 21, True, TEAL)
    solutions = [
        "Один запрос сразу ко всем включённым источникам",
        "Ссылка на трек, альбом или плейлист открывается в приложении",
        "Читаемые имена, ID3-теги и обложки",
        "История в SQLite и пропуск уже скачанного",
        "Только собственный токен, без пароля и капчи",
    ]
    for index, item in enumerate(solutions):
        y = 2.62 + index * 0.72
        rect(slide, 7.6, y + 0.08, 0.12, 0.12, TEAL, shape=MSO_SHAPE.OVAL)
        tx(slide, 7.85, y, 4.35, 0.55, item, 15, False, INK, spacing=1.1)
    tx(slide, 0.75, 6.82, 11.9, 0.3, "", 10, False, MUTED)
    notes(
        slide,
        "Проблема не в отсутствии музыки, а в отсутствии единого процесса. Решение: один поиск, "
        "один список результатов, одна папка и одна история. Доступ к VK и Яндекс Музыке только по токену.",
    )


def slide_4(prs):
    slide = new(prs)
    header(slide, 4, "04 / ЦЕЛЬ И ЗАДАЧИ", "Цель и задачи")
    rect(slide, 0.75, 1.7, 11.85, 1.25, DARK, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tx(slide, 1.05, 1.9, 7.4, 0.35, "ЦЕЛЬ", 11, True, ACCENT)
    tx(
        slide,
        1.05,
        2.2,
        11.1,
        0.55,
        "Собрать доступную музыку из разных сервисов в одну локальную библиотеку.",
        22,
        True,
        WHITE,
    )
    tasks = [
        ("01", "Единый поиск", "Параллельный опрос источников и общий список результатов."),
        ("02", "Загрузка", "Очередь, повторные попытки, читаемые имена и теги."),
        ("03", "История", "SQLite, статусы, пути и защита от повторной загрузки."),
        ("04", "Интерфейсы", "CLI, веб-панель и десктоп с тремя вкладками."),
        ("05", "Релиз", "Документация, тесты, CI и версия 1.0.0."),
    ]
    for index, (num, title, text) in enumerate(tasks):
        x = 0.75 + index * 2.39
        rect(slide, x, 3.25, 2.2, 3.3, WHITE, LINE)
        tx(slide, x + 0.22, 3.45, 0.8, 0.35, num, 12, True, ACCENT)
        tx(slide, x + 0.22, 3.85, 1.8, 0.6, title, 17, True, INK)
        tx(slide, x + 0.22, 4.55, 1.78, 1.7, text, 12, False, MUTED, spacing=1.2)
    notes(
        slide,
        "Цель проекта: собрать доступную музыку в одну библиотеку. Для этого нужно было решить пять задач: "
        "поиск, загрузка, история, три интерфейса и выпуск версии 1.0.0 с документацией.",
    )


def slide_5(prs):
    slide = new(prs)
    header(slide, 5, "05 / АУДИТОРИЯ", "Кому нужен muza", "Четыре роли с разными задачами и уровнем подготовки.")
    people = [
        ("Слушатель", "Собирает личную коллекцию", "Ищет треки, выбирает папку, скачивает альбомы."),
        ("Продвинутый пользователь", "Настраивает источники", "Добавляет токены, меняет шаблон имён и путь."),
        ("Разработчик", "Проверяет API и тесты", "Запускает CLI, веб-панель, читает журнал и метрики."),
        ("Администратор", "Поддерживает установку", "Обновляет зависимости, проверяет права и резервные копии."),
    ]
    for index, (title, role, text) in enumerate(people):
        x = 0.75 + (index % 2) * 6.05
        y = 1.95 + (index // 2) * 2.25
        rect(slide, x, y, 5.8, 2.0, WHITE, LINE)
        rect(slide, x, y, 0.09, 2.0, ACCENT if index % 2 == 0 else TEAL, shape=MSO_SHAPE.RECTANGLE)
        tx(slide, x + 0.32, y + 0.25, 5.1, 0.4, title, 19, True, INK)
        tx(slide, x + 0.32, y + 0.72, 5.1, 0.3, role, 12.5, True, ACCENT_DARK if index % 2 == 0 else TEAL)
        tx(slide, x + 0.32, y + 1.1, 5.1, 0.7, text, 13, False, MUTED, spacing=1.2)
    tx(slide, 0.75, 6.5, 11.9, 0.3, "Базовый сценарий: ввести запрос, выбрать треки, нажать «Скачать».", 13, False, MUTED)
    notes(
        slide,
        "Основная аудитория: слушатели, которые собирают локальную коллекцию. Отдельно выделены продвинутые "
        "пользователи, разработчики и администраторы. Базовый сценарий доступен без токенов.",
    )


def slide_6(prs):
    slide = new(prs)
    header(slide, 6, "06 / ВОЗМОЖНОСТИ", "Что умеет приложение", "Шесть функций, которые покрывают путь от запроса до файла.")
    features = [
        ("01", "Поиск по запросу", "Исполнитель, название или ссылка. Результаты из выбранных источников."),
        ("02", "Ссылки и коллекции", "Трек, альбом или плейлист открывается списком с числом треков."),
        ("03", "Очередь загрузок", "Прогресс, скорость, отмена, повтор и настройка числа потоков."),
        ("04", "Теги и имена", "ID3, обложка и шаблон имени без запрещённых символов."),
        ("05", "История и фильтры", "Статусы, пути, ошибки и пропуск уже скачанного."),
        ("06", "Настройки и CLI", "Токены, папка, шаблон. Команды search, get и history."),
    ]
    for index, (num, title, text) in enumerate(features):
        x = 0.75 + (index % 3) * 4.02
        y = 1.9 + (index // 3) * 2.18
        rect(slide, x, y, 3.75, 1.95, WHITE, LINE)
        rect(slide, x + 0.24, y + 0.24, 0.44, 0.44, INDIGO_SOFT, RGBColor(0xC9, 0xCF, 0xFF), shape=MSO_SHAPE.OVAL)
        tx(slide, x + 0.24, y + 0.28, 0.44, 0.3, num, 10, True, ACCENT_DARK, PP_ALIGN.CENTER)
        tx(slide, x + 0.82, y + 0.24, 2.7, 0.4, title, 16, True, INK)
        tx(slide, x + 0.24, y + 0.9, 3.25, 0.9, text, 12, False, MUTED, spacing=1.18)
    tx(slide, 0.75, 6.45, 11.9, 0.3, "Без стриминга, встроенного плеера и обхода DRM.", 12, True, MUTED)
    notes(
        slide,
        "Приложение умеет искать по запросу и ссылке, скачивать выбранное, писать теги и историю. "
        "Отдельно отмечу ограничения: это загрузчик, а не стриминговый сервис.",
    )


def slide_7(prs):
    slide = new(prs)
    header(slide, 7, "07 / ТЕХНОЛОГИИ", "Технологии", "Один язык для ядра и интерфейсов, минимум внешних сервисов.")
    layers = [
        ("Язык и ядро", ["Python 3.11+", "requests", "mutagen", "SQLite"], INDIGO_SOFT, ACCENT_DARK),
        ("Интерфейсы", ["PySide6", "FastAPI", "uvicorn", "Rich"], GREEN_SOFT, TEAL),
        ("Медиа", ["yt-dlp, opt-in", "HLS", "ID3", "ffprobe"], AMBER_SOFT, RGBColor(0x9A, 0x6A, 0x00)),
        ("Инженерия", ["unittest", "Ruff", "GitHub Actions", "Git"], SOFT, INK),
    ]
    for index, (title, items, fill, color) in enumerate(layers):
        y = 1.85 + index * 1.18
        rect(slide, 0.75, y, 11.85, 0.98, fill, LINE)
        tx(slide, 0.98, y + 0.25, 2.0, 0.4, title, 14, True, color)
        x = 3.0
        for item in items:
            width = 0.18 + len(item) * 0.105
            chip(slide, x, y + 0.25, width, 0.46, item, WHITE, LINE, INK, 11.5)
            x += width + 0.18
    tx(slide, 0.75, 6.55, 11.9, 0.3, "Тесты и стиль проверяются на каждый push, релиз собирается из main.", 12, False, MUTED)
    notes(
        slide,
        "Стек выбран под задачу: Python и requests для источников, SQLite для истории, PySide6 и FastAPI "
        "для двух графических интерфейсов, unittest и Ruff для качества.",
    )


def slide_8(prs):
    slide = new(prs)
    header(slide, 8, "08 / АРХИТЕКТУРА", "Архитектура приложения", "Общее ядро, реестр провайдеров и три интерфейса.")
    slide.shapes.add_picture(str(ASSETS / "architecture.png"), Inches(1.32), Inches(1.72), width=Inches(10.7))
    notes(
        slide,
        "Архитектура разделена на интерфейсы, ядро, провайдеры и хранение. Новый источник реализует общий "
        "интерфейс и регистрируется в реестре, остальные слои не меняются.",
    )


def slide_9(prs):
    slide = new(prs)
    header(slide, 9, "09 / СТРУКТУРА", "Структура программного продукта", "Код, интерфейсы, тесты и материалы защиты находятся в одном репозитории.")
    slide.shapes.add_picture(str(ASSETS / "structure.png"), Inches(0.45), Inches(1.75), width=Inches(12.4))
    for index, (value, label) in enumerate(
        (("15", "слайдов презентации"), ("8:20", "текст выступления"), ("20", "вопросов с ответами"))
    ):
        x = 0.75 + index * 4.05
        rect(slide, x, 5.95, 3.75, 0.9, SOFT, LINE)
        tx(slide, x + 0.26, 6.03, 1.4, 0.5, value, 24, True, ACCENT_DARK)
        tx(slide, x + 1.55, 6.18, 2.0, 0.4, label, 12.5, False, MUTED)
    notes(
        slide,
        "В репозитории отделены ядро, десктоп, тесты, документация и папка presentation. "
        "Такое разделение упрощает навигацию и проверку проекта.",
    )


def slide_10(prs):
    slide = new(prs)
    header(slide, 10, "10 / РЕАЛИЗАЦИЯ", "Как это работает", "Три шага: поиск, загрузка, история.")
    steps = [
        ("1", "Поиск", "Опрос включённых провайдеров, объединение результатов и дедупликация по названию и исполнителю."),
        ("2", "Загрузка", "Очередь с настраиваемым числом потоков, файл .part, до трёх повторов, отмена и теги."),
        ("3", "История", "Запись в SQLite по ключу provider:id, проверка дублей, путь и понятный статус ошибки."),
    ]
    for index, (num, title, text) in enumerate(steps):
        x = 0.75 + index * 4.05
        rect(slide, x, 1.85, 3.8, 2.35, WHITE, LINE)
        rect(slide, x + 0.25, 2.05, 0.5, 0.5, ACCENT, shape=MSO_SHAPE.OVAL)
        tx(slide, x + 0.25, 2.12, 0.5, 0.3, num, 15, True, WHITE, PP_ALIGN.CENTER)
        tx(slide, x + 0.9, 2.08, 2.6, 0.4, title, 18, True, INK)
        tx(slide, x + 0.25, 2.72, 3.3, 1.35, text, 12.5, False, MUTED, spacing=1.22)
    rect(slide, 0.75, 4.55, 11.85, 1.85, DARK, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tx(slide, 1.05, 4.75, 5.6, 0.3, "РЕФАКТОРИНГ ПОИСКА", 10, True, ACCENT)
    tx(slide, 1.05, 5.05, 5.1, 0.45, "91 → 44 строки", 26, True, WHITE)
    tx(slide, 1.05, 5.65, 5.0, 0.5, "Сложность снижена с 25 до 14", 13, False, RGBColor(0xD6, 0xDC, 0xEA))
    code = "_search_yandex()\n_search_soundcloud()\n_search_vk()"
    tx(slide, 7.05, 4.85, 5.2, 1.4, code, 15, False, RGBColor(0x9F, 0xE3, 0xD0), spacing=1.25, font="Consolas")
    notes(
        slide,
        "Поиск разбит на три метода по источникам. Это уменьшило функцию с 91 до 44 строк и снизило "
        "цикломатическую сложность с 25 до 14. Загрузка идёт через очередь, история хранится в SQLite.",
    )


def slide_11(prs):
    slide = new(prs)
    header(slide, 11, "11 / ТЕСТИРОВАНИЕ", "Тестирование", "233 основных и 15 десктопных тестов, Ruff без ошибок, CI на каждый push.")
    slide.shapes.add_picture(str(ASSETS / "testing.png"), Inches(0.85), Inches(1.75), width=Inches(11.65))
    tx(slide, 0.85, 6.62, 11.7, 0.3, "Покрытие ядра 57%, в файлах CI 89%. Локально тесты идут на Windows, CI на Ubuntu.", 12, False, MUTED)
    notes(
        slide,
        "Основной набор: 233 теста, десктоп: 15. Покрытие ядра 57 процентов, в файлах, которые входят в CI, "
        "89 процентов. Ruff не находит ошибок, сборка в GitHub Actions зелёная.",
    )


def slide_12(prs):
    slide = new(prs)
    header(slide, 12, "12 / ДЕМОНСТРАЦИЯ", "Приложение в работе", "Поиск, очередь загрузок и настройки в версии 1.0.0.")
    shots = [
        ("ui-search-results.png", "1. Поиск и выбор треков", "Результаты, источники и кнопка «Скачать выбранное»."),
        ("ui-downloads.png", "2. Очередь и статусы", "Прогресс, скорость, завершение и ошибки."),
        ("ui-settings.png", "3. Настройки", "Токены и папка сохраняются в desktop.json."),
    ]
    for index, (name, title, text) in enumerate(shots):
        x = 0.75 + index * 4.08
        frame = rect(slide, x, 1.9, 3.8, 2.45, WHITE, LINE)
        slide.shapes.add_picture(str(ASSETS / name), Inches(x + 0.1), Inches(2.0), width=Inches(3.6))
        tx(slide, x, 4.55, 3.8, 0.35, title, 14, True, INK)
        tx(slide, x, 4.95, 3.8, 0.8, text, 11.5, False, MUTED, spacing=1.18)
    rect(slide, 0.75, 6.0, 11.85, 0.65, INDIGO_SOFT, RGBColor(0xC9, 0xCF, 0xFF))
    tx(slide, 0.95, 6.16, 11.5, 0.3, "Резервный вариант: те же экраны в виде скриншотов и короткой записи экрана.", 11.5, False, ACCENT_DARK)
    notes(
        slide,
        "Показываю три экрана: поиск, загрузки и настройки. Если сеть подведёт, использую заранее "
        "подготовленные скриншоты и запись экрана.",
    )


def slide_13(prs):
    slide = new(prs)
    header(slide, 13, "13 / РЕЗУЛЬТАТЫ", "Достигнутые результаты", "Проект собран, проверен и опубликован.")
    kpis = [
        ("1.0.0", "релиз", "тег v1.0.0 и GitHub Release"),
        ("80+", "коммитов", "история разработки в main"),
        ("248", "тестов", "233 основных и 15 десктопных"),
        ("57%", "покрытие", "89% в файлах CI"),
    ]
    for index, (value, label, text) in enumerate(kpis):
        x = 0.75 + index * 3.02
        rect(slide, x, 1.85, 2.8, 1.95, SOFT, LINE)
        tx(slide, x + 0.25, 2.0, 2.3, 0.7, value, 34, True, ACCENT_DARK)
        tx(slide, x + 0.25, 2.75, 2.3, 0.3, label, 14, True, INK)
        tx(slide, x + 0.25, 3.15, 2.3, 0.5, text, 11, False, MUTED, spacing=1.1)
    rows = [
        ("GitHub Release", "опубликован"),
        ("GitHub Pages", "страница проекта"),
        ("Документация", "руководство, установка, ошибки"),
    ]
    for index, (title, text) in enumerate(rows):
        y = 4.35 + index * 0.7
        rect(slide, 0.75, y, 11.85, 0.55, WHITE, LINE)
        tx(slide, 0.98, y + 0.12, 3.0, 0.3, title, 12, True, INK)
        tx(slide, 4.3, y + 0.12, 7.9, 0.3, text, 12, False, MUTED)
    notes(
        slide,
        "Результат: версия 1.0.0, релиз и страница проекта на GitHub Pages, полный комплект документации. "
        "В основном наборе 233 теста, в десктопном 15.",
    )


def slide_14(prs):
    slide = new(prs)
    header(slide, 14, "14 / РАЗВИТИЕ", "Перспективы развития", "Развиваем продукт в рамках тех же ограничений.")
    items = [
        ("Новые источники", "Подключение через тот же интерфейс провайдера без изменений ядра."),
        ("Экспорт и резервные копии", "Сохранение плейлистов и восстановление библиотеки."),
        ("Портативная сборка", "Запуск без установки Python на Windows."),
        ("Доступность и локализация", "Клавиатурная навигация, контраст и английский интерфейс."),
    ]
    for index, (title, text) in enumerate(items):
        x = 0.75 + index * 3.02
        rect(slide, x, 1.9, 2.8, 3.55, WHITE, LINE)
        tx(slide, x + 0.24, 2.12, 0.55, 0.3, f"0{index + 1}", 12, True, ACCENT)
        tx(slide, x + 0.24, 2.55, 2.3, 0.8, title, 16, True, INK, spacing=1.1)
        tx(slide, x + 0.24, 3.45, 2.3, 1.7, text, 12, False, MUTED, spacing=1.2)
    rect(slide, 0.75, 5.75, 11.85, 0.75, RED_SOFT, RGBColor(0xF3, 0xC7, 0xC6))
    tx(slide, 0.98, 5.95, 11.4, 0.35, "Вне рамок проекта: стриминг, обход DRM и доступ к платным подпискам.", 12, True, RGBColor(0xA3, 0x3A, 0x36))
    notes(
        slide,
        "Дальше: новые источники, экспорт плейлистов, портативная сборка и доступность. Стриминг и обход "
        "DRM остаются вне рамок по требованиям и по закону.",
    )


def slide_15(prs):
    slide = new(prs)
    rect(slide, 0, 0, SW, SH, DARK, shape=MSO_SHAPE.RECTANGLE)
    rect(slide, 0, 0, 0.12, SH, ACCENT, shape=MSO_SHAPE.RECTANGLE)
    tx(slide, 0.85, 1.0, 6.0, 0.3, "ЗАКЛЮЧЕНИЕ", 11, True, ACCENT)
    tx(slide, 0.8, 1.45, 8.2, 1.2, "Из разрозненных сервисов\nв одну библиотеку", 38, True, WHITE, spacing=1.12)
    tx(
        slide,
        0.85,
        3.05,
        6.2,
        1.5,
        "muza объединяет поиск, загрузку, теги и историю. Продукт не обходит DRM, "
        "не запрашивает пароль и работает с доступными файлами.",
        16,
        False,
        RGBColor(0xD6, 0xDC, 0xEA),
        spacing=1.32,
    )
    stats = [("1.0.0", "версия"), ("8", "источников"), ("248", "тестов")]
    for index, (value, label) in enumerate(stats):
        x = 0.85 + index * 2.0
        tx(slide, x, 5.05, 1.6, 0.5, value, 24, True, WHITE)
        tx(slide, x, 5.5, 1.6, 0.3, label, 11, False, RGBColor(0xA9, 0xB2, 0xC6))
    tx(slide, 0.85, 6.55, 5.4, 0.3, "Спасибо за внимание. Готов ответить на вопросы.", 12, True, TEAL)
    tx(slide, 7.3, 5.95, 5.2, 0.3, "github.com/shichirjgahama/muza", 11, False, RGBColor(0xA9, 0xB2, 0xC6), PP_ALIGN.RIGHT)
    tx(slide, 7.3, 6.3, 5.2, 0.3, "shichirjgahama.github.io/muza", 11, False, RGBColor(0xA9, 0xB2, 0xC6), PP_ALIGN.RIGHT)
    tx(slide, 7.3, 6.65, 5.2, 0.3, "09.12.2026", 11, False, RGBColor(0xA9, 0xB2, 0xC6), PP_ALIGN.RIGHT)
    notes(
        slide,
        "Итог: muza объединяет разрозненные сервисы в один рабочий процесс. Спасибо за внимание, "
        "готов ответить на вопросы комиссии.",
    )


def main() -> None:
    prepare_assets()
    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)
    for builder in (
        slide_1,
        slide_2,
        slide_3,
        slide_4,
        slide_5,
        slide_6,
        slide_7,
        slide_8,
        slide_9,
        slide_10,
        slide_11,
        slide_12,
        slide_13,
        slide_14,
        slide_15,
    ):
        builder(prs)
    target = OUT / "Project_Presentation.pptx"
    prs.save(target)
    print(f"{target}: slides={len(prs.slides)}")


if __name__ == "__main__":
    main()
