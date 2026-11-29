from __future__ import annotations

import http.server
import logging
import socketserver
import tempfile
import threading
from pathlib import Path

from muza.config import Settings
from muza.core.models import Track
from muza.downloader import Downloader
from muza.logging_setup import log_path, setup_logging, shutdown_logging
from muza.storage.db import History


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/missing"):
            self.send_response(404)
            self.end_headers()
            return
        body = b"ID3" + b"\0" * 4096
        self.send_response(200)
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args) -> None:
        pass


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        log_folder = Path(__file__).resolve().parent / "logs-demo"
        log_path(log_folder).unlink(missing_ok=True)
        settings = Settings(
            music_dir=root / "music",
            db_path=root / "history.db",
            workers=1,
            retries=1,
            log_dir=log_folder,
        )
        setup_logging(settings, component="log-demo")
        logging.getLogger("muza.demo").info(
            "redaction check: token=%s client_id=%s",
            "secret-value",
            "abc123",
        )

        server = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_address[1]

        good = Track(
            provider="demo",
            provider_id="good-1",
            title="Good track",
            artists=["Demo artist"],
            stream_url=f"http://127.0.0.1:{port}/good.mp3",
        )
        bad = Track(
            provider="demo",
            provider_id="bad-1",
            title="Missing track",
            artists=["Demo artist"],
            stream_url=f"http://127.0.0.1:{port}/missing.mp3",
        )

        history = History(settings.db_path)
        try:
            results = Downloader(settings, history).download(
                [good, bad], out_dir=root / "music"
            )
        finally:
            history.close()
            server.shutdown()

        for result in results:
            print(result.track.title, result.status, result.error or result.path)

        print("log:", log_path(settings.log_dir))
        shutdown_logging()


if __name__ == "__main__":
    main()
