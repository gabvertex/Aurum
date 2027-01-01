import hashlib
import threading

import pytest
import requests

import desktop
import release
import settings


def fixture_data(tag="v1.10.0"):
    return dict(tag_name=tag, prerelease=False, draft=False, assets=[
        dict(name="Aurum-Windows-x64.exe", state="uploaded", size=3,
             digest="sha256:" + hashlib.sha256(b"abc").hexdigest(), browser_download_url="https://invalid.invalid")
    ])


def test_select():
    name = release.package("Windows", "AMD64")
    data = fixture_data()
    assert release.select(data, "1.9.9", name)[:2] == ("v1.10.0", name)
    assert release.select(data, "1.10.0", name) is None
    assert release.select(data, "2.0.0", name) is None
    for key in ["draft", "prerelease"]:
        assert release.select(dict(data, **{key: True}), "1.0.0", name) is None
    for tag in ["v2.0.0-beta", "v2.0.0/../etc", "2.0.0", "v2.0.01"]:
        with pytest.raises(ValueError):
            release.select(fixture_data(tag), "1.0.0", name)
    data["assets"][0]["digest"] = "md5:abc"
    with pytest.raises(ValueError):
        release.select(data, "1.0.0", name)
    assert release.package("Darwin", "arm64") == "Aurum-macOS-arm64.zip"
    assert release.package("Darwin", "x86_64") == "Aurum-macOS-x86_64.zip"
    assert release.package("Linux", "x86_64") == "Aurum-Linux-amd64.deb"
    assert release.package("Linux", "arm64") is None


@pytest.mark.parametrize("body", [b"abc", b"xyz", b"ab", b"abcdef"])
def test_verify_before_replace(body, tmp_path, monkeypatch):
    name = release.package("Windows", "AMD64")
    update = release.select(fixture_data(), "1.0.0", name)

    def fake(url, **kwargs):
        assert url == f"https://github.com/{release.REPO}/releases/download/v1.10.0/{name}"
        r = requests.Response()
        r.status_code = 200
        r._content = body
        r._content_consumed = True
        return r

    monkeypatch.setattr(requests, "get", fake)
    path = tmp_path / name
    path.write_bytes(b"old")
    if body == b"abc":
        assert release.download(update, tmp_path, lambda pct: None).read_bytes() == body
    else:
        with pytest.raises(ValueError):
            release.download(update, tmp_path, lambda pct: None)
        assert path.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [path]


def test_profile_preserved(tmp_path, monkeypatch):
    folder = tmp_path / "profile"
    desktop.prepare(folder)
    (folder / ".env").write_text("private")
    (folder / "config.local.yaml").write_text("symbols: [BTCUSD]")
    (folder / "trading.db").write_bytes(b"old")
    desktop.prepare(folder)
    monkeypatch.chdir(folder)
    monkeypatch.setattr(settings, "DESKTOP", True)
    assert settings.load(desktop.gui.HERE / "config.yaml")["symbols"] == ["BTCUSD"]
    assert (folder / ".env").read_text() == "private"
    assert (folder / "trading.db").read_bytes() == b"old"
    assert (settings.parameters() / "BTCUSD.json").exists()


def test_desktop_requires_local_origin_and_header(tmp_path):
    with desktop.gui.Server(("127.0.0.1", 0), desktop.DesktopHandler) as server:
        server.authority = f"127.0.0.1:{server.server_port}"
        server.updates = release.Updates(tmp_path, lambda: None)
        actions = []
        server.updates.start = lambda action, tag: actions.append((action, tag))
        url = "http://" + server.authority
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            path = url + "/api/desktop/install"
            for headers in [{}, {"Origin": url}, {"X-Aurum": "desktop", "Origin": "https://example.org"},
                            {"Origin": url, "Host": "invalid", "X-Aurum": "desktop"}]:
                assert requests.post(path, headers=headers, timeout=3).status_code == 403
            assert not actions
            headers = {"X-Aurum": "desktop", "Origin": url, "X-Aurum-Version": "v1.0.1"}
            assert requests.post(path, headers=headers, timeout=3).ok
            assert actions == [("install", "v1.0.1")]
        finally:
            server.shutdown()


def test_install_requires_the_confirmed_version(tmp_path, monkeypatch):
    updates = release.Updates(tmp_path, lambda: None)
    calls = []
    monkeypatch.setattr(threading.Thread, "start", lambda thread: calls.append(thread))
    updates.start("install", "v1.0.1")
    updates.pending = release.select(fixture_data("v1.0.2"), "1.0.0", "Aurum-Windows-x64.exe")
    updates.start("install", "v1.0.1")
    updates.start("install")
    assert not calls and not updates.status()["busy"]
    assert updates.status()["size"] == 3
    updates.start("install", "v1.0.2")
    updates.start("install", "v1.0.2")
    assert len(calls) == 1
