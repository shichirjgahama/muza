from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from muza import __version__
from muza.config import (
    APP_DIR,
    Settings,
    apply_desktop_settings,
    save_desktop_settings,
)
from muza.desktop import bridge
from muza.logging_setup import setup_logging, shutdown_logging
from muza.storage.db import History

from .theme import ACCENT, STYLESHEET, icon

logger = logging.getLogger(__name__)


def _fmt_duration(seconds: float | None) -> str:

    try:
        total = max(0, int(seconds or 0))
    except (TypeError, ValueError):
        return "-"
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _fmt_size(value: float) -> str:
    value = max(0, float(value))
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.1f} МБ"
    if value >= 1024:
        return f"{value / 1024:.0f} КБ"
    return f"{value:.0f} Б"


def _fmt_speed(value: float) -> str:
    if value <= 0:
        return "-"
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.1f} МБ/с"
    return f"{value / 1024:.0f} КБ/с"


def _fmt_eta(seconds: float | None) -> str:
    if seconds is None or seconds <= 0:
        return "-"
    return _fmt_duration(int(seconds))


class DownloadCard(QFrame):

    def __init__(self, data: dict) -> None:
        super().__init__()
        self.setObjectName("downloadCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        title = QLabel(data.get("title") or "Без названия")
        title.setObjectName("cardTitle")
        layout.addWidget(title)

        meta = QLabel(data.get("meta") or "")
        meta.setObjectName("cardMeta")
        layout.addWidget(meta)

        status = data.get("status", "queued")
        if status == "done":
            state = QLabel("Завершено")
            state.setObjectName("cardStatusDone")
            layout.addWidget(state)
        elif status == "failed":
            state = QLabel("Ошибка")
            state.setObjectName("cardStatusFailed")
            layout.addWidget(state)
            detail = QLabel(data.get("error") or "Не удалось скачать файл")
            detail.setObjectName("cardMeta")
            layout.addWidget(detail)
        else:
            row = QHBoxLayout()
            amount = QLabel(
                f"{_fmt_size(data.get('done', 0))} / {_fmt_size(data.get('total', 0))}"
            )
            amount.setObjectName("cardMeta")
            percent = QLabel(f"{data.get('percent', 0)}%")
            percent.setObjectName("cardValue")
            row.addWidget(amount)
            row.addStretch()
            row.addWidget(percent)
            layout.addLayout(row)

            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(int(data.get("percent", 0)))
            bar.setTextVisible(False)
            bar.setFixedHeight(6)
            layout.addWidget(bar)

            footer = QLabel(
                f"Скорость {_fmt_speed(data.get('speed', 0))} · "
                f"осталось {_fmt_eta(data.get('eta'))}"
            )
            footer.setObjectName("cardMeta")
            layout.addWidget(footer)

        if data.get("path"):
            path = QLabel(data["path"])
            path.setObjectName("cardMeta")
            path.setWordWrap(True)
            layout.addWidget(path)


class NavButton(QPushButton):

    def __init__(self, text: str, icon_name: str) -> None:
        super().__init__(text)
        self.setObjectName("navButton")
        self.setIcon(icon(icon_name))
        self.setIconSize(QSize(18, 18))
        self.setCheckable(True)


class DownloadWorker(QThread):

    progress = Signal(str)
    progress_bytes = Signal(str, int, int)
    done_one = Signal(str, str)
    failed_one = Signal(str, str)

    def __init__(self, items: list[dict], out_dir: Path) -> None:
        super().__init__()
        self.items = items
        self.out_dir = out_dir

    def run(self) -> None:
        for item in self.items:
            ident = item.get("id", "")
            label = f"{item.get('artist', '')} - {item.get('title', '')}"
            self.progress.emit(label)

            def on_bytes(done: int, total: int, track_id: str = ident) -> None:
                self.progress_bytes.emit(track_id, done, total)

            try:
                path = bridge.download_track(item, self.out_dir, on_progress=on_bytes)
            except Exception as exc:
                self.failed_one.emit(item.get("id", ""), str(exc))
            else:
                self.done_one.emit(item.get("id", ""), str(path))


def _title_block(layout: QVBoxLayout, title: str, subtitle: str) -> None:
    head = QLabel(title)
    head.setObjectName("pageTitle")
    sub = QLabel(subtitle)
    sub.setObjectName("pageSubtitle")
    layout.addWidget(head)
    layout.addWidget(sub)
    layout.addSpacing(14)


def _styled_table(table: QTableWidget) -> None:
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setFocusPolicy(Qt.NoFocus)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(46)
    table.horizontalHeader().setStretchLastSection(True)


class DownloadWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("muza, менеджер загрузок")
        self.resize(1180, 760)
        self.setStyleSheet(STYLESHEET)
        apply_desktop_settings()
        self.settings = Settings()
        self.desktop_db = APP_DIR / "desktop.db"
        self.results: dict[str, dict] = {}
        self.link_query = ""
        self.total = 0
        self.next_offset = 0
        self.worker: DownloadWorker | None = None
        self.active_downloads: dict[str, dict] = {}
        self.history_rows: list[dict] = []
        self.download_filter = "all"

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self._sidebar())
        body.addLayout(self._main_area(), 1)
        outer.addLayout(body, 1)
        self.load_history()

    def _sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(236)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 18, 14, 16)
        layout.setSpacing(3)

        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icon("disc", ACCENT, 30).pixmap(30, 30))
        brand.addWidget(logo)
        app_title = QLabel("muza")
        app_title.setObjectName("appTitle")
        brand.addWidget(app_title)
        version = QLabel(f"v{__version__}")
        version.setObjectName("version")
        brand.addWidget(version)
        layout.addLayout(brand)
        layout.addSpacing(22)

        section = QLabel("РАБОЧЕЕ ПРОСТРАНСТВО")
        section.setObjectName("sectionLabel")
        layout.addWidget(section)

        group = QButtonGroup(self)
        pages = (
            ("Поиск", "search"),
            ("Загрузки", "download"),
            ("Настройки", "settings"),
        )
        for index, (name, icon_name) in enumerate(pages):
            button = NavButton(name, icon_name)
            group.addButton(button)
            layout.addWidget(button)
            button.clicked.connect(
                lambda _, i=index, n=name: self.switch_page(i, n)
            )
            if index == 0:
                button.setChecked(True)

        layout.addStretch()
        footer = QLabel("Локальный режим · без стриминга")
        footer.setObjectName("sectionLabel")
        layout.addWidget(footer)
        return sidebar

    def _main_area(self) -> QVBoxLayout:
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(54)
        top_row = QHBoxLayout(top)
        top_row.setContentsMargins(28, 0, 28, 0)
        self.breadcrumb = QLabel("Поиск")
        self.breadcrumb.setObjectName("breadcrumb")
        top_row.addWidget(self.breadcrumb)
        top_row.addStretch()
        self.mode_status = QLabel("Готово")
        self.mode_status.setObjectName("breadcrumb")
        top_row.addWidget(self.mode_status)
        layout.addWidget(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._search_page())
        self.stack.addWidget(self._downloads_page())
        self.stack.addWidget(self._settings_page())
        layout.addWidget(self.stack, 1)
        return layout

    def switch_page(self, index: int, name: str) -> None:
        self.stack.setCurrentIndex(index)
        self.breadcrumb.setText(name)

    def _search_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(10)
        _title_block(layout, "Поиск", "Найди и сохрани треки в локальную библиотеку")

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 16)
        card_layout.setSpacing(12)

        search_row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setObjectName("searchInput")
        self.query.setPlaceholderText("Исполнитель, название или ссылка")
        self.query.returnPressed.connect(self.do_search)
        find = QPushButton("Найти")
        find.setObjectName("primaryButton")
        find.clicked.connect(self.do_search)
        search_row.addWidget(self.query, 1)
        search_row.addWidget(find)
        card_layout.addLayout(search_row)

        hint = QLabel(
            "Поддерживается запрос или ссылка: VK Музыка, Яндекс Музыка, SoundCloud"
        )
        hint.setObjectName("searchHint")
        hint.setWordWrap(True)
        card_layout.addWidget(hint)

        options = QHBoxLayout()
        size_box = QFrame()
        size_box.setObjectName("pageSize")
        size_layout = QHBoxLayout(size_box)
        size_layout.setContentsMargins(8, 2, 6, 2)
        size_layout.setSpacing(4)
        per_page = QLabel("На странице")
        per_page.setObjectName("fieldLabel")
        self.limit_field = QSpinBox()
        self.limit_field.setObjectName("pageSizeSpin")
        self.limit_field.setRange(1, 500)
        self.limit_field.setValue(150)
        self.limit_field.setAlignment(Qt.AlignCenter)
        self.limit_field.setToolTip("Сколько треков запрашивать за один раз")
        size_layout.addWidget(per_page)
        size_layout.addWidget(self.limit_field)
        options.addWidget(size_box)
        options.addSpacing(20)
        sources_label = QLabel("ИСТОЧНИКИ")
        sources_label.setObjectName("sectionLabel")
        options.addWidget(sources_label)
        options.addStretch()
        card_layout.addLayout(options)

        self.sources_row = QHBoxLayout()
        self.source_checks: dict[str, QCheckBox] = {}
        for source in bridge.sources():
            box = QCheckBox(source["title"])
            box.setObjectName("sourceChip")
            box.setChecked(True)
            box.setToolTip(
                source.get("reason")
                or "Источник настроен. Доступность проверяется при запросе."
            )
            self.sources_row.addWidget(box)
            self.source_checks[source["name"]] = box
        self.sources_row.addStretch()
        card_layout.addLayout(self.sources_row)
        layout.addWidget(card)

        self.collection_bar = QFrame()
        self.collection_bar.setObjectName("collectionBar")
        collection_row = QHBoxLayout(self.collection_bar)
        collection_row.setContentsMargins(16, 12, 16, 12)
        collection_row.setSpacing(14)
        collection_icon = QLabel()
        collection_icon.setPixmap(icon("playlist", "#8E93FF", 30).pixmap(30, 30))
        collection_row.addWidget(collection_icon)
        collection_text = QVBoxLayout()
        collection_text.setSpacing(2)
        self.collection_title = QLabel("")
        self.collection_title.setObjectName("cardTitle")
        self.collection_meta = QLabel("")
        self.collection_meta.setObjectName("cardMeta")
        collection_text.addWidget(self.collection_title)
        collection_text.addWidget(self.collection_meta)
        collection_row.addLayout(collection_text, 1)
        loaded_chip = QLabel("Загружено в список")
        loaded_chip.setObjectName("statusChipDone")
        collection_row.addWidget(loaded_chip)
        self.collection_bar.hide()
        layout.addWidget(self.collection_bar)

        self.empty_state = QFrame()
        self.empty_state.setObjectName("emptyState")
        empty_layout = QVBoxLayout(self.empty_state)
        empty_layout.setAlignment(Qt.AlignCenter)
        empty_layout.setSpacing(8)
        empty_icon = QLabel()
        empty_icon.setPixmap(icon("disc", "#6E7080", 44).pixmap(44, 44))
        empty_layout.addWidget(empty_icon, alignment=Qt.AlignCenter)
        empty_title = QLabel("Здесь появятся результаты")
        empty_title.setObjectName("emptyTitle")
        empty_layout.addWidget(empty_title, alignment=Qt.AlignCenter)
        empty_hint = QLabel("Введи запрос или вставь ссылку на трек, альбом или плейлист")
        empty_hint.setObjectName("emptyHint")
        empty_layout.addWidget(empty_hint, alignment=Qt.AlignCenter)
        layout.addWidget(self.empty_state, 1)

        self.table = QTableWidget(0, 5)
        self.table.setObjectName("resultTable")
        self.table.setHorizontalHeaderLabels(
            ["", "Источник", "Исполнитель", "Название", "Время"]
        )
        self.table.setColumnWidth(0, 42)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 230)
        self.table.setColumnWidth(3, 380)
        _styled_table(self.table)
        self.table.itemChanged.connect(self.update_download_button)
        self.table.hide()
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.search_status = QLabel("")
        self.search_status.setObjectName("statusText")
        self.more_button = QPushButton("Показать ещё")
        self.more_button.setObjectName("ghostButton")
        self.more_button.clicked.connect(self.load_more)
        self.more_button.setEnabled(False)
        select_all = QPushButton("Выбрать все")
        select_all.setObjectName("ghostButton")
        select_all.clicked.connect(self.select_all)
        self.download_button = QPushButton("Скачать выбранное")
        self.download_button.setObjectName("primaryButton")
        self.download_button.clicked.connect(self.start_download)
        bottom.addWidget(self.search_status, 1)
        bottom.addWidget(self.more_button)
        bottom.addWidget(select_all)
        bottom.addWidget(self.download_button)
        layout.addLayout(bottom)
        self.update_download_button()
        return page

    def update_download_button(self) -> None:
        selected = 0
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            if check is not None and check.checkState() == Qt.Checked:
                selected += 1
        self.download_button.setEnabled(selected > 0)
        self.download_button.setText(
            f"Скачать выбранное ({selected})" if selected else "Скачать выбранное"
        )

    def _downloads_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(10)
        _title_block(
            layout,
            "Загрузки",
            "Управление текущими и завершёнными задачами",
        )

        filters = QHBoxLayout()
        self.filter_chips: dict[str, QPushButton] = {}
        for key, label in (
            ("all", "Все"),
            ("active", "Активные"),
            ("done", "Завершённые"),
            ("failed", "Ошибки"),
        ):
            chip = QPushButton(label)
            chip.setObjectName("filterChip")
            chip.clicked.connect(
                lambda _, value=key: self._set_download_filter(value)
            )
            filters.addWidget(chip)
            self.filter_chips[key] = chip
        self.filter_chips["all"].setProperty("active", True)
        filters.addStretch()
        layout.addLayout(filters)

        actions = QHBoxLayout()
        refresh = QPushButton("Обновить")
        refresh.setObjectName("ghostButton")
        refresh.setIcon(icon("refresh"))
        refresh.clicked.connect(self.load_history)
        folder = QPushButton("Открыть папку")
        folder.setObjectName("ghostButton")
        folder.setIcon(icon("folder"))
        folder.clicked.connect(self.open_folder)
        actions.addWidget(refresh)
        actions.addWidget(folder)
        actions.addStretch()
        layout.addLayout(actions)

        self.download_area = QScrollArea()
        self.download_area.setWidgetResizable(True)
        holder = QWidget()
        self.download_layout = QVBoxLayout(holder)
        self.download_layout.setContentsMargins(0, 0, 4, 0)
        self.download_layout.setSpacing(12)
        self.download_layout.addStretch()
        self.download_area.setWidget(holder)
        layout.addWidget(self.download_area, 1)

        self.history_table = QTableWidget(0, 5)
        self.history_table.hide()
        return page

    def _settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(10)
        _title_block(layout, "Настройки", "Токены и папка загрузок")

        card = QFrame()
        card.setObjectName("card")
        form = QVBoxLayout(card)
        form.setContentsMargins(20, 18, 20, 20)
        form.setSpacing(6)

        def field(label: str, widget: QWidget) -> None:
            caption = QLabel(label)
            caption.setObjectName("fieldLabel")
            form.addWidget(caption)
            form.addWidget(widget)
            form.addSpacing(10)

        self.vk_field = QLineEdit(os.getenv("VK_TOKEN", self.settings.vk_token))
        self.vk_field.setPlaceholderText("VK_TOKEN")
        self.vk_field.setEchoMode(QLineEdit.Password)
        field("Токен VK", self.vk_field)

        self.yandex_field = QLineEdit(
            os.getenv("YANDEX_TOKEN", self.settings.yandex_token)
        )
        self.yandex_field.setPlaceholderText("YANDEX_TOKEN, только OAuth")
        self.yandex_field.setEchoMode(QLineEdit.Password)
        field("Токен Яндекс Музыки", self.yandex_field)

        dir_row = QHBoxLayout()
        self.dir_field = QLineEdit(str(self.settings.music_dir))
        choose = QPushButton("Папка загрузок")
        choose.setObjectName("ghostButton")
        choose.setIcon(icon("folder"))
        choose.clicked.connect(self.choose_dir)
        dir_row.addWidget(self.dir_field, 1)
        dir_row.addWidget(choose)
        dir_holder = QWidget()
        dir_holder.setLayout(dir_row)
        field("Папка загрузок", dir_holder)

        save = QPushButton("Сохранить")
        save.setObjectName("primaryButton")
        save.clicked.connect(self.save_settings)
        form.addWidget(save, alignment=Qt.AlignLeft)

        hint = QLabel(
            "Значения сохраняются в файл настроек и применяются при следующем запуске."
        )
        hint.setObjectName("emptyHint")
        form.addWidget(hint)
        form.addStretch()
        layout.addWidget(card, 1)
        return page

    def _show_collection(self, collection: dict | None) -> None:
        if not collection:
            self.collection_bar.hide()
            return
        kind = {
            "album": "Альбом",
            "playlist": "Плейлист",
            "track": "Трек",
        }.get(collection.get("kind"), "Коллекция")
        provider = {
            "yandex": "Яндекс Музыка",
            "vk": "VK Музыка",
        }.get(collection.get("provider"), collection.get("provider") or "Источник")
        total = int(collection.get("total") or 0)
        self.collection_title.setText(collection.get("title") or "Без названия")
        self.collection_meta.setText(f"{provider} · {kind} · {total} треков")
        self.collection_bar.show()

    def do_search(self) -> None:
        query = self.query.text().strip()
        if not query:
            return
        names = [name for name, box in self.source_checks.items() if box.isChecked()]
        limit = self.limit_field.value()
        self.link_query = query
        self.search_status.setText("Ищу...")
        QApplication.processEvents()
        reply = bridge.api("/search", q=query, limit=limit, providers=names, offset=0)
        self._show_collection(reply.get("collection"))
        self.results = {}
        self.table.setRowCount(0)
        self._add_rows(reply.get("data", []))

        self.total = int(reply.get("total") or len(self.results))
        offset = reply.get("next_offset")
        self.next_offset = int(offset) if offset is not None else 0
        self.more_button.setEnabled(bool(self.next_offset and self.next_offset < self.total))
        self.search_status.setText(
            reply.get("error") or reply.get("warning")
            or f"Найдено: {len(self.results)} из {self.total}"
        )
        self.update_download_button()

    def load_more(self) -> None:
        if not self.link_query or not self.next_offset:
            return
        names = [name for name, box in self.source_checks.items() if box.isChecked()]
        self.more_button.setEnabled(False)
        reply = bridge.api(
            "/search",
            q=self.link_query,
            limit=self.limit_field.value(),
            providers=names,
            offset=self.next_offset,
        )
        added = self._add_rows(reply.get("data", []))
        self.total = int(reply.get("total") or self.total)
        offset = reply.get("next_offset")
        self.next_offset = int(offset) if offset is not None else 0
        self.more_button.setEnabled(bool(self.next_offset and self.next_offset < self.total))
        self.search_status.setText(
            f"Показано: {len(self.results)} из {self.total}, добавлено {added}"
        )
        self.update_download_button()

    def _add_rows(self, items: list[dict]) -> int:
        added = 0
        for item in items:
            ident = item.get("id", "")
            if ident in self.results:
                continue
            self.results[ident] = item
            row = self.table.rowCount()
            self.table.insertRow(row)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            check.setCheckState(Qt.Unchecked)
            check.setData(Qt.UserRole, ident)
            self.table.setItem(row, 0, check)
            artist = item.get("artist", "")
            provider = ""
            if artist.startswith("["):
                provider, _, artist = artist[1:].partition("]")
            self.table.setItem(row, 1, QTableWidgetItem(provider.strip()))
            self.table.setItem(row, 2, QTableWidgetItem(artist.strip()))
            self.table.setItem(row, 3, QTableWidgetItem(item.get("title", "")))
            self.table.setItem(
                row, 4, QTableWidgetItem(_fmt_duration(item.get("duration")))
            )
            added += 1

        has_rows = self.table.rowCount() > 0
        self.table.setVisible(has_rows)
        self.empty_state.setHidden(has_rows)
        return added

    def select_all(self) -> None:
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            if check is not None:
                check.setCheckState(Qt.Checked)
        self.update_download_button()

    def start_download(self) -> None:
        items = []
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            if check is not None and check.checkState() == Qt.Checked:
                ident = check.data(Qt.UserRole)
                if ident in self.results:
                    items.append(self.results[ident])
        if not items:
            return
        out_dir = Path(self.dir_field.text()).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        for item in items:
            ident = item.get("id", "")
            raw_artist = item.get("artist", "")
            if raw_artist.startswith("[") and "] " in raw_artist:
                provider, _, artist = raw_artist[1:].partition("] ")
            else:
                provider, artist = "", raw_artist
            self.active_downloads[ident] = {
                "id": ident,
                "title": item.get("title", ""),
                "meta": " · ".join(part for part in (provider, artist) if part),
                "status": "queued",
                "done": 0,
                "total": 0,
                "percent": 0,
                "speed": 0,
                "eta": None,
                "path": "",
                "error": "",
            }
        self._render_downloads()

        self.worker = DownloadWorker(items, out_dir)
        self.worker.progress.connect(self.search_status.setText)
        self.worker.progress_bytes.connect(self.on_progress_bytes)
        self.worker.done_one.connect(self.on_downloaded)
        self.worker.failed_one.connect(self.on_failed)
        self.worker.start()

    def on_progress_bytes(self, ident: str, done: int, total: int) -> None:
        import time

        state = self.active_downloads.get(ident)
        if state is None:
            return
        now = time.monotonic()
        previous = state.get("_stamp")
        speed = float(state.get("speed") or 0)
        if previous is not None and now > previous and done >= int(state.get("done") or 0):
            instant = (done - int(state.get("done") or 0)) / (now - previous)
            speed = instant if speed <= 0 else speed * 0.7 + instant * 0.3
        state.update(
            {
                "status": "running",
                "done": done,
                "total": total,
                "percent": int(done * 100 / total) if total else 0,
                "speed": speed,
                "eta": (total - done) / speed if speed > 0 and total else None,
                "_stamp": now,
            }
        )
        self._render_downloads()

    def on_downloaded(self, ident: str, path: str) -> None:
        state = self.active_downloads.get(ident)
        if state is not None:
            state.update(
                {
                    "status": "done",
                    "done": state.get("total") or 0,
                    "percent": 100,
                    "speed": 0,
                    "eta": None,
                    "path": path,
                }
            )
        self.load_history()
        self.search_status.setText(f"Скачано: {path}")

    def on_failed(self, ident: str, error: str) -> None:
        state = self.active_downloads.get(ident)
        if state is not None:
            state.update({"status": "failed", "error": error, "speed": 0, "eta": None})
        self.search_status.setText(f"Ошибка: {error}")
        self._render_downloads()

    def _set_download_filter(self, value: str) -> None:
        self.download_filter = value
        for key, chip in self.filter_chips.items():
            chip.setProperty("active", key == value)
            chip.style().unpolish(chip)
            chip.style().polish(chip)
        self._render_downloads()

    def _render_downloads(self) -> None:
        while self.download_layout.count() > 1:
            item = self.download_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        entries = list(self.active_downloads.values())
        known = {entry["id"] for entry in entries}
        entries.extend(row for row in self.history_rows if row["id"] not in known)

        active_count = sum(
            1 for entry in entries if entry.get("status") in {"queued", "running"}
        )
        done_count = sum(1 for entry in entries if entry.get("status") == "done")
        failed_count = sum(1 for entry in entries if entry.get("status") == "failed")
        counts = {
            "all": len(entries),
            "active": active_count,
            "done": done_count,
            "failed": failed_count,
        }
        for key, chip in self.filter_chips.items():
            chip.setText(f"{chip.text().split(' · ')[0]} · {counts[key]}")
        self.mode_status.setText(
            f"Загрузка: {active_count}" if active_count else "Готово"
        )

        for entry in entries:
            status = entry.get("status")
            if self.download_filter == "active" and status not in {"queued", "running"}:
                continue
            if self.download_filter == "done" and status != "done":
                continue
            if self.download_filter == "failed" and status != "failed":
                continue
            self.download_layout.insertWidget(
                self.download_layout.count() - 1, DownloadCard(entry)
            )

    def load_history(self) -> None:
        history = History(self.desktop_db)
        try:
            rows = history.recent(100)
        finally:
            history.close()

        self.history_rows = []
        for row in rows:
            item = dict(row)
            self.history_rows.append(
                {
                    "id": f"{item.get('provider')}:{item.get('provider_id')}",
                    "title": item.get("title") or "Без названия",
                    "meta": f"{item.get('provider') or '-'} · {item.get('artist') or '-'}",
                    "status": "done" if item.get("status") == "done" else "failed",
                    "path": item.get("path") or "",
                    "error": item.get("error") or "",
                }
            )

        self.history_table.setRowCount(0)
        for row in rows:
            index = self.history_table.rowCount()
            self.history_table.insertRow(index)
            for column, key in enumerate(
                ("status", "provider", "artist", "title", "path")
            ):
                self.history_table.setItem(
                    index, column, QTableWidgetItem(str(dict(row).get(key) or ""))
                )
        self._render_downloads()

    def open_folder(self) -> None:
        path = Path(self.dir_field.text()).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def choose_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Папка загрузок")
        if chosen:
            self.dir_field.setText(chosen)

    def save_settings(self) -> None:
        values = {
            "vk_token": self.vk_field.text().strip(),
            "yandex_token": self.yandex_field.text().strip(),
            "music_dir": self.dir_field.text().strip(),
        }
        os.environ["VK_TOKEN"] = values["vk_token"]
        os.environ["YANDEX_TOKEN"] = values["yandex_token"]
        os.environ["MUZA_MUSIC_DIR"] = values["music_dir"]
        save_desktop_settings(**values)
        self.settings = Settings()
        QMessageBox.information(self, "Настройки", "Настройки сохранены.")


def main() -> None:
    settings = Settings()
    setup_logging(settings, component="desktop")
    logger.info("desktop started: music_dir=%s", settings.music_dir)
    app = QApplication([])
    window = DownloadWindow()
    window.show()
    try:
        app.exec()
    finally:
        logger.info("desktop stopped")
        shutdown_logging()


if __name__ == "__main__":
    main()
