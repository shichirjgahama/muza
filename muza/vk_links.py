from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

TRACK_PATH = re.compile(
    r"/audio(?P<owner>-?\d+)_(?P<id>\d+)(?:_(?P<key>[0-9a-fA-F]{6,}))?"
)
PLAYLIST_PATH = re.compile(
    r"/music/(?:playlist|album)/(?P<owner>-?\d+)_(?P<id>\d+)"
    r"(?:_(?P<key>[0-9a-fA-F]{6,}))?"
)
TRACK_Z = re.compile(
    r"[?&]z=audio_?(?P<owner>-?\d+)_(?P<id>\d+)(?:_(?P<key>[0-9a-fA-F]{6,}))?"
)
PLAYLIST_Z = re.compile(
    r"[?&]z=audio_playlist(?P<owner>-?\d+)_(?P<id>\d+)"
    r"(?:_(?P<key>[0-9a-fA-F]{6,}))?"
)
BARE_ID = re.compile(r"^-?\d+_\d+(?:_[0-9a-fA-F]{6,})?$")

KINDS = ("track", "playlist", "my")
VK_HOSTS = ("vk.com", "vk.ru")
DOMAIN_START = re.compile(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/|$)")


def _is_vk_host(host: str) -> bool:
    name = host.lower().split(":")[0]
    return any(name == base or name.endswith("." + base) for base in VK_HOSTS)


@dataclass(frozen=True)
class VkRef:
    kind: str
    owner_id: int | None = None
    item_id: int | None = None
    access_key: str | None = None

    @property
    def audios_param(self) -> str:

        parts = [str(self.owner_id), str(self.item_id)]
        if self.access_key:
            parts.append(self.access_key)
        return "_".join(parts)


def _ref(kind: str, match: re.Match) -> VkRef:
    return VkRef(
        kind=kind,
        owner_id=int(match.group("owner")),
        item_id=int(match.group("id")),
        access_key=match.groupdict().get("key") or None,
    )


def _bare(text: str, kind: str) -> VkRef | None:
    if kind not in {"track", "playlist"} or not BARE_ID.match(text):
        return None
    owner, item, *rest = text.split("_")
    return VkRef(
        kind=kind,
        owner_id=int(owner),
        item_id=int(item),
        access_key=rest[0] if rest else None,
    )


def parse(text: str, kind: str | None = None) -> VkRef | None:

    raw = (text or "").strip()
    if not raw:
        return None

    bare = _bare(raw, kind or "")
    if bare is not None:
        return bare

    if "://" not in raw and re.match(r"^(?:m\.)?vk\.(?:com|ru)/", raw):
        raw = "https://" + raw

    parsed = urlparse(raw)
    if parsed.netloc and not _is_vk_host(parsed.netloc):
        return None
    if not parsed.scheme and DOMAIN_START.match(raw):
        return None

    playlist = PLAYLIST_PATH.search(raw) or PLAYLIST_Z.search(raw)
    if playlist:
        return _ref("playlist", playlist)

    track = TRACK_PATH.search(raw) or TRACK_Z.search(raw)
    if track:
        return _ref("track", track)

    if "vk.com" in raw or "vk.ru" in raw:

        if re.search(r"vk\.(?:com|ru)/(?:audio|music|audios)(?:[/?#]|$)", raw):
            return VkRef("my")

    return None
