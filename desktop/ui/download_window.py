from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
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

ACCENT = "#2E74B5"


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


class DownloadWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("muza, менеджер загрузок")
        self.resize(1000, 700)
        self.settings = Settings()
        self.desktop_db = APP_DIR / "desktop.db"
        self.results: dict[str, dict] = {}
        self.link_query = ""
        self.total = 0
        self.next_offset = 0
        self.worker: DownloadWorker | None = None

        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(0.7)
        self.current_file: str | None = None

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        body = QHBoxLayout()
        body.setSpacing(0)
        nav = QWidget()
        nav.setFixedWidth(190)
        nv = QVBoxLayout(nav)
        title = QLabel("muza")
        title.setStyleSheet(f"color: {ACCENT}; font-size: 20px; font-weight: bold;")
        nv.addWidget(title)
        group = QButtonGroup(self)
        for index, name in enumerate(("Поиск", "Загрузки", "История", "Настройки")):
            button = QPushButton("  " + name)
            button.setCheckable(True)
            button.clicked.connect(lambda _, i=index: self.stack.setCurrentIndex(i))
            group.addButton(button)
            nv.addWidget(button)
            if index == 0:
                button.setChecked(True)
        nv.addStretch()
        body.addWidget(nav)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._search_page())
        self.stack.addWidget(self._downloads_page())
        self.stack.addWidget(self._history_page())
        self.stack.addWidget(self._settings_page())
        body.addWidget(self.stack, 1)
        outer.addLayout(body, 1)

        bar = QHBoxLayout()
        self.now = QLabel("Локальный плеер: файл не выбран")
        self.play = QPushButton("Воспроизвести")
        self.play.clicked.connect(self.toggle_play)
        bar.addWidget(self.now, 1)
        bar.addWidget(self.play)
        outer.addLayout(bar)

        self.load_downloads()

    def _search_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Исполнитель, название или ссылка")
        self.query.returnPressed.connect(self.do_search)
        search_button = QPushButton("Найти")
        search_button.clicked.connect(self.do_search)
        row.addWidget(self.query, 1)
        self.limit_field = QSpinBox()
        self.limit_field.setRange(1, 500)
        self.limit_field.setValue(150)
        self.limit_field.setToolTip("Сколько треков запрашивать за один раз")
        row.addWidget(self.limit_field)
        row.addWidget(search_button)
        layout.addLayout(row)

        self.sources_row = QHBoxLayout()
        layout.addLayout(self.sources_row)
        self.source_checks: dict[str, QCheckBox] = {}
        for source in bridge.sources():
            box = QCheckBox(source["title"])
            box.setChecked(True)
            self.sources_row.addWidget(box)
            self.source_checks[source["name"]] = box

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["", "Источник", "Исполнитель", "Название", "Время"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.search_status = QLabel("")
        self.more_button = QPushButton("Показать ещё")
        self.more_button.clicked.connect(self.load_more)
        self.more_button.setEnabled(False)
        self.download_button = QPushButton("Скачать выбранное")
        self.download_button.clicked.connect(self.start_download)
        bottom.addWidget(self.search_status, 1)
        bottom.addWidget(self.more_button)
        bottom.addWidget(self.download_button)
        layout.addLayout(bottom)
        return page

    def _downloads_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Скачанные файлы. Двойной щелчок: локальное воспроизведение."))
        buttons = QHBoxLayout()
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.load_downloads)
        folder = QPushButton("Открыть папку")
        folder.clicked.connect(self.open_folder)
        buttons.addWidget(refresh)
        buttons.addWidget(folder)
        buttons.addStretch()
        layout.addLayout(buttons)
        self.files = QListWidget()
        self.files.itemDoubleClicked.connect(self.play_file)
        layout.addWidget(self.files, 1)
        return page

    def _history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.load_history)
        layout.addWidget(refresh)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(
            ["Статус", "Источник", "Исполнитель", "Название", "Файл"]
        )
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table, 1)
        return page

    def _settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Токены вводятся пользователем. Пароли и капча не используются."))

        self.vk_field = QLineEdit(os.getenv("VK_TOKEN", self.settings.vk_token))
        self.vk_field.setPlaceholderText("VK_TOKEN")
        layout.addWidget(self.vk_field)
        self.yandex_field = QLineEdit(
            os.getenv("YANDEX_TOKEN", self.settings.yandex_token)
        )
        self.yandex_field.setPlaceholderText("YANDEX_TOKEN, только OAuth")
        layout.addWidget(self.yandex_field)

        self.dir_field = QLineEdit(str(self.settings.music_dir))
        layout.addWidget(self.dir_field)
        choose = QPushButton("Папка загрузок")
        choose.clicked.connect(self.choose_dir)
        layout.addWidget(choose)

        save = QPushButton("Сохранить на сессию")
        save.clicked.connect(self.save_settings)
        layout.addWidget(save)
        layout.addWidget(
            QLabel("Для постоянного хранения добавьте значения в файл .env.")
        )
        layout.addStretch()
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
        return added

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
        self.files.addItem(path)
        self.search_status.setText(f"Скачано: {path}")

    def play_file(self, item) -> None:
        path = item.text()
        self.current_file = path
        self.now.setText(f"Локальный плеер: {Path(path).name}")
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

    def toggle_play(self) -> None:
        if not self.current_file:
            return
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
            self.play.setText("Воспроизвести")
        else:
            self.player.play()
            self.play.setText("Пауза")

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

    def load_downloads(self) -> None:

        history = History(self.desktop_db)
        try:
            rows = history.recent(500)
        finally:
            history.close()

        self.files.clear()
        seen: set[str] = set()
        for row in rows:
            if row["status"] not in {"done", "exists"} or not row["path"]:
                continue
            path = Path(row["path"])
            if path.is_file() and str(path) not in seen:
                seen.add(str(path))
                self.files.addItem(str(path))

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
