from __future__ import annotations

import sys
from email.message import Message
from io import BytesIO
from unittest.mock import MagicMock
from urllib.error import HTTPError, URLError

import pytest

from scdl import scdl

SHORT_URL = "https://on.soundcloud.com/example-short-id"
TRACK_URL = "https://soundcloud.com/example-user/example-track?secret_token=example"
PROFILE_URL = "https://soundcloud.com/example-user"
PLAYLIST_URL = f"{PROFILE_URL}/sets/example-playlist"


@pytest.mark.parametrize(
    ("url", "destination", "flags", "expected"),
    [
        (SHORT_URL, TRACK_URL, [], TRACK_URL),
        (SHORT_URL, PROFILE_URL, ["-t"], f"{PROFILE_URL}/tracks"),
        (SHORT_URL, f"{PROFILE_URL}?ref=share", ["-t"], f"{PROFILE_URL}/tracks?ref=share"),
        (SHORT_URL, PLAYLIST_URL, [], PLAYLIST_URL),
        (TRACK_URL, None, [], TRACK_URL),
    ],
)
def test_share_url_cli(tmp_path, monkeypatch, url, destination, flags, expected):
    opener = MagicMock()
    if destination:
        headers = Message()
        headers["Location"] = destination
        opener.open.side_effect = HTTPError(url, 302, "Found", headers, BytesIO())
    make_opener = MagicMock(return_value=opener)
    monkeypatch.setattr("urllib.request.build_opener", make_opener)
    client = MagicMock(client_id="test-client", auth_token=None)
    client.is_client_id_valid.return_value = True
    monkeypatch.setattr(scdl, "SoundCloud", MagicMock(return_value=client))
    ydl = MagicMock()
    make_ydl = MagicMock(return_value=ydl)
    monkeypatch.setattr(scdl, "YoutubeDL", make_ydl)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["scdl", "-l", url, "--path", str(tmp_path), *flags])

    scdl._main()

    make_ydl.assert_called_once()
    assert make_ydl.call_args.args[0]["allowed_extractors"] == ["soundcloud.*"]
    ydl.__enter__.return_value.download.assert_called_once_with(expected)
    if destination:
        assert opener.open.call_args.args[0].full_url == url
        assert opener.open.call_count == 1
        assert make_opener.call_args.args[0].redirect_request(None, None, 302, None, None, destination) is None
    else:
        make_opener.assert_not_called()


@pytest.mark.parametrize(
    "destination",
    ["https://soundcloud.com.example.invalid/", "https://soundcloud.com@localhost/", "http://soundcloud.com/", ""],
)
def test_reject_non_soundcloud_redirect(monkeypatch, destination):
    headers = Message()
    headers["Location"] = destination
    opener = MagicMock()
    opener.open.side_effect = HTTPError(SHORT_URL, 302, "Found", headers, BytesIO())
    monkeypatch.setattr("urllib.request.build_opener", MagicMock(return_value=opener))

    with pytest.raises(ValueError, match="SoundCloud"):
        scdl._resolve_share_url(SHORT_URL)
    assert opener.open.call_count == 1



def test_failed_share_request(monkeypatch):
    opener = MagicMock()
    opener.open.side_effect = URLError("mock connection error")
    monkeypatch.setattr("urllib.request.build_opener", MagicMock(return_value=opener))

    with pytest.raises(ValueError, match="Could not resolve SoundCloud share link"):
        scdl._resolve_share_url(SHORT_URL)
