from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from muza.desktop import bridge
from muza.errors import AccessError, MuzaError, NotFoundError
from muza.logging_setup import log_path, setup_logging, shutdown_logging
from muza.validation import ensure_writable_dir, require_int, require_url, validate_search


def main() -> None:
    log_folder = Path(__file__).resolve().parent / "logs-day7"
    log_path(log_folder).unlink(missing_ok=True)
    setup_logging(log_dir=log_folder, level="DEBUG")
    logger = logging.getLogger("muza.errors.demo")

    def empty_data() -> None:
        validate_search("", 10)

    def wrong_type() -> None:
        require_int("five", "Лимит")

    def out_of_range() -> None:
        require_int(600, "Лимит", minimum=1, maximum=500)

    def wrong_format() -> None:
        require_url("ftp://example.com")

    def missing_object() -> None:
        raise NotFoundError("Трек не найден в результатах поиска")

    def insufficient_rights() -> None:
        raise AccessError("Недостаточно прав для выполнения операции")

    def external_error() -> None:
        with tempfile.TemporaryDirectory() as folder:
            file_path = Path(folder) / "file.txt"
            file_path.write_text("data", encoding="utf-8")
            ensure_writable_dir(file_path)

    def artificial() -> None:
        raise MuzaError("искусственно вызванное исключение")

    scenarios = (
        ("EX-01 пустые данные", empty_data),
        ("EX-02 неверный тип", wrong_type),
        ("EX-03 вне диапазона", out_of_range),
        ("EX-04 неверный формат", wrong_format),
        ("EX-05 отсутствующий объект", missing_object),
        ("EX-06 недостаточно прав", insufficient_rights),
        ("EX-07 внешний компонент", external_error),
        ("EX-08 искусственное исключение", artificial),
    )

    for name, action in scenarios:
        try:
            action()
        except MuzaError as exc:
            logger.warning(
                "scenario=%s type=%s message=%s",
                name,
                type(exc).__name__,
                exc.user_text(),
            )
            print(f"{name}: {exc.user_text()}")

    try:
        bridge.download_track({"id": "unknown"}, Path("."))
    except MuzaError as exc:
        logger.error("bridge error: type=%s message=%s", type(exc).__name__, exc.user_text())
        print(f"bridge: {exc.user_text()}")

    print("log:", log_path(log_folder))
    shutdown_logging()


if __name__ == "__main__":
    main()
