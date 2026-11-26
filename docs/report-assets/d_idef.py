from __future__ import annotations

from pathlib import Path

from diaglib import ACCENT, GRAY, INK, LIGHT, PALE, WHITE, Canvas

OUT = Path(r"C:\Users\sound\muza\docs\report-assets\diagrams")
OUT.mkdir(parents=True, exist_ok=True)


def process(c: Canvas, cx, cy, num, name, rx=180, ry=92, size=23):
    c.d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=LIGHT, outline=INK, width=3)
    lines = c.wrap(name, size, int(rx * 1.55))
    c.text(cx, cy - 28, num, size=size + 2, bold=True, anchor="ma")
    c.multiline(cx, cy + 22, lines, size=size, spacing=1.2)


def entity(c: Canvas, x, y, w, h, name, size=22):
    c.d.rectangle((x, y, x + w, y + h), fill=PALE, outline=INK, width=3)
    c.multiline(x + w // 2, y + h // 2, c.wrap(name, size, w - 20), size=size)


def idef0_context() -> Path:
    c = Canvas(2200, 1250)
    c.title("IDEF0, контекстная диаграмма A-0")

    x, y, w, h = 720, 400, 760, 380
    c.idef_box(x, y, w, h, "A0", "Обеспечить поиск, загрузку и воспроизведение музыки", size=30)

    c.arrow([(60, 590), (x, 590)], width=3)
    c.text(80, 545, "Вход", size=20, bold=True, fill=GRAY)
    c.text(80, 610, "поисковый запрос,", size=21)
    c.text(80, 642, "ссылка на трек", size=21)

    c.arrow([(1100, 120), (1100, y)], width=3)
    c.text(1120, 140, "Управление", size=20, bold=True, fill=GRAY)
    c.text(1120, 190, "настройки источников,", size=21)
    c.text(1120, 222, "шаблон имён файлов,", size=21)
    c.text(1120, 254, "правовые ограничения", size=21)

    c.arrow([(x + w, 590), (2140, 590)], width=3)
    c.text(1500, 545, "Выход", size=20, bold=True, fill=GRAY)
    c.text(1500, 610, "аудиофайл с тегами,", size=21)
    c.text(1500, 642, "история, плейлисты", size=21)

    c.arrow([(1100, y + h), (1100, 1150)], width=3)
    c.text(1120, 1000, "Механизмы", size=20, bold=True, fill=GRAY)
    c.text(1120, 1050, "слушатель, ядро muza,", size=21)
    c.text(1120, 1082, "провайдеры, загрузчик", size=21)

    return c.save(OUT / "idef0-a0.png")


def idef0_decomposition() -> Path:
    c = Canvas(2400, 1320)
    c.title("IDEF0, диаграмма декомпозиции A0")

    blocks = [
        (90, 240, "A1", "Найти треки", "настройки источников", "реестр провайдеров"),
        (520, 440, "A2", "Выбрать и подготовить загрузку", "лимиты и фильтры", "слушатель"),
        (950, 640, "A3", "Загрузить и обработать аудио", "шаблон имён", "загрузчик и HLS"),
        (1380, 840, "A4", "Записать теги и историю", "правила тегирования", "TagWriter"),
        (1810, 1040, "A5", "Воспроизвести и открыть офлайн", "права на файл", "плеер и файлы"),
    ]
    bw, bh = 330, 150

    for bx, by, num, name, ctrl, mech in blocks:
        c.idef_box(bx, by, bw, bh, num, name, size=23)

        c.arrow([(bx + 165, by - 70), (bx + 165, by)], width=2)
        c.text(bx + 165, by - 80, ctrl, size=18, fill=GRAY, anchor="mb")

        c.arrow([(bx + 165, by + bh + 70), (bx + 165, by + bh)], width=2)
        c.text(bx + 165, by + bh + 80, mech, size=18, fill=GRAY, anchor="mt")

    c.arrow([(20, 315), (90, 315)], width=3)
    c.text(24, 285, "запрос", size=19, fill=GRAY)

    flows = [
        ("список треков", 0, 1),
        ("выбранные треки", 1, 2),
        ("аудиофайл", 2, 3),
        ("путь и запись", 3, 4),
    ]
    for label, i, j in flows:
        x1, y1 = blocks[i][0], blocks[i][1]
        x2, y2 = blocks[j][0], blocks[j][1]
        ym1 = y1 + bh // 2
        ym2 = y2 + bh // 2
        c.arrow([(x1 + bw, ym1), (x1 + bw + 40, ym1), (x1 + bw + 40, ym2), (x2, ym2)], width=3)
        c.text(x1 + bw + 50, (ym1 + ym2) // 2, label, size=19, fill=GRAY, anchor="lm")

    c.arrow([(2140, 1115), (2370, 1115)], width=3)
    c.text(2150, 1080, "офлайн-доступ", size=19, fill=GRAY)

    return c.save(OUT / "idef0-a1.png")


def dfd_level0() -> Path:
    c = Canvas(2400, 1500)
    c.title("DFD, диаграмма потоков данных уровня 0")

    entity(c, 60, 170, 320, 100, "Слушатель")
    entity(c, 60, 640, 320, 120, "Внешние API\nDeezer, VK, YouTube")
    entity(c, 60, 1050, 320, 100, "Файловая система")

    process(c, 760, 220, "1.0", "Поиск треков", 180, 90)
    process(c, 760, 620, "2.0", "Загрузка", 180, 90)
    process(c, 760, 1010, "3.0", "Обработка аудио", 180, 90)
    process(c, 1330, 1280, "4.0", "Воспроизведение", 180, 90)

    c.store(1820, 120, 460, 100, "D1", "Настройки источников")
    c.store(1820, 570, 460, 100, "D2", "История загрузок")
    c.store(1820, 1070, 460, 100, "D3", "Файлы на диске")

    c.arrow([(380, 200), (584, 200)], label="запрос", label_at=(480, 168))
    c.arrow([(590, 250), (380, 250)], label="результаты", label_at=(480, 285))

    c.arrow([(220, 270), (220, 460), (520, 460), (520, 620), (580, 620)],
            label="выбранные треки", label_at=(370, 428))

    c.arrow([(760, 310), (760, 530)], label="выбор", label_at=(800, 420))
    c.arrow([(940, 220), (1820, 170)], label="настройки источников", label_at=(1380, 165))
    c.arrow([(1900, 570), (1900, 500), (842, 500), (842, 300)],
            label="история", label_at=(1370, 500))

    c.arrow([(380, 660), (598, 660)], label="запрос", label_at=(450, 630))
    c.arrow([(677, 700), (380, 700)], label="поток", label_at=(450, 730))

    c.arrow([(760, 710), (760, 920)], label="файл .part", label_at=(810, 815))
    c.arrow([(590, 1040), (460, 1040), (460, 1100), (380, 1100)],
            label="файл", label_at=(525, 1010))
    c.arrow([(920, 1010), (1650, 1010), (1650, 700), (1900, 700), (1900, 670)],
            label="запись", label_at=(1100, 980))
    c.arrow([(760, 1100), (760, 1150), (1820, 1150)],
            label="готовый файл", label_at=(1200, 1150))

    c.arrow([(2050, 1170), (2050, 1280), (1510, 1280)],
            label="чтение", label_at=(1780, 1280))
    c.arrow([(1330, 1370), (1330, 1440), (30, 1440), (30, 200), (60, 200)],
            label="звук", label_at=(700, 1440))

    return c.save(OUT / "dfd-level-0.png")


def dfd_level1() -> Path:
    c = Canvas(2400, 1300)
    c.title("DFD, диаграмма потоков данных уровня 1 (декомпозиция 2.0)")

    entity(c, 60, 250, 320, 100, "Слушатель")
    entity(c, 60, 580, 320, 120, "Внешние API")
    entity(c, 60, 1050, 320, 100, "Файловая система")

    process(c, 700, 300, "2.1", "Выбор потока", 180, 88)
    process(c, 700, 620, "2.2", "Скачивание", 180, 88)
    process(c, 700, 950, "2.3", "Проверка", 180, 88)
    process(c, 1200, 620, "2.4", "Повтор", 160, 80)
    process(c, 1200, 950, "2.5", "Передача в обработку", 160, 88)

    c.store(1820, 250, 460, 100, "D2", "История загрузок")
    c.store(1820, 950, 460, 100, "D3", "Файлы на диске")

    c.arrow([(380, 300), (520, 300)], label="выбранные треки", label_at=(420, 265))

    c.arrow([(875, 280), (1820, 280)], label="проверка дубля", label_at=(1350, 250))
    c.arrow([(1820, 330), (869, 330)], label="уже скачан", label_at=(1350, 360))
    c.arrow([(700, 388), (700, 532)], label="источник и ссылка", label_at=(740, 460))

    c.arrow([(380, 610), (521, 610)], label="запрос", label_at=(450, 580))
    c.arrow([(552, 670), (380, 670)], label="данные", label_at=(450, 700))
    c.arrow([(700, 708), (700, 862)], label="поток", label_at=(740, 785))

    c.arrow([(875, 600), (1045, 600)], label="ошибка", label_at=(960, 570))
    c.arrow([(1061, 660), (860, 660)], label="повтор", label_at=(960, 690))

    c.arrow([(880, 950), (1040, 950)], label="готовый файл", label_at=(960, 920))
    c.arrow([(531, 980), (460, 980), (460, 1100), (380, 1100)],
            label="файл .part", label_at=(450, 1012))
    c.arrow([(1360, 950), (1820, 1000)], label="файл", label_at=(1590, 940))
    c.arrow([(1200, 1038), (1200, 1120), (2340, 1120)],
            label="в 3.0 Обработка аудио", label_at=(1700, 1120))

    return c.save(OUT / "dfd-level-1.png")


def main() -> None:
    for fn in (idef0_context, idef0_decomposition, dfd_level0, dfd_level1):
        print(fn())


if __name__ == "__main__":
    main()
