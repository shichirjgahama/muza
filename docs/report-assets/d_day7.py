from __future__ import annotations

from pathlib import Path

from diaglib import ACCENT, GRAY, INK, LIGHT, PALE, WHITE, Canvas

OUT = Path(__file__).resolve().parent / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)


def exceptions() -> Path:
    c = Canvas(2000, 1080)
    c.title("Диаграмма классов: иерархия собственных исключений muza")
    c.text(
        1000,
        92,
        "Каждый класс задаёт категорию проблемы и сообщение пользователю",
        size=25,
        fill=GRAY,
        anchor="ma",
    )

    c.box(
        760,
        140,
        480,
        120,
        "MuzaError\nmessage, detail, user_text()",
        size=26,
        fill=PALE,
        bold=True,
    )

    children = [
        (120, "ValidationError\nневерные входные данные"),
        (480, "NotFoundError\nобъект не найден"),
        (840, "AccessError\nнедостаточно прав"),
        (1200, "StorageError\nфайлы и база данных"),
        (1560, "ProviderError\nисточник музыки"),
    ]
    for x, label in children:
        c.box(x, 560, 360, 190, label, size=24, fill=LIGHT)
        c.arrow(
            [(x + 180, 560), (x + 180, 430), (1000, 430), (1000, 260)],
            color=ACCENT,
            width=3,
            head=18,
        )

    c.box(
        110,
        840,
        1780,
        160,
        [
            "Использование: raise ValidationError(...) в CLI, web, desktop и downloader;",
            "техническая деталь пишется в detail и попадает в application.log,",
            "а не в ответ пользователю.",
        ],
        size=24,
        fill=WHITE,
        align="left",
    )

    path = OUT / "class-exceptions-day7.png"
    c.img.save(path)
    print(path)
    return path


def validation() -> Path:
    c = Canvas(1850, 1420)
    c.title("Диаграмма деятельности: валидация и обработка исключений")
    steps = [
        (925, 170, "Пользователь отправил данные"),
        (925, 320, "Проверка обязательных полей"),
        (925, 470, "Проверка типов"),
        (925, 620, "Проверка длины и диапазона"),
        (925, 770, "Проверка формата"),
        (925, 920, "Проверка уникальности и бизнес-правил"),
    ]
    for _x, y, label in steps:
        c.box(625, y, 600, 100, label, size=25, fill=LIGHT)
        if y > 170:
            c.arrow([(925, y - 50), (925, y)], color=ACCENT)

    c.diamond(925, 1100, 340, 150, "Ошибка?", size=25)
    c.arrow([(925, 1020), (925, 1025)], color=ACCENT)

    c.box(160, 1270, 680, 120, "raise ValidationError\nзапись WARNING в журнал", size=24, fill=PALE)
    c.arrow([(755, 1100), (500, 1100), (500, 1270)], color=ACCENT, label="да", label_at=(620, 1080))

    c.box(1010, 1270, 680, 120, "Обработка данных\nрезультат в журнале INFO", size=24, fill=PALE)
    c.arrow(
        [(1090, 1100), (1350, 1100), (1350, 1270)],
        color=ACCENT,
        label="нет",
        label_at=(1220, 1080),
    )

    path = OUT / "activity-validation-day7.png"
    c.img.save(path)
    print(path)
    return path


def components() -> Path:
    c = Canvas(1950, 1150)
    c.title("Диаграмма компонентов muza после дня 7")

    c.box(80, 150, 500, 160, "Интерфейсы\nCLI, web, desktop", size=27, fill=PALE)
    c.box(80, 400, 500, 160, "Ядро\ncore/provider.py, core/models.py", size=25, fill=LIGHT)
    c.box(80, 650, 500, 160, "Ошибки и валидация\nerrors.py, validation.py", size=25, fill=PALE)
    c.box(80, 900, 500, 160, "Журнал\nlogging_setup.py", size=25, fill=LIGHT)

    c.box(760, 150, 500, 160, "Источники\nproviders/*", size=25, fill=LIGHT)
    c.box(760, 400, 500, 160, "Загрузчик\ndownloader.py", size=25, fill=LIGHT)
    c.box(760, 650, 500, 160, "Аудио\naudio/hls.py, mp4.py, tags.py", size=25, fill=LIGHT)
    c.box(760, 900, 500, 160, "Хранилище\nstorage/db.py (SQLite)", size=25, fill=LIGHT)

    c.box(
        1450,
        400,
        420,
        420,
        "Поток данных\n\nTrack\nDownloadResult\nMuzaError\nJournal",
        size=25,
        fill=WHITE,
    )

    for y in (230, 480, 730, 980):
        c.arrow([(580, y), (760, y)], color=ACCENT)
    c.arrow([(1260, 230), (1450, 520)], color=ACCENT)
    c.arrow([(1260, 480), (1450, 560)], color=ACCENT)
    c.arrow([(1260, 730), (1450, 640)], color=ACCENT)
    c.arrow([(1260, 980), (1450, 720)], color=ACCENT)
    c.arrow([(330, 310), (330, 400)], color=GRAY)
    c.arrow([(330, 560), (330, 650)], color=GRAY)
    c.arrow([(330, 810), (330, 900)], color=GRAY)

    path = OUT / "component-day7.png"
    c.img.save(path)
    print(path)
    return path


if __name__ == "__main__":
    exceptions()
    validation()
    components()
