from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Track:

    provider: str
    provider_id: str
    title: str
    artists: list[str] = field(default_factory=list)
    album: str | None = None
    duration: int | None = None
    year: int | None = None
    track_number: int | None = None
    disc_number: int | None = None
    cover_url: str | None = None
    stream_url: str | None = None
    page_url: str | None = None
    ext: str = "mp3"

    is_hls: bool = False

    @property
    def key(self) -> str:

        return f"{self.provider}:{self.provider_id}"

    @property
    def artist(self) -> str:
        names = [a.strip() for a in self.artists if a and a.strip()]
        return ", ".join(names) or "Unknown artist"

    @property
    def duration_str(self) -> str:
        if not self.duration:
            return "--:--"
        minutes, seconds = divmod(int(self.duration), 60)
        return f"{minutes}:{seconds:02d}"

    def to_dict(self) -> dict:
        return asdict(self)

    def __str__(self) -> str:
        return f"[{self.provider}] {self.artist}, {self.title} ({self.duration_str})"


@dataclass
class DownloadResult:

    track: Track
    status: str
    path: object | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.status in {"saved", "exists"}
