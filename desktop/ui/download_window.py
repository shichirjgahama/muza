from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, Signal, QUrl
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
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from muza.config import APP_DIR, Settings
from muza.desktop import bridge
from muza.storage.db import History

from .theme import ACCENT, STYLESHEET, icon


class NavButton(QPushButton):

    def __init__(self, text: str, icon_name: str) -> None:
        super().__init__(text)
        self.setObjectName("navButton")
        self.setIcon(icon(icon_name))
        self.setIconSize(QSize(18, 18))
        self.setCheckable(True)


class DownloadWorker(QThread):

    progress = Signal(str)
    done_one = Signal(str, str)
    failed_one = Signal(str, str)

    def __init__(self, items: list[dict], out_dir: Path) -> None:
        super().__init__()
        self.items = items
        self.out_dir = out_dir

    def run(self) -> None:
        for item in self.items:
            label = f"{item.get('artist', '')} - {item.get('title', '')}"
            self.progress.emit(label)
            try:
                path = bridge.download_track(item, self.out_dir)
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
        self.settings = Settings()
        self.desktop_db = APP_DIR / "desktop.db"
        self.results: dict[str, dict] = {}
        self.link_query = ""
        self.total = 0
        self.next_offset = 0
        self.worker: DownloadWorker | None = None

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
        version = QLabel("v0.1")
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
        self.breadcrumb = QLabel("Библиотека   /   Поиск")
        self.breadcrumb.setObjectName("breadcrumb")
        top_row.addWidget(self.breadcrumb)
        top_row.addStretch()
        mode = QLabel("Только загрузка")
        mode.setObjectName("breadcrumb")
        top_row.addWidget(mode)
        layout.addWidget(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._search_page())
        self.stack.addWidget(self._downloads_page())
        self.stack.addWidget(self._settings_page())
        layout.addWidget(self.stack, 1)
        return layout

    def switch_page(self, index: int, name: str) -> None:
        self.stack.setCurrentIndex(index)
        self.breadcrumb.setText(f"Библиотека   /   {name}")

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

        options = QHBoxLayout()
        per_page = QLabel("Треков на страницу")
        per_page.setObjectName("fieldLabel")
        self.limit_field = QSpinBox()
        self.limit_field.setRange(1, 500)
        self.limit_field.setValue(150)
        self.limit_field.setToolTip("Сколько треков запрашивать за один раз")
        options.addWidget(per_page)
        options.addWidget(self.limit_field)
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
            box.setToolTip(source.get("reason") or "Источник доступен")
            self.sources_row.addWidget(box)
            self.source_checks[source["name"]] = box
        self.sources_row.addStretch()
        card_layout.addLayout(self.sources_row)
        layout.addWidget(card)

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
        return page

    def _downloads_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(10)
        _title_block(layout, "Загрузки", "Файлы, сохранённые на этом компьютере")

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

        self.history_table = QTableWidget(0, 5)
        self.history_table.setObjectName("resultTable")
        self.history_table.setHorizontalHeaderLabels(
            ["Статус", "Источник", "Исполнитель", "Название", "Файл"]
        )
        self.history_table.setColumnWidth(0, 110)
        self.history_table.setColumnWidth(1, 110)
        self.history_table.setColumnWidth(2, 210)
        self.history_table.setColumnWidth(3, 240)
        _styled_table(self.history_table)
        layout.addWidget(self.history_table, 1)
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

        save = QPushButton("Сохранить на сессию")
        save.setObjectName("primaryButton")
        save.clicked.connect(self.save_settings)
        form.addWidget(save, alignment=Qt.AlignLeft)

        hint = QLabel("Для постоянного хранения добавьте значения в файл .env.")
        hint.setObjectName("emptyHint")
        form.addWidget(hint)
        form.addStretch()
        layout.addWidget(card, 1)
        return page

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
            self.table.setItem(row, 4, QTableWidgetItem(str(item.get("duration", ""))))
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
        self.worker = DownloadWorker(items, out_dir)
        self.worker.progress.connect(self.search_status.setText)
        self.worker.done_one.connect(self.on_downloaded)
        self.worker.failed_one.connect(
            lambda ident, error: self.search_status.setText(f"Ошибка: {error}")
        )
        self.worker.start()

    def on_downloaded(self, _ident: str, path: str) -> None:
        self.load_history()
        self.search_status.setText(f"Скачано: {path}")

    def load_history(self) -> None:
        history = History(self.desktop_db)
        try:
            rows = history.recent(100)
        finally:
            history.close()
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

    def open_folder(self) -> None:
        path = Path(self.dir_field.text()).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def choose_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Папка загрузок")
        if chosen:
            self.dir_field.setText(chosen)

    def save_settings(self) -> None:
        os.environ["VK_TOKEN"] = self.vk_field.text().strip()
        os.environ["YANDEX_TOKEN"] = self.yandex_field.text().strip()
        os.environ["MUZA_MUSIC_DIR"] = self.dir_field.text().strip()
        self.settings = Settings()
        QMessageBox.information(self, "Настройки", "Значения применены на эту сессию.")


def main() -> None:
    app = QApplication([])
    window = DownloadWindow()
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
