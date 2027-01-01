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


def native_bar(version, target=None):
    """Controlla nella finestra Windows stessa, anche quando il browser non espone strumenti di sviluppo."""
    from pywinauto import Desktop
    from PIL import ImageGrab

    app = Desktop(backend="uia").window(title="Aurum", process=process_id())
    app.wait("visible", timeout=30)
    labels = []
    end = time.monotonic() + 40
    while time.monotonic() < end:
        controls = app.descendants(control_type="Button")
        labels = [button.window_text() for button in controls]
        updates = [b for b in controls if b.window_text().startswith("Aggiorna a v")]
        if "Cerca aggiornamenti" in labels:
            if target and len(updates) == 1 and updates[0].window_text() == "Aggiorna a v" + target:
                if updates[0].is_enabled() and updates[0].is_visible():
                    break
            if not target and not updates:
                break
        time.sleep(1)
    print("Pulsanti WebView2", version, labels)
    ImageGrab.grab(window=app.handle).save(f"prova/finestra-{version}.png")
    assert "Cerca aggiornamenti" in labels
    if target:
        assert len(updates) == 1 and updates[0].window_text() == "Aggiorna a v" + target
        assert updates[0].is_enabled() and updates[0].is_visible()
    else:
        assert not updates


def window(pw, version):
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
        native_bar(previous, latest)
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
        native_bar(latest)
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
