from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
)
from rich.table import Table

from . import __version__, providers
from .config import Settings
from .core.models import DownloadResult, Track
from .core.provider import ProviderError, available_providers, create_provider
from .downloader import Downloader
from .errors import MuzaError
from .logging_setup import setup_logging, shutdown_logging
from .storage.db import History
from .validation import (
    require_int,
    require_text,
    validate_search,
    validate_settings,
    validate_track,
)
from .vk_links import VkRef, parse as parse_link

logger = logging.getLogger(__name__)


def _setup_console() -> None:

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="muza",
        description="Загрузчик музыки: поиск и сохранение файлов с разных источников.",
    )
    parser.add_argument("--version", action="version", version=f"muza {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("providers", help="показать доступные источники")

    search = sub.add_parser("search", help="найти треки")
    search.add_argument("query", help="что искать")
    search.add_argument("-p", "--provider", action="append", help="источник (можно несколько)")
    search.add_argument("-n", "--limit", type=int, default=10, help="сколько на источник")
    search.add_argument("--json", action="store_true", help="вывод в JSON Lines")

    get = sub.add_parser("get", help="найти и скачать треки")
    get.add_argument("query", help="что искать")
    get.add_argument("-p", "--provider", action="append", help="источник (можно несколько)")
    get.add_argument("-n", "--limit", type=int, default=5, help="сколько на источник")
    get.add_argument("-o", "--out", type=Path, help="папка для загрузки")
    get.add_argument("-y", "--yes", action="store_true", help="скачать всё без вопросов")
    get.add_argument("--force", action="store_true", help="перекачать уже скачанное")
    get.add_argument("--json", action="store_true", help="вывод в JSON Lines")

    history = sub.add_parser("history", help="история загрузок")
    history.add_argument("-n", "--limit", type=int, default=20)

    vk = sub.add_parser("vk", help="VK Музыка: своя библиотека и чужие плейлисты")
    vk_sub = vk.add_subparsers(dest="vk_command", required=True)
    for name, help_text, target in (
        ("my", "своя библиотека («Моя музыка»)", False),
        ("playlist", "плейлист по ссылке или id", True),
        ("track", "один трек по ссылке или id", True),
    ):
        item = vk_sub.add_parser(name, help=help_text)
        if target:
            item.add_argument("target", help="ссылка или id вида owner_id_playlist_id")
        item.add_argument("-n", "--limit", type=int, default=100, help="сколько треков взять")
        item.add_argument("--offset", type=int, default=0, help="с какого места начать")
        item.add_argument("-o", "--out", type=Path, help="папка для загрузки")
        item.add_argument("-y", "--yes", action="store_true", help="скачать всё без вопросов")
        item.add_argument("--force", action="store_true", help="перекачать уже скачанное")
        item.add_argument("--json", action="store_true", help="вывод в JSON Lines")
        item.add_argument(
            "--list-only", action="store_true", help="только показать, не скачивать"
        )

    yandex = sub.add_parser("yandex", help="Яндекс Музыка: ссылка или поиск через свой токен")
    yandex.add_argument("target", help="ссылка на трек, альбом, плейлист или запрос")
    yandex.add_argument("-n", "--limit", type=int, default=50, help="сколько треков взять")
    yandex.add_argument("-o", "--out", type=Path, help="папка для загрузки")
    yandex.add_argument("-y", "--yes", action="store_true", help="скачать всё без вопросов")
    yandex.add_argument("--force", action="store_true", help="перекачать уже скачанное")
    yandex.add_argument("--json", action="store_true", help="вывод в JSON Lines")
    yandex.add_argument(
        "--list-only", action="store_true", help="только показать, не скачивать"
    )

    web = sub.add_parser("web", help="локальная веб-панель для тестирования")
    web.add_argument("--host", default="127.0.0.1", help="адрес (по умолчанию только локально)")
    web.add_argument("--port", type=int, default=8000)
    web.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    web.add_argument(
        "--reload", action="store_true", help="перезапускать сервер при изменении кода"
    )

    sub.add_parser("desktop", help="десктопный менеджер загрузок на PySide6")

    return parser


def main(argv: list[str] | None = None) -> int:
    _setup_console()
    parser = _build_parser()
    args = parser.parse_args(argv)
    settings = Settings()
    console = Console()
    setup_logging(settings, component="cli")
    logger.info(
        "application started: command=%s argv=%s",
        args.command,
        " ".join(argv if argv is not None else sys.argv[1:]),
    )

    try:
        validate_settings(settings)
        if args.command == "providers":
            return _cmd_providers(settings, console)
        if args.command == "search":
            return _cmd_search(settings, console, args)
        if args.command == "get":
            return _cmd_get(settings, console, args)
        if args.command == "history":
            return _cmd_history(settings, console, args)
        if args.command == "vk":
            return _cmd_vk(settings, console, args)
        if args.command == "yandex":
            return _cmd_yandex(settings, console, args)
        if args.command == "web":
            return _cmd_web(console, args)
        if args.command == "desktop":
            return _cmd_desktop(console)
    except MuzaError as exc:
        logger.warning("application error: type=%s message=%s", type(exc).__name__, exc)
        if exc.detail is not None:
            logger.error("error detail: %s", exc.detail)
        console.print(f"[bold red]{exc.user_text()}[/]")
        return 1
    except KeyboardInterrupt:
        logger.warning("interrupted by user")
        console.print("\n[yellow]Прервано[/]")
        return 130
    except Exception as exc:
        logger.exception("unhandled error")
        console.print(f"[bold red]Непредвиденная ошибка:[/] {exc}")
        return 1
    finally:
        logger.info("application stopped: command=%s", args.command)
        shutdown_logging()

    parser.print_help()
    return 2


def _cmd_providers(settings: Settings, console: Console) -> int:
    table = Table(title="Источники музыки", header_style="bold")
    table.add_column("Имя")
    table.add_column("Название")
    table.add_column("Статус")

    total = 0
    available = 0
    for name, cls in sorted(available_providers().items()):
        ok, reason = cls.is_available(settings)
        total += 1
        available += int(ok)
        status = "[green]доступен[/]" if ok else f"[yellow]нужна настройка: {reason}[/]"
        table.add_row(name, cls.title, status)

    console.print(table)
    logger.info("providers listed: total=%d available=%d", total, available)
    return 0


def _cmd_search(settings: Settings, console: Console, args: argparse.Namespace) -> int:
    tracks = _search_tracks(console, settings, args.query, args.provider, args.limit)
    if not tracks:
        console.print("[yellow]Ничего не найдено[/]")
        return 0

    if args.json:
        for track in tracks:
            print(json.dumps(track.to_dict(), ensure_ascii=False))
    else:
        _print_tracks(console, tracks)
    return 0


def _cmd_get(settings: Settings, console: Console, args: argparse.Namespace) -> int:
    tracks = _search_tracks(console, settings, args.query, args.provider, args.limit)
    return _run_download(console, settings, args, tracks)


def _cmd_vk(settings: Settings, console: Console, args: argparse.Namespace) -> int:

    provider = create_provider("vk", settings)

    if args.vk_command == "my":
        resolved = provider.resolve_ref(VkRef("my"), limit=args.limit, offset=args.offset)
    else:
        target = require_text(args.target, "Ссылка или id", max_length=300)
        ref = parse_link(target, kind=args.vk_command)
        if ref is None:
            console.print(f"[red]Не понимаю «{target}»[/]")
            console.print(
                "[dim]Ожидается ссылка или id вида "
                "331822730_109_bf235cfc6dfd4356c0[/]"
            )
            return 2
        resolved = provider.resolve_ref(ref, limit=args.limit, offset=args.offset)

    console.print(
        f"[dim]VK · {resolved.title or '-'}: показано {len(resolved.tracks)} "
        f"из {resolved.total}[/]"
    )
    if not resolved.tracks:
        console.print("[yellow]Ничего не найдено[/]")
        return 0

    if args.list_only:
        _print_tracks(console, resolved.tracks)
        return 0

    return _run_download(console, settings, args, resolved.tracks)


def _cmd_yandex(settings: Settings, console: Console, args: argparse.Namespace) -> int:

    from .providers.yandex import parse_link as parse_yandex_link

    target = require_text(args.target, "Ссылка или запрос", max_length=300)
    provider = create_provider("yandex", settings)
    if parse_yandex_link(target) is None:
        tracks = provider.search(target, limit=args.limit)
        console.print(f"[dim]Яндекс Музыка · поиск: {len(tracks)} треков[/]")
    else:
        resolved = provider.resolve_collection(target, limit=args.limit)
        tracks = resolved.tracks
        console.print(
            f"[dim]Яндекс Музыка · {resolved.kind} «{resolved.title or '-'}»: "
            f"показано {len(tracks)} из {resolved.total}[/]"
        )

    if not tracks:
        console.print("[yellow]Ничего не найдено[/]")
        return 0

    without_url = sum(1 for track in tracks if not track.stream_url)
    if without_url:
        console.print(
            f"[yellow]Внимание: у {without_url} из {len(tracks)} треков нет прямой "
            "ссылки на MP3. Возможно, нужна подписка Плюс или регион недоступен.[/]"
        )

    if args.list_only:
        _print_tracks(console, tracks)
        return 0
    return _run_download(console, settings, args, tracks)


def _run_download(
    console: Console,
    settings: Settings,
    args: argparse.Namespace,
    tracks: list[Track],
) -> int:

    if not tracks:
        console.print("[yellow]Ничего не найдено[/]")
        return 0

    if args.json or args.yes:
        selected = tracks
    else:
        _print_tracks(console, tracks)
        selected = [tracks[i] for i in _ask_selection(len(tracks))]

    if not selected:
        console.print("Отменено")
        return 0

    valid: list[Track] = []
    for track in selected:
        try:
            validate_track(track)
        except MuzaError as exc:
            logger.warning(
                "track rejected: provider=%s id=%s error=%s",
                track.provider,
                track.provider_id,
                exc,
            )
            console.print(f"[yellow]![/] {exc.user_text()}: {track.title}")
            continue
        valid.append(track)
    selected = valid
    if not selected:
        console.print("Нет треков, пригодных для загрузки")
        return 1

    logger.info(
        "download requested: tracks=%d out=%s force=%s",
        len(selected),
        args.out,
        args.force,
    )
    history = History(settings.db_path)
    downloader = Downloader(settings, history)
    try:
        if args.json:
            results = downloader.download(selected, out_dir=args.out, force=args.force)
            for result in results:
                print(
                    json.dumps(
                        {
                            "status": result.status,
                            "provider": result.track.provider,
                            "artist": result.track.artist,
                            "title": result.track.title,
                            "file": str(result.path) if result.path else None,
                            "error": result.error,
                        },
                        ensure_ascii=False,
                    )
                )
        else:
            results = _download_with_progress(
                console, downloader, selected, args.out, args.force
            )
            _print_results(console, results)
    finally:
        history.close()

    failed = sum(1 for result in results if not result.ok)
    logger.info("download finished: total=%d failed=%d", len(results), failed)
    return 0 if all(result.ok for result in results) else 1


def _cmd_history(settings: Settings, console: Console, args: argparse.Namespace) -> int:
    limit = require_int(args.limit, "Лимит", minimum=1, maximum=200)
    history = History(settings.db_path)
    try:
        rows = history.recent(limit)
        stats = history.stats()
    finally:
        history.close()

    if not rows:
        console.print("История пуста")
        return 0

    table = Table(title="История загрузок", header_style="bold")
    table.add_column("Статус")
    table.add_column("Источник")
    table.add_column("Исполнитель")
    table.add_column("Название")
    table.add_column("Файл", overflow="fold")

    for row in rows:
        status = {
            "done": "[green]скачан[/]",
            "failed": "[red]ошибка[/]",
        }.get(row["status"], row["status"])
        table.add_row(
            status,
            row["provider"],
            row["artist"] or "",
            row["title"] or "",
            row["path"] or row["error"] or "",
        )

    console.print(table)
    summary = ", ".join(f"{key}: {value}" for key, value in sorted(stats.items()))
    console.print(f"Всего записей, {sum(stats.values())} ({summary})")
    logger.info("history shown: rows=%d total=%d", len(rows), sum(stats.values()))
    return 0


def _cmd_desktop(console: Console) -> int:

    try:
        import PySide6
    except ImportError:
        console.print(
            "[red]Нет PySide6.[/] Установите: "
            "[bold]python -m pip install -e \".[desktop]\"[/]"
        )
        return 1

    import os
    import subprocess

    root = Path(__file__).resolve().parent.parent
    script = root / "desktop" / "main.py"
    env = dict(os.environ)
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.call(
        [sys.executable, str(script)], cwd=str(script.parent), env=env
    )


def _cmd_web(console: Console, args: argparse.Namespace) -> int:

    try:
        import uvicorn
    except ImportError:
        console.print(
            "[red]Нет fastapi/uvicorn.[/] Установите: "
            "[bold]python -m pip install fastapi uvicorn[/]"
        )
        return 1

    from .web.app import create_app

    url = f"http://{args.host}:{args.port}"
    console.print(f"[bold]Панель:[/] {url}  [dim](Ctrl+C, остановить)[/]")

    if not args.no_browser:
        import threading
        import webbrowser

        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    if args.reload:
        uvicorn.run(
            "muza.web.app:create_app",
            factory=True,
            host=args.host,
            port=args.port,
            log_level="warning",
            reload=True,
        )
    else:
        uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")
    return 0


def _search_tracks(
    console: Console,
    settings: Settings,
    query: str,
    provider_names: list[str] | None,
    limit: int,
) -> list[Track]:
    query, limit = validate_search(query, limit)

    ref = parse_link(query)
    if ref is not None and (not provider_names or "vk" in provider_names):
        try:
            provider = create_provider("vk", settings)
            resolved = provider.resolve_ref(ref, limit=max(limit, 100))
        except ProviderError as exc:
            console.print(f"[yellow]![/] {exc}")
            return []
        console.print(
            f"[dim]VK · {resolved.title or '-'}: показано {len(resolved.tracks)} "
            f"из {resolved.total}[/]"
        )
        return resolved.tracks

    names = provider_names or sorted(available_providers())
    tracks: list[Track] = []

    for name in names:
        try:
            provider = create_provider(name, settings)
        except ProviderError as exc:
            console.print(f"[yellow]![/] {exc}")
            continue
        try:
            found = provider.search(query, limit=limit)
        except ProviderError as exc:
            logger.warning("search failed: provider=%s error=%s", name, exc)
            console.print(f"[yellow]![/] {name}: {exc}")
            continue
        logger.debug(
            "search finished: provider=%s query=%r results=%d", name, query, len(found)
        )
        tracks.extend(found)

    logger.info(
        "search finished: query=%r providers=%s results=%d",
        query,
        ",".join(names),
        len(tracks),
    )
    return tracks


def _print_tracks(console: Console, tracks: list[Track]) -> None:
    table = Table(header_style="bold")
    table.add_column("#", justify="right")
    table.add_column("Источник")
    table.add_column("Исполнитель")
    table.add_column("Название")
    table.add_column("Время", justify="right")

    for index, track in enumerate(tracks, start=1):
        table.add_row(
            str(index), track.provider, track.artist, track.title, track.duration_str
        )
    console.print(table)


def _print_results(console: Console, results: list[DownloadResult]) -> None:
    labels = {
        "saved": "[green]скачан[/]",
        "exists": "[dim]уже есть[/]",
        "failed": "[red]ошибка[/]",
    }
    table = Table(title="Результат", header_style="bold")
    table.add_column("Статус")
    table.add_column("Исполнитель")
    table.add_column("Название")
    table.add_column("Файл / ошибка", overflow="fold")

    for result in results:
        table.add_row(
            labels.get(result.status, result.status),
            result.track.artist,
            result.track.title,
            str(result.path) if result.path else (result.error or ""),
        )
    console.print(table)

    saved = sum(1 for r in results if r.status == "saved")
    skipped = sum(1 for r in results if r.status == "exists")
    failed = sum(1 for r in results if r.status == "failed")
    console.print(f"Скачано: {saved} · уже было: {skipped} · ошибок: {failed}")


def _download_with_progress(
    console: Console,
    downloader: Downloader,
    tracks: list[Track],
    out_dir: Path | None,
    force: bool,
) -> list[DownloadResult]:
    progress = Progress(
        SpinnerColumn(),
        TextColumn("[bold]Загрузка[/]"),
        BarColumn(),
        MofNCompleteColumn(),
        TextColumn("{task.fields[current]}"),
        console=console,
    )
    with progress:
        task = progress.add_task("download", total=len(tracks), current="")

        def on_start(track: Track) -> None:
            progress.update(task, current=f"{track.artist}, {track.title}"[:70])

        def on_done(_result: DownloadResult) -> None:
            progress.advance(task)

        return downloader.download(
            tracks, out_dir=out_dir, force=force, on_start=on_start, on_done=on_done
        )


def _ask_selection(count: int) -> list[int]:
    try:
        raw = input("Что скачать? [1,3-5 / all / Enter, отмена]: ")
    except (EOFError, KeyboardInterrupt):
        return []
    return _parse_selection(raw, count)


def _parse_selection(raw: str, count: int) -> list[int]:
    raw = raw.strip().lower()
    if not raw:
        return []
    if raw in {"all", "a", "*", "все"}:
        return list(range(count))

    picked: set[int] = set()
    for part in re.split(r"[,\s]+", raw):
        if not part:
            continue
        if "-" in part:
            left, _, right = part.partition("-")
            try:
                start, end = int(left), int(right)
            except ValueError:
                continue
            start = max(1, start)
            end = min(count, end)
            for number in range(start, end + 1):
                picked.add(number - 1)
        else:
            try:
                number = int(part)
            except ValueError:
                continue
            if 1 <= number <= count:
                picked.add(number - 1)

    return sorted(picked)


if __name__ == "__main__":
    raise SystemExit(main())
