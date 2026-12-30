import logging
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from yt_dlp import YoutubeDL

from scdl import scdl, utils


@pytest.mark.parametrize("token_source", ["config", "cli", "override"])
def test_debug_redacts_credentials(
    token_source: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture,
) -> None:
    token = "dummy-oauth-token-for-regression"
    override = "dummy-override-password-for-regression"
    config_dir = tmp_path / "scdl"
    config_dir.mkdir()
    config = config_dir / "scdl.cfg"
    config.write_text(
        f"[scdl]\nauth_token = {token if token_source != 'cli' else ''}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    args = ["scdl", "-l", "https://example.invalid/track", "--debug"]
    if token_source == "cli":
        args += ["--auth-token", token]
    if token_source == "override":
        args += ["--yt-dlp-args", f"--username oauth --password {override}"]
    monkeypatch.setattr(sys, "argv", args)

    client = Mock(client_id=None, auth_token=token)
    client.is_client_id_valid.return_value = True
    client.is_auth_token_valid.return_value = True
    monkeypatch.setattr(scdl, "SoundCloud", Mock(return_value=client))

    # Keep the real parameter parsing and YoutubeDL header logging; no downloads.
    actual_password = override if token_source == "override" else token
    received_passwords = []

    def download(ydl, url):
        assert url == "https://example.invalid/track"
        received_passwords.append(ydl.params["password"])
        return 0

    monkeypatch.setattr(YoutubeDL, "download", download)
    monkeypatch.setattr(scdl.logger, "handlers", [])
    with caplog.at_level(logging.DEBUG, logger=scdl.logger.name):
        scdl._main()
    captured = capsys.readouterr()
    logs = caplog.text + captured.out + captured.err
    assert received_passwords == [actual_password]
    assert "yt-dlp args:" in logs
    assert "params:" in logs
    assert token not in logs
    assert override not in logs


def test_redacting_logger_preserves_info_messages(caplog: pytest.LogCaptureFixture) -> None:
    underlying = utils.YTLogger("backend-progress-test", logging.INFO)
    # Direct Logger instances are not registered with the root automatically.
    underlying.addHandler(caplog.handler)
    adapter = utils.CredentialRedactingLogger(underlying, ["dummy-secret"])
    adapter.debug("Download progress: dummy-secret")
    adapter.debug("[debug] dummy-secret")
    assert "Download progress: PRIVATE" in caplog.text
    assert "dummy-secret" not in caplog.text
    assert "[debug]" not in caplog.text
