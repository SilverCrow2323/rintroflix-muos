# -*- coding: utf-8 -*-
"""Bounded M3U/M3U8 parser with per-channel HTTP headers and XMLTV discovery."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

ATTR_RE = re.compile(r'''([A-Za-z0-9_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s,]+))''')

MAX_PLAYLIST_BYTES = 4 * 1024 * 1024
MAX_CHANNELS = 5000
MAX_LINE_CHARS = 8192
MAX_EPG_URLS = 16
MAX_HEADERS = 32
MAX_HEADER_NAME = 128
MAX_HEADER_VALUE = 2048

STREAM_SCHEMES = frozenset(("http", "https", "rtmp", "rtsp", "udp"))
HTTP_SCHEMES = frozenset(("http", "https"))


def _attrs(line):
    return {
        match.group(1).lower(): next(
            (group for group in match.groups()[1:] if group is not None), ""
        )
        for match in ATTR_RE.finditer(line)
    }


def _has_url_host(value, schemes):
    raw = str(value).strip()
    if any(character.isspace() or unicodedata.category(character) in {"Cc", "Cf", "Cs"} for character in raw):
        return False
    try:
        parsed = urlparse(raw)
        parsed.port  # Force validation of malformed or out-of-range ports.
        return parsed.scheme.lower() in schemes and bool(parsed.hostname)
    except ValueError:
        return False


def _safe_header(key, value):
    key = str(key).strip()
    value = str(value).strip()
    if not key or len(key) > MAX_HEADER_NAME or len(value) > MAX_HEADER_VALUE:
        return None
    if any(ord(char) < 33 or ord(char) > 126 for char in key):
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        return None
    return key, value


def _store_header(pending, key, value):
    pair = _safe_header(key, value)
    if pair is None:
        return
    key, value = pair
    headers = pending["opts"]["headers"]
    existing = next(
        (name for name in headers if name.casefold() == key.casefold()), None
    )
    if existing is None and len(headers) >= MAX_HEADERS:
        return
    if existing is not None:
        del headers[existing]
    headers[key] = value


@dataclass
class Channel:
    name: str
    url: str
    tvg_id: str = ""
    tvg_name: str = ""
    logo: str = ""
    group: str = "Ungrouped"
    index: int = 0
    opts: dict = field(default_factory=dict)

    def epg_keys(self):
        values = [self.tvg_id, self.tvg_name, self.name]
        return [str(value).strip().casefold() for value in values if value and str(value).strip()]


class Playlist:
    def __init__(self):
        self.channels = []
        self.epg_urls = []
        self.groups = []

    def build_groups(self):
        seen = set()
        self.groups = []
        for channel in self.channels:
            if channel.group not in seen:
                seen.add(channel.group)
                self.groups.append(channel.group)


def _append_channel(playlist, channel):
    if len(playlist.channels) >= MAX_CHANNELS:
        raise ValueError("The playlist exceeds the configured channel limit.")
    playlist.channels.append(channel)


def parse_m3u(content):
    if isinstance(content, bytes):
        if len(content) > MAX_PLAYLIST_BYTES:
            raise ValueError("The playlist exceeds the configured byte limit.")
        content = content.decode("utf-8-sig", "replace")
    else:
        content = str(content)
        if len(content) > MAX_PLAYLIST_BYTES:
            raise ValueError("The playlist exceeds the configured byte limit.")
        if len(content.encode("utf-8", errors="replace")) > MAX_PLAYLIST_BYTES:
            raise ValueError("The playlist exceeds the configured byte limit.")

    content = content.lstrip("\ufeff")
    playlist = Playlist()
    pending = None

    for raw in content.splitlines():
        if len(raw) > MAX_LINE_CHARS:
            raise ValueError("The playlist contains a line that exceeds the configured limit.")
        line = raw.strip().lstrip("\ufeff")
        if not line:
            continue
        upper = line.upper()

        if upper.startswith("#EXTM3U"):
            attrs = _attrs(line)
            for key in ("url-tvg", "x-tvg-url", "tvg-url"):
                for url in attrs.get(key, "").split(","):
                    url = url.strip()
                    if (
                        url
                        and _has_url_host(url, HTTP_SCHEMES)
                        and url not in playlist.epg_urls
                        and len(playlist.epg_urls) < MAX_EPG_URLS
                    ):
                        playlist.epg_urls.append(url)
            continue

        if upper.startswith("#EXTINF"):
            attrs = _attrs(line)
            name = line.split(",", 1)[1].strip() if "," in line else ""
            logo = attrs.get("tvg-logo", "").strip()
            pending = {
                "name": name or attrs.get("tvg-name") or "Channel",
                "tvg_id": attrs.get("tvg-id", ""),
                "tvg_name": attrs.get("tvg-name", ""),
                "logo": logo if _has_url_host(logo, HTTP_SCHEMES) else "",
                "group": attrs.get("group-title", "Ungrouped"),
                "opts": {"headers": {}},
            }
            continue

        if pending is None:
            if _has_url_host(line, STREAM_SCHEMES):
                label = urlparse(line).path.rsplit("/", 1)[-1] or "Channel %d" % (
                    len(playlist.channels) + 1
                )
                _append_channel(
                    playlist,
                    Channel(label, line, index=len(playlist.channels)),
                )
            continue

        if upper.startswith("#EXTVLCOPT:"):
            value = line.split(":", 1)[1]
            if "=" in value:
                key, val = value.split("=", 1)
                key, val = key.strip().lower(), val.strip()
                if key == "http-user-agent":
                    pair = _safe_header("User-Agent", val)
                    if pair:
                        pending["opts"]["user-agent"] = pair[1]
                elif key in ("http-referrer", "http-referer"):
                    pair = _safe_header("Referer", val)
                    if pair:
                        pending["opts"]["referrer"] = pair[1]
                elif key == "http-origin":
                    pair = _safe_header("Origin", val)
                    if pair:
                        pending["opts"]["origin"] = pair[1]
                elif key.startswith("http-header-"):
                    _store_header(pending, key[12:], val)
            continue

        if upper.startswith("#EXTHTTP:"):
            try:
                headers = json.loads(line.split(":", 1)[1])
                if isinstance(headers, dict):
                    for key, value in headers.items():
                        if isinstance(key, str) and isinstance(value, str):
                            _store_header(pending, key, value)
            except (ValueError, TypeError):
                pass
            continue

        if line.startswith("#"):
            continue

        if _has_url_host(line, STREAM_SCHEMES):
            opts = pending.get("opts", {})
            if not opts.get("headers"):
                opts.pop("headers", None)
            _append_channel(
                playlist,
                Channel(
                    pending["name"],
                    line,
                    pending["tvg_id"],
                    pending["tvg_name"],
                    pending["logo"],
                    pending["group"] or "Ungrouped",
                    len(playlist.channels),
                    opts,
                ),
            )
        pending = None

    playlist.build_groups()
    return playlist


def load_playlist(entry, user_agent=None):
    if entry.get("type") == "url":
        from .net import fetch_bytes
        data = fetch_bytes(
            entry["source"],
            user_agent,
            max_bytes=MAX_PLAYLIST_BYTES,
        )
    else:
        path = Path(entry["source"])
        with path.open("rb") as stream:
            data = stream.read(MAX_PLAYLIST_BYTES + 1)
        if len(data) > MAX_PLAYLIST_BYTES:
            raise ValueError("The playlist exceeds the configured byte limit.")

    result = parse_m3u(data)
    if not result.channels:
        raise ValueError("The playlist does not contain any recognised channels.")
    return result
