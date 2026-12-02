import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rintroflix import m3u


class PlaylistBoundsTests(unittest.TestCase):
    def test_accepts_supported_stream_schemes_and_rejects_file_urls(self):
        playlist = m3u.parse_m3u(
            "#EXTM3U\n"
            "#EXTINF:-1,HTTPS channel\nhttps://example.org/live.m3u8\n"
            "#EXTINF:-1,UDP channel\nudp://239.1.1.1:1234\n"
            "#EXTINF:-1,Local file\nfile:///etc/passwd\n"
        )
        self.assertEqual([item.name for item in playlist.channels], ["HTTPS channel", "UDP channel"])

    def test_invalid_ports_are_rejected_for_stream_epg_and_logo_urls(self):
        playlist = m3u.parse_m3u(
            '#EXTM3U url-tvg="https://example.org:99999/epg.xml"\\n'
            '#EXTINF:-1 tvg-logo="https://example.org:99999/logo.png",Bad channel\\n'
            'https://example.org:99999/live.m3u8\\n'
        )
        self.assertEqual(playlist.epg_urls, [])
        self.assertEqual(playlist.channels, [])

    def test_epg_sources_are_http_only_deduplicated_and_bounded(self):
        with patch.object(m3u, "MAX_EPG_URLS", 2):
            playlist = m3u.parse_m3u(
                '#EXTM3U url-tvg="https://one.example/epg.xml,javascript://bad,'
                'https://one.example/epg.xml,http://two.example/guide.xml,'
                'https://three.example/guide.xml"\n'
                "#EXTINF:-1,Channel\nhttps://example.org/live.m3u8\n"
            )
        self.assertEqual(
            playlist.epg_urls,
            ["https://one.example/epg.xml", "http://two.example/guide.xml"],
        )

    def test_logo_is_not_kept_when_it_is_not_http(self):
        playlist = m3u.parse_m3u(
            '#EXTM3U\n#EXTINF:-1 tvg-logo="file:///tmp/logo.png",Channel\n'
            "https://example.org/live.m3u8\n"
        )
        self.assertEqual(playlist.channels[0].logo, "")

    def test_json_headers_reject_control_characters_and_oversized_values(self):
        with patch.object(m3u, "MAX_HEADER_VALUE", 8):
            playlist = m3u.parse_m3u(
                '#EXTM3U\n#EXTINF:-1,Channel\n'
                '#EXTHTTP: {"X-Good":"safe","X-Bad":"bad\\r\\nInjected",'
                '"X-Long":"123456789"}\n'
                "https://example.org/live.m3u8\n"
            )
        self.assertEqual(playlist.channels[0].opts["headers"], {"X-Good": "safe"})

    def test_header_count_is_bounded(self):
        with patch.object(m3u, "MAX_HEADERS", 1):
            playlist = m3u.parse_m3u(
                '#EXTM3U\n#EXTINF:-1,Channel\n'
                '#EXTHTTP: {"X-One":"1","X-Two":"2"}\n'
                "https://example.org/live.m3u8\n"
            )
        self.assertEqual(len(playlist.channels[0].opts["headers"]), 1)

    def test_byte_limit_applies_to_bytes_and_strings(self):
        with patch.object(m3u, "MAX_PLAYLIST_BYTES", 8):
            with self.assertRaisesRegex(ValueError, "byte limit"):
                m3u.parse_m3u(b"#EXTM3U\n123")
            with self.assertRaisesRegex(ValueError, "byte limit"):
                m3u.parse_m3u("#EXTM3U\n12345")

    def test_line_and_channel_limits_are_enforced(self):
        with patch.object(m3u, "MAX_LINE_CHARS", 12):
            with self.assertRaisesRegex(ValueError, "line"):
                m3u.parse_m3u("#EXTM3U\n#EXTINF:-1,This line is too long\n")
        content = (
            "#EXTM3U\n"
            "#EXTINF:-1,One\nhttps://example.org/one.m3u8\n"
            "#EXTINF:-1,Two\nhttps://example.org/two.m3u8\n"
        )
        with patch.object(m3u, "MAX_CHANNELS", 1):
            with self.assertRaisesRegex(ValueError, "channel limit"):
                m3u.parse_m3u(content)

    def test_remote_playlist_fetch_uses_parser_byte_budget(self):
        payload = b"#EXTM3U\n#EXTINF:-1,Channel\nhttps://example.org/live.m3u8\n"
        with patch("rintroflix.net.fetch_bytes", return_value=payload) as fetch:
            result = m3u.load_playlist(
                {"type": "url", "source": "https://example.org/list.m3u"}
            )
        self.assertEqual(len(result.channels), 1)
        fetch.assert_called_once_with(
            "https://example.org/list.m3u",
            None,
            max_bytes=m3u.MAX_PLAYLIST_BYTES,
        )

    def test_local_playlist_is_read_with_a_bounded_read(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "large.m3u"
            path.write_bytes(b"#EXTM3U\n123456")
            with patch.object(m3u, "MAX_PLAYLIST_BYTES", 8):
                with self.assertRaisesRegex(ValueError, "byte limit"):
                    m3u.load_playlist({"type": "file", "source": str(path)})


    def test_stream_epg_and_logo_urls_reject_embedded_controls(self):
        playlist = m3u.parse_m3u(
            '#EXTM3U url-tvg="https://example.org/epg.xml\u202e"\n'
            '#EXTINF:-1 tvg-logo="https://example.org/logo.png\tbad",Channel\n'
            'https://example.org/live.m3u8\x00bad\n'
        )
        self.assertEqual(playlist.epg_urls, [])
        self.assertEqual(playlist.channels, [])

if __name__ == "__main__":
    unittest.main()
