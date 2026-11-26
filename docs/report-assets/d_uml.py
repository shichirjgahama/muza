from __future__ import annotations

from pathlib import Path

from diaglib import ACCENT, GRAY, INK, LIGHT, PALE, WHITE, Canvas

OUT = Path(r"C:\Users\sound\muza\docs\report-assets\diagrams")
OUT.mkdir(parents=True, exist_ok=True)


def use_case() -> Path:
    c = Canvas(2150, 1560)
    c.title("Диаграмма вариантов использования системы muza")

    bx, by, bw, bh = 430, 110, 1400, 1380
    c.d.rectangle((bx, by, bx + bw, by + bh), outline=INK, width=3)
    c.text(bx + 22, by + 14, "Система muza", size=28, bold=True)

    cases = {
        (1, 1): "UC-01 Поиск треков",
        (1, 2): "UC-02 Просмотр результатов",
        (1, 3): "UC-06 Открытие ссылки VK",
        (2, 1): "UC-04 Скачивание трека",
        (2, 2): "UC-05 Выбор источников",
        (2, 3): "UC-07 Плейлист VK",
        (3, 1): "UC-03 Воспроизведение трека",
        (3, 2): "UC-15 Текст песни",
        (3, 3): "UC-08 Проверка токена VK",
        (4, 1): "UC-10 История загрузок",
        (4, 2): "UC-11 Скачанные файлы",
        (4, 3): "UC-09 Моя музыка VK",
        (5, 1): "UC-13 Плейлисты",
        (5, 2): "UC-12 Открыть папку загрузок",
        (5, 3): "UC-16 Настройка источников",
        (6, 1): "UC-18 Статистика",
        (6, 2): "UC-14 Артисты и альбомы",
        (6, 3): "UC-17 Добавление провайдера",
    }
    cols = [720, 1130, 1540]
    rows = [250, 470, 690, 910, 1130, 1350]
    centers: dict[tuple[int, int], tuple[int, int]] = {}
    for (row, col), label in cases.items():
        cx, cy = cols[col - 1], rows[row - 1]
        c.ellipse(cx, cy, 160, 74, label, size=23)
        centers[(row, col)] = (cx, cy)

    def edge(row: int, col: int, side: str) -> tuple[int, int]:
        x, y = centers[(row, col)]
        if side == "l":
            return x - 160, y
        if side == "r":
            return x + 160, y
        if side == "t":
            return x, y - 74
        return x, y + 74

    def toward(row: int, col: int, tx: int, ty: int) -> tuple[int, int]:

        cx, cy = centers[(row, col)]
        dx, dy = tx - cx, ty - cy
        t = 1.0 / (((dx / 160) ** 2 + (dy / 74) ** 2) ** 0.5)
        return int(cx + t * dx), int(cy + t * dy)

    c.actor(170, 250, "Гость", size=24)
    c.actor(170, 820, "Слушатель", size=24)
    c.actor(1980, 330, "Владелец VK", size=24)
    c.actor(1980, 1150, "Разработчик", size=24)

    c.d.line((170, 806, 170, 430), fill=INK, width=2)
    c.d.polygon([(170, 410), (158, 432), (182, 432)], fill=WHITE, outline=INK, width=2)

    c.arrow([(205, 270), edge(1, 1, "l")], color=GRAY, width=2, head=0)
    for row in (2, 3, 4, 5, 6):
        c.arrow([(205, 840), edge(row, 1, "l")], color=GRAY, width=2, head=0)
    for row in (1, 2, 4):
        c.arrow([(1945, 350), edge(row, 3, "r")], color=GRAY, width=2, head=0)
    c.arrow([(1945, 1170), edge(5, 3, "r")], color=GRAY, width=2, head=0)

    c.arrow([edge(1, 1, "r"), edge(1, 2, "l")], label="include", color=ACCENT, dashed=True,
            label_at=(925, 212))
    c.arrow([(720, 324), (720, 360), (1130, 360), (1130, 396)],
            label="include", color=ACCENT, dashed=True, label_at=(925, 332))
    c.arrow([edge(4, 1, "r"), edge(4, 2, "l")], label="include", color=ACCENT, dashed=True,
            label_at=(925, 872))
    c.arrow([(720, 1204), (720, 1240), (1130, 1240), (1130, 1276)],
            label="include", color=ACCENT, dashed=True, label_at=(925, 1212))
    c.arrow([(1700, 250), (1780, 250), (1780, 690), (1700, 690)],
            label="include", color=ACCENT, dashed=True, label_at=(1745, 470))
    c.arrow([edge(2, 3, "b"), edge(3, 3, "t")], label="include", color=ACCENT, dashed=True,
            label_at=(1595, 580))
    c.arrow([edge(4, 3, "t"), edge(3, 3, "b")], label="include", color=ACCENT, dashed=True,
            label_at=(1595, 800))

    c.arrow([edge(3, 1, "r"), edge(3, 2, "l")], label="extend", color=ACCENT, dashed=True,
            label_at=(925, 650))
    c.arrow([edge(5, 2, "t"), edge(4, 2, "b")], label="extend", color=ACCENT, dashed=True,
            label_at=(1185, 1020))
    c.arrow([edge(6, 3, "t"), edge(5, 3, "b")], label="extend", color=ACCENT, dashed=True,
            label_at=(1595, 1240))

    return c.save(OUT / "usecase.png")


def uml_class(c: Canvas, x, y, w, name, stereotype=None, attrs=(), ops=(), size=21):
    pad = 12
    head = 52 if stereotype else 44
    line_h = int(size * 1.32)
    attr_h = max(1, len(attrs)) * line_h + 16 if attrs else 8
    op_h = max(1, len(ops)) * line_h + 16 if ops else 8
    h = head + attr_h + op_h
    c.d.rectangle((x, y, x + w, y + h), fill=WHITE, outline=INK, width=3)
    c.d.rectangle((x, y, x + w, y + head), fill=PALE, outline=INK, width=3)
    if stereotype:
        c.text(x + w // 2, y + 9, stereotype, size=size - 4, fill=GRAY, anchor="ma")
        c.text(x + w // 2, y + 30, name, size=size + 2, bold=True, anchor="ma")
    else:
        c.text(x + w // 2, y + head // 2, name, size=size + 2, bold=True, anchor="mm")
    top = y + head
    c.d.line((x, top + attr_h, x + w, top + attr_h), fill=INK, width=2)
    for i, line in enumerate(attrs):
        c.text(x + pad, top + 8 + i * line_h, line, size=size, anchor="la")
    for i, line in enumerate(ops):
        c.text(x + pad, top + attr_h + 8 + i * line_h, line, size=size, anchor="la")
    return (x, y, w, h)


def class_diagram() -> Path:
    c = Canvas(2400, 1400)
    c.title("Диаграмма классов системы muza")

    c.ellipse(260, 470, 190, 74, "«interface»\nProvider", size=21, fill=PALE)

    names = [
        "DeezerProvider",
        "VKProvider",
        "YouTubeProvider",
        "JamendoProvider",
        "ArchiveProvider",
        "AudiusProvider",
    ]
    subs = []
    for i, name in enumerate(names):
        y = 580 + i * 82
        c.box(60, y, 400, 64, name, size=22, fill=WHITE)
        subs.append((60, y, 400, 64))

    c.d.polygon([(260, 544), (248, 566), (272, 566)], fill=WHITE, outline=INK, width=2)
    c.d.line((260, 566, 490, 566), fill=INK, width=2)
    c.d.line((490, 566, 490, 1022), fill=INK, width=2)
    for (x, y, w, h) in subs:
        c.d.line((490, y + h // 2, x + w, y + h // 2), fill=INK, width=2)

    c.box(60, 120, 400, 170, ["- _providers: dict", "+ register(p)", "+ get(name)", "+ search_all(q)"], size=21,
          title="Registry", fill=WHITE)
    c.arrow([(260, 290), (260, 396)], label="0..*", color=ACCENT, dashed=True, label_at=(305, 340))

    c.box(620, 120, 460, 260, [
        "- provider, provider_id: str",
        "- title, artist, album: str",
        "- duration: int",
        "- stream_url, cover_url: str",
        "+ key(): str",
        "+ to_dict(): dict",
    ], size=21, title="Track", fill=WHITE)

    c.box(620, 420, 460, 250, [
        "- id: str",
        "- track: Track",
        "- status: str",
        "- attempts: int",
        "- path: Path",
        "+ run(): None",
        "+ cancel(): None",
    ], size=21, title="DownloadJob", fill=WHITE)
    c.arrow([(850, 380), (850, 420)], color=ACCENT, width=2)

    c.box(620, 710, 420, 210, [
        "- id: str",
        "- title: str",
        "- owner_id: int",
        "- tracks: list[Track]",
        "+ to_dict(): dict",
    ], size=21, title="Playlist", fill=WHITE)
    c.arrow([(620, 815), (560, 815), (560, 300), (620, 300)], color=ACCENT, width=2, head=14,
            label="*", label_at=(560, 560))

    c.box(620, 960, 420, 190, [
        "- items: list[Track]",
        "- current: int",
        "+ next(): Track",
        "+ prev(): Track",
    ], size=21, title="Queue", fill=WHITE)
    c.arrow([(830, 920), (830, 960)], color=ACCENT, width=2)

    c.box(1200, 120, 440, 260, [
        "- threads: int = 3",
        "- retries: int = 3",
        "+ download(job): Path",
        "- _retry(fn)",
        "- _part(path)",
    ], size=21, title="Downloader", fill=WHITE)
    c.arrow([(1200, 300), (1080, 545)], color=ACCENT, width=2)

    c.box(1200, 420, 420, 170, [
        "+ write(track, path)",
        "+ embed_cover(path)",
    ], size=21, title="TagWriter", fill=WHITE)
    c.arrow([(1420, 380), (1420, 420)], color=ACCENT, width=2, label="после загрузки", label_at=(1470, 400))

    c.box(1200, 630, 420, 190, [
        "+ load(url)",
        "+ segments()",
        "+ decrypt(key)",
    ], size=21, title="HlsClient", fill=WHITE)
    c.arrow([(1640, 250), (1660, 250), (1660, 725), (1620, 725)], color=ACCENT, width=2)

    c.box(1200, 860, 420, 200, [
        "- db_path: Path",
        "+ add(record)",
        "+ has(key): bool",
        "+ recent(n): list",
    ], size=21, title="History", fill=WHITE)
    c.arrow([(1640, 300), (1700, 300), (1700, 960), (1620, 960)], color=ACCENT, width=2,
            label="пишет", label_at=(1700, 880))

    c.box(1200, 1100, 420, 200, [
        "- provider, provider_id: str",
        "- path: str",
        "- status: str",
        "- created_at: str",
    ], size=21, title="HistoryRecord", fill=WHITE)
    c.arrow([(1420, 1060), (1420, 1100)], color=ACCENT, width=2, head=0)
    c.text(1432, 1068, "*", size=26, bold=True)

    c.box(1800, 120, 480, 220, [
        "- enabled: dict[str, bool]",
        "- tokens: dict[str, str]",
        "+ load() / save()",
        "+ is_enabled(name): bool",
    ], size=21, title="SourceSettings", fill=WHITE)

    c.box(1800, 380, 480, 210, [
        "- kind: str",
        "- owner_id, audio_id: int",
        "- access_key: str",
        "+ parse(url): VKRef",
    ], size=21, title="VKLink", fill=WHITE)
    c.arrow([(1800, 480), (1760, 480), (1760, 100), (1000, 100), (1000, 120)],
            color=ACCENT, width=2, dashed=True, head=14,
            label="создаёт", label_at=(1400, 100))

    c.box(1800, 630, 480, 180, [
        "- env: dict",
        "+ get(key, default)",
        "+ download_dir: Path",
    ], size=21, title="Config", fill=WHITE)

    c.arrow([(460, 200), (620, 200)], color=ACCENT, width=2, dashed=True,
            label="возвращает", label_at=(540, 165))

    return c.save(OUT / "class.png")


def component_diagram() -> Path:
    c = Canvas(2400, 1260)
    c.title("Диаграмма компонентов системы muza")

    def comp(x, y, w, h, name, lines=(), size=21):
        c.d.rectangle((x, y, x + w, y + h), fill=WHITE, outline=INK, width=3)
        c.d.rectangle((x + w - 74, y + 16, x + w - 30, y + 46), fill=WHITE, outline=INK, width=2)
        c.d.rectangle((x + w - 58, y + 10, x + w - 14, y + 40), fill=WHITE, outline=INK, width=2)
        c.text(x + 16, y + 12, "«component»", size=size - 6, fill=GRAY)
        c.text(x + 16, y + 40, name, size=size + 1, bold=True)
        if lines:
            c.multiline(x + w // 2, y + h - 34, lines, size=size - 2)

    comp(60, 120, 440, 130, "CLI", ["argparse, rich"])
    comp(560, 120, 440, 130, "Веб-панель", ["FastAPI, HTML, JS"])
    comp(1060, 120, 460, 130, "Десктопный плеер", ["PySide6, Qt Multimedia"])

    comp(60, 330, 400, 130, "Config", [".env, пути"])
    comp(560, 330, 460, 150, "SearchService", ["поиск, слияние, лимиты"])
    comp(1080, 330, 420, 130, "Models", ["Track, Playlist"])

    comp(60, 560, 400, 150, "Registry", ["реестр провайдеров"])
    c.d.rectangle((560, 540, 2300, 810), outline=GRAY, width=2, fill="#FBFCFE")
    c.text(580, 552, "«package» Провайдеры", size=21, bold=True, fill=GRAY)
    prov = ["Deezer", "VK", "YouTube", "Jamendo", "Archive.org", "Audius"]
    for i, name in enumerate(prov):
        x = 590 + (i % 3) * 440
        y = 610 + (i // 3) * 110
        c.box(x, y, 380, 80, name, size=22, fill=WHITE, radius=6)
        c.text(x + 14, y + 10, "«component»", size=15, fill=GRAY)

    comp(60, 900, 420, 150, "Downloader", ["потоки, повторы, .part"])
    comp(540, 900, 380, 150, "HlsClient", ["m3u8, AES-128"])
    comp(980, 900, 380, 150, "TagWriter", ["ID3, FLAC, M4A"])
    comp(1420, 900, 420, 150, "HistoryStore", ["SQLite"])
    comp(1900, 900, 420, 150, "FileStore", ["папка загрузок"])

    c.arrow([(280, 250), (620, 330)], label="IUI", color=ACCENT, width=2, label_at=(450, 285))
    c.arrow([(780, 250), (780, 330)], color=ACCENT, width=2)
    c.arrow([(1280, 250), (960, 330)], color=ACCENT, width=2)
    c.arrow([(560, 420), (500, 420), (500, 635), (460, 635)], color=ACCENT, width=2,
            label="IRegistry", label_at=(500, 520))
    c.arrow([(460, 700), (560, 700)], color=ACCENT, width=2, label="IProvider", label_at=(510, 740))
    c.arrow([(700, 480), (700, 500), (520, 500), (520, 1010), (480, 1010)], color=ACCENT, width=2,
            label="IDownload", label_at=(520, 850))
    c.arrow([(400, 1050), (400, 1080), (730, 1080), (730, 1050)], color=ACCENT, width=2)
    c.arrow([(300, 900), (300, 860), (1170, 860), (1170, 900)], color=ACCENT, width=2,
            label="теги", label_at=(900, 860))
    c.arrow([(1360, 975), (1420, 975)], color=ACCENT, width=2)
    c.arrow([(300, 1050), (300, 1110), (2110, 1110), (2110, 1050)], color=ACCENT, width=2,
            label="IStorage", label_at=(1200, 1110))

    return c.save(OUT / "component.png")


def deployment() -> Path:
    c = Canvas(2400, 1080)
    c.title("Диаграмма развёртывания системы muza")

    def node(x, y, w, h, stereo, name):
        c.d.rectangle((x, y, x + w, y + h), outline=INK, width=3, fill="#FBFCFE")
        c.d.rectangle((x, y, x + w, y + 62), fill=PALE, outline=INK, width=3)
        c.text(x + 18, y + 8, stereo, size=19, fill=GRAY)
        c.text(x + 18, y + 30, name, size=24, bold=True)

    node(70, 150, 900, 860, "«device»", "Компьютер пользователя")
    node(1090, 150, 560, 860, "«device»", "Локальный сервер 127.0.0.1")
    node(1780, 150, 560, 720, "«cloud»", "Внешние сервисы")

    c.box(130, 300, 360, 120, ["браузер"], size=23, title="Веб-панель", fill=WHITE)
    c.box(560, 300, 360, 130, ["PySide6, Qt"], size=23, title="Плеер muza", fill=WHITE)
    c.box(130, 520, 360, 120, ["%USERPROFILE%"], size=21, title="Папка загрузок", fill=WHITE)
    c.box(560, 520, 360, 120, ["~/.muza/muza.db"], size=21, title="SQLite", fill=WHITE)
    c.box(130, 730, 360, 120, ["%TEMP%"], size=21, title="Кэш и .part", fill=WHITE)
    c.box(560, 730, 360, 120, ["profile.json"], size=21, title="Настройки", fill=WHITE)

    c.box(1150, 250, 440, 130, ["uvicorn", "FastAPI"], size=22, title="Веб-сервер", fill=WHITE)
    c.box(1150, 440, 440, 170, ["реестр, поиск,", "загрузчик, теги"], size=22, title="Ядро muza", fill=WHITE)
    c.box(1150, 660, 440, 130, ["6 модулей"], size=22, title="Провайдеры", fill=WHITE)
    c.box(1150, 840, 440, 130, ["SQLite, файлы"], size=22, title="Хранилище", fill=WHITE)

    ext = ["Deezer API", "VK API", "YouTube (yt-dlp)", "Jamendo API", "Archive.org", "Audius API"]
    for i, name in enumerate(ext):
        c.box(1820, 240 + i * 100, 480, 78, name, size=21, fill=WHITE, radius=6)

    c.arrow([(310, 300), (310, 270), (1370, 270), (1370, 250)],
            label="HTTP, localhost:8000", color=ACCENT, width=2, label_at=(720, 270))
    c.arrow([(740, 430), (740, 450), (1150, 500)], label="Python API", color=ACCENT, width=2, label_at=(900, 470))
    c.arrow([(1590, 520), (1780, 520)], label="HTTPS", color=ACCENT, width=2, label_at=(1680, 490))
    c.arrow([(1590, 720), (1700, 720), (1700, 780), (1780, 780)], color=ACCENT, width=2,
            label="REST", label_at=(1700, 745))
    c.arrow([(1370, 610), (1370, 660)], color=ACCENT, width=2)
    c.arrow([(1150, 900), (520, 900), (520, 600), (560, 600)], label="файлы и история", color=ACCENT, width=2,
            label_at=(830, 900))
    c.arrow([(1150, 470), (1080, 470), (1080, 580), (920, 580)], color=ACCENT, width=2,
            label="SQLite", label_at=(1035, 545))

    return c.save(OUT / "deployment.png")


def activity() -> Path:
    c = Canvas(2400, 1820)
    c.title("Диаграмма деятельности: поиск и скачивание трека")

    c.band(60, 110, 560, 1660, "Пользователь")
    c.band(700, 110, 860, 1660, "Система")
    c.band(1640, 110, 700, 1660, "Загрузчик")

    def act(x, y, w, text, h=92):
        c.box(x, y, w, h, text, size=22, fill=WHITE, radius=18)
        return (x, y, w, h)

    act(100, 240, 470, "Ввести поисковый запрос")
    act(100, 400, 470, "Отметить источники")
    act(100, 900, 470, "Просмотреть результаты")
    act(100, 1060, 470, "Выбрать треки")
    act(100, 1220, 470, "Нажать «Скачать»")

    act(740, 240, 780, "Прочитать настройки источников")
    act(740, 400, 780, "Опрос включённых провайдеров (параллельно)")
    act(740, 700, 780, "Объединить, убрать дубли, отсортировать")
    act(740, 900, 780, "Показать таблицу результатов")
    act(740, 1060, 780, "Проверить историю по ключу provider:id")
    act(740, 1450, 780, "Создать задачу загрузки")

    c.diamond(1120, 570, 340, 150, "Источник\nдоступен?", size=21)
    c.diamond(1120, 1250, 340, 150, "Уже\nскачан?", size=21)

    act(1700, 1220, 600, "Скачать поток (HTTP или HLS)")
    act(1700, 1400, 600, "Записать теги и обложку")
    act(1700, 1580, 600, "Сохранить запись в истории")

    c.d.ellipse((285, 175, 355, 245), fill=INK, outline=INK)
    c.arrow([(320, 245), (320, 240)], head=0)

    c.arrow([(335, 332), (335, 400)])
    c.arrow([(335, 492), (335, 540), (700, 540), (700, 446), (740, 446)],
            label="запрос и источники", label_at=(520, 540))
    c.arrow([(740, 946), (570, 946)], label="треки", color=ACCENT, width=2, label_at=(655, 910))
    c.arrow([(335, 992), (335, 1060)])
    c.arrow([(335, 1152), (335, 1220)])
    c.arrow([(335, 1312), (335, 1360), (700, 1360), (700, 1120), (740, 1120)],
            label="выбранные треки", label_at=(520, 1360))

    c.arrow([(1130, 332), (1130, 400)])
    c.arrow([(1120, 492), (1120, 570)], width=2)
    c.arrow([(950, 570), (740, 570), (740, 700)], label="да", label_at=(830, 540))
    c.arrow([(1290, 570), (1560, 570), (1560, 446), (1520, 446)],
            label="нет", color=ACCENT, width=2, label_at=(1340, 500))
    c.text(1430, 620, "пропустить источник", size=19, fill=ACCENT)
    c.arrow([(1130, 792), (1130, 900)])
    c.arrow([(1130, 992), (1130, 1060)])
    c.arrow([(1130, 1152), (1130, 1175)])
    c.arrow([(1130, 1325), (1130, 1450)], label="нет", label_at=(1170, 1390))
    c.arrow([(1290, 1250), (1600, 1250)], label="да, уже скачан", color=ACCENT, width=2, label_at=(1450, 1215))
    c.d.line((1600, 1250, 1600, 1725), fill=ACCENT, width=2)
    c.arrow([(1600, 1725), (1950, 1725)], color=ACCENT, width=2)
    c.arrow([(1520, 1496), (1640, 1496), (1640, 1266), (1700, 1266)],
            label="задача", color=ACCENT, width=2, label_at=(1560, 1420))
    c.arrow([(2000, 1312), (2000, 1400)])
    c.arrow([(2000, 1492), (2000, 1580)])
    c.d.ellipse((1950, 1690, 2050, 1760), outline=INK, width=3, fill=WHITE)
    c.d.ellipse((1975, 1715, 2025, 1745), fill=INK, outline=INK)
    c.arrow([(2000, 1672), (2000, 1690)])

    return c.save(OUT / "activity.png")


def state_diagram() -> Path:
    c = Canvas(2200, 1250)
    c.title("Диаграмма состояний задачи загрузки (DownloadJob)")

    def state(x, y, w, text, h=120, size=23):
        c.box(x, y, w, h, text, size=size, fill=WHITE, radius=26)
        return (x, y, w, h)

    c.d.ellipse((200, 175, 260, 235), fill=INK, outline=INK)
    state(300, 155, 420, "Ожидает\n(в очереди)")
    state(300, 400, 420, "Загрузка\nentry / HTTP GET", 140)
    state(300, 680, 420, "Тегирование\nentry / запись ID3", 140)
    state(300, 960, 420, "Готово")
    state(1100, 400, 360, ["Повтор", "attempts = attempts + 1"], 130, size=21)
    state(1100, 680, 360, "Ошибка\nattempts = 3", 130)
    state(1100, 960, 360, "Отменена")

    c.d.ellipse((800, 985, 860, 1045), outline=INK, width=3, fill=WHITE)
    c.d.ellipse((822, 1007, 838, 1023), fill=INK, outline=INK)

    c.arrow([(260, 205), (300, 205)])
    c.arrow([(510, 275), (510, 400)], label="есть свободный поток", label_at=(510, 335))
    c.arrow([(510, 540), (510, 680)], label="поток получен", label_at=(510, 610))
    c.arrow([(510, 820), (510, 960)], label="теги записаны", label_at=(510, 890))
    c.arrow([(720, 1020), (800, 1020)])
    c.arrow([(720, 470), (1100, 470)], label="ошибка, attempts < 3", label_at=(910, 435))
    c.arrow([(1100, 500), (720, 500)], label="повтор", label_at=(910, 535))
    c.arrow([(720, 520), (1100, 745)], label="ошибка, attempts = 3", color=ACCENT, width=2, label_at=(900, 620))
    c.arrow([(720, 750), (900, 750), (900, 1020), (1100, 1020)],
            label="отмена", color=GRAY, width=2, label_at=(900, 880))
    c.arrow([(1460, 745), (1520, 745), (1520, 1160), (180, 1160), (180, 260), (300, 260)],
            label="повтор вручную", color=ACCENT, width=2, label_at=(700, 1160))
    c.text(980, 1090, "отмена на шаге загрузки или тегирования", size=19, fill=GRAY)

    return c.save(OUT / "state.png")


def communication() -> Path:
    c = Canvas(2400, 1000)
    c.title("Диаграмма кооперации: поиск трека")

    def obj(x, y, w, name, cls):
        c.d.rectangle((x, y, x + w, y + 90), fill=WHITE, outline=INK, width=3)
        c.text(x + w // 2, y + 8, name, size=22, bold=True, anchor="ma")
        c.text(x + w // 2, y + 52, cls, size=20, fill=GRAY, anchor="ma")

    obj(100, 250, 320, "слушатель", ":Listener")
    obj(520, 250, 340, "страница поиска", ":SearchPage")
    obj(960, 250, 360, "сервис поиска", ":SearchService")
    obj(1420, 250, 340, "реестр", ":Registry")
    obj(1820, 250, 380, "провайдер", ":DeezerProvider")
    obj(1420, 700, 340, "история", ":History")
    obj(960, 700, 360, "загрузчик", ":Downloader")
    obj(1820, 700, 380, "провайдер VK", ":VKProvider")

    c.arrow([(420, 295), (520, 295)], label="1: search(query)", label_at=(470, 255))
    c.arrow([(860, 295), (960, 295)], label="2: search()", label_at=(910, 255))
    c.arrow([(1320, 295), (1420, 295)], label="3: enabled()", label_at=(1370, 255))
    c.arrow([(1140, 250), (1140, 180), (2010, 180), (2010, 250)], label="4: search(query)", label_at=(1575, 180))
    c.arrow([(2010, 340), (2010, 430), (1140, 430), (1140, 340)], label="5: tracks", label_at=(1575, 430))
    c.arrow([(1140, 340), (1140, 470), (1590, 470), (1590, 700)], label="6: has(key)", label_at=(1400, 470))
    c.arrow([(960, 340), (960, 500), (690, 500), (690, 340)], label="7: results", label_at=(825, 500))
    c.arrow([(520, 340), (520, 430), (260, 430), (260, 340)], label="8: показать", label_at=(390, 430))
    c.arrow([(560, 340), (560, 620), (1000, 620), (1000, 700)],
            label="9: download(track)", label_at=(780, 620))
    c.arrow([(1320, 745), (1420, 745)], label="10: add(record)", label_at=(1370, 705))
    c.arrow([(1140, 790), (1140, 860), (2010, 860), (2010, 790)], label="11: download(url)", label_at=(1575, 860))

    return c.save(OUT / "communication.png")


def main() -> None:
    for fn in (use_case, class_diagram, component_diagram, deployment, activity, state_diagram, communication):
        print(fn())


if __name__ == "__main__":
    main()
