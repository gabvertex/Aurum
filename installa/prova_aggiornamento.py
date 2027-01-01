"""Prova di aggiornamento riservata a una macchina temporanea di GitHub."""
import hashlib
import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def wait_state(version, timeout):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            with urlopen("http://127.0.0.1:8765/api/desktop", timeout=3) as response:
                state = json.load(response)
            if state != last:
                print(state)
                last = state
            if state["version"] == version:
                return
            if not state["busy"] and "non riuscito" in state["message"]:
                raise RuntimeError(state["message"])
        except OSError:
            pass  # porta chiusa durante il riavvio
        time.sleep(1)
    raise TimeoutError(f"Aurum {version} non raggiungibile, ultimo stato {last}")


def window(pw, version):
    end = time.monotonic() + 20
    tabs = []
    while time.monotonic() < end:
        try:
            with urlopen("http://127.0.0.1:9222/json/list", timeout=2) as response:
                tabs = json.load(response)
            if any(t["url"].rstrip("/") == "http://127.0.0.1:8765" for t in tabs):
                break
        except OSError:
            pass
        time.sleep(1)
    if any(t["url"].rstrip("/") == "http://127.0.0.1:8765" for t in tabs):
        print("Prova nella finestra nativa WebView2", version)
        browser = pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        page = next(p for ctx in browser.contexts for p in ctx.pages if p.url.rstrip("/") == "http://127.0.0.1:8765")
    else:
        print("WebView2 non collegabile, prova dell'interfaccia locale dell'app installata in Edge", version)
        browser = pw.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1350, "height": 890})
        page.goto("http://127.0.0.1:8765/", wait_until="domcontentloaded")
    expect(page.locator("#installata")).to_have_text("Aurum " + version, timeout=30000)
    page.locator("#desktop").screenshot(path=f"prova/avvio-{version}.png")
    return page


def process_id():
    command = "(Get-Process -Name Aurum -ErrorAction Stop).Id"
    return int(subprocess.check_output(["powershell", "-NoProfile", "-Command", command]))


def test_update():
    if os.getenv("TEST_RUNNER") != "github-hosted" or os.getenv("RUNNER_OS") != "Windows":
        raise RuntimeError("Questa prova richiede un runner Windows temporaneo di GitHub")
    previous = os.environ["PREVIOUS"]
    latest = Path("VERSION").read_text().strip()
    assert tuple(map(int, previous.split("."))) < tuple(map(int, latest.split(".")))
    profile = Path(os.environ["LOCALAPPDATA"]) / "Aurum" / "Profilo"
    profile.mkdir(parents=True, exist_ok=False)
    Path("prova").mkdir()
    files = {".env": "FONTE_DATI=online\n# profilo di prova\n",
             "config.local.yaml": "symbols: [BTCUSD]\n", "PAUSA": "pausa di prova"}
    for name, value in files.items():
        (profile / name).write_text(value)
    with sqlite3.connect(profile / "trading.db") as db:
        db.execute("create table prova(id integer primary key)")
        db.execute("insert into prova values (101)")
    db.close()

    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--remote-debugging-port=9222"
    setup = Path("Aurum-Windows-x64.exe").resolve()
    subprocess.Popen([str(setup), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES"])
    with sync_playwright() as pw:
        wait_state(previous, 120)
        page = window(pw, previous)
        original_pid = process_id()
        button = page.locator("#installa")
        expect(button).to_be_visible(timeout=45000)
        expect(button).to_have_text("Aggiorna a v" + latest)
        expect(button).to_be_enabled()
        page.locator("#desktop").screenshot(path="prova/01-disponibile.png")
        print("Pulsante di aggiornamento visibile e attivo")
        page.locator("#cerca").click()
        expect(button).to_be_enabled(timeout=30000)
        expect(button).to_have_text("Aggiorna a v" + latest)
        page.once("dialog", lambda dialog: dialog.dismiss())
        button.click()
        expect(button).to_be_enabled()
        assert not (profile / "Aggiornamenti").exists()
        print("Annullamento senza scaricare il file riuscito")
        confirmations = []

        def accept(dialog):
            confirmations.append(dialog.message)
            if "v" + latest in dialog.message:
                dialog.accept()
            else:
                dialog.dismiss()

        page.once("dialog", accept)
        button.click()
        assert len(confirmations) == 1 and "v" + latest in confirmations[0]
        print("Conferma ricevuta", confirmations[0])
        wait_state(latest, 240)
        page = window(pw, latest)
        assert original_pid != process_id()
        expect(page.locator("#esito")).to_contain_text("Aurum è aggiornato", timeout=45000)
        expect(page.locator("#installa")).to_be_hidden()
        page.locator("#desktop").screenshot(path="prova/02-aggiornato.png")
        print("Riavvio e scomparsa del pulsante verificati")
    download = profile / "Aggiornamenti" / setup.name
    assert "sha256:" + hashlib.sha256(download.read_bytes()).hexdigest() == Path(f"v{latest}.sha256").read_text().strip()
    for name, value in files.items():
        assert (profile / name).read_text() == value
    with sqlite3.connect(profile / "trading.db") as db:
        assert db.execute("select id from prova").fetchone() == (101,)
        assert db.execute("pragma integrity_check").fetchone() == ("ok",)
    print("SHA-256, .env, impostazioni, pausa e database verificati")


if __name__ == "__main__":
    test_update()
