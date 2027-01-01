"""Finestra desktop e profilo locale di Aurum."""
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from urllib.request import urlopen

from dotenv import load_dotenv

import gui
import notifiche
import release
import settings


def profile():
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "Aurum" / "Profilo"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/Aurum"
    return Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "aurum"


def prepare(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for src, dst in [(".env.example", ".env"), ("config.local.example.yaml", "config.local.yaml")]:
        if not (folder / dst).exists():
            shutil.copyfile(gui.HERE / src, folder / dst)


def edit_keys():
    path = str(Path.cwd() / ".env")
    if sys.platform == "win32":
        subprocess.Popen([str(Path(os.environ["SystemRoot"]) / "System32/notepad.exe"), path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-e", path])
    else:
        release.open_path(path)


class DesktopHandler(gui.Handler):
    def do_GET(self):
        if self.headers.get("Host") != self.server.authority:
            return self.send(403, "Host non valido", "text/plain")
        if self.path == "/api/desktop":
            return self.send(200, json.dumps(self.server.updates.status()), "application/json")
        super().do_GET()

    def do_POST(self):
        if (self.headers.get("Host") != self.server.authority or
                self.headers.get("Origin") != "http://" + self.server.authority):
            return self.send(403, "Origine non valida", "text/plain")
        if not self.path.startswith("/api/desktop/"):
            return super().do_POST()
        if self.headers.get("X-Aurum") != "desktop":
            return self.send(403, "Richiesta non valida", "text/plain")
        action = self.path.split("/")[-1]
        if action == "install":
            self.server.updates.start(action, self.headers.get("X-Aurum-Version"))
        elif action == "check":
            self.server.updates.start(action)
        elif action == "profile":
            release.open_path(Path.cwd())
        elif action == "keys":
            edit_keys()
        elif action == "csv":
            webbrowser.open(f"http://{self.server.authority}/segnali.csv")
        else:
            return self.send(404, "Comando sconosciuto", "text/plain")
        self.send(200, json.dumps(self.server.updates.status()), "application/json")


def serve(folder, test=False):
    import webview

    prepare(folder)
    os.chdir(folder)
    load_dotenv(folder / ".env")
    cfg = settings.load(gui.HERE / "config.yaml")
    try:
        server = gui.Server(("127.0.0.1", 0 if test else gui.PORT), DesktopHandler)
    except OSError:
        if test:
            raise
        window = webview.create_window("Aurum", html=f"<p>Aurum è già aperto o la porta {gui.PORT} è occupata.</p>",
                                       width=460, height=180)
        webview.start()
        return
    with server:
        server.authority = f"127.0.0.1:{server.server_port}"
        url = "http://" + server.authority
        server.updates = release.Updates(folder, lambda: window.destroy())
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            if test:
                for path, marker in [("/", "desktop"), ("/api/desktop", "busy"), ("/api/stato", "versione"),
                                     ("/report?mese=2026-01", "BTCUSD"), ("/aurum.svg", "svg")]:
                    with urlopen(url + path, timeout=10) as res:
                        if marker not in res.read().decode():
                            raise RuntimeError(path)
                if sys.platform == "win32" and gui.mt.mt5 is None:
                    raise RuntimeError("MetaTrader5 mancante")
                return

            notifiche.load()
            window = webview.create_window("Aurum", url, width=1350, height=890, min_size=(820, 580))
            threading.Thread(target=gui.worker, args=(cfg,), daemon=True).start()
            server.updates.schedule(cfg.get("auto_update") or {})
            webview.start()
        finally:
            server.shutdown()


def main():
    if sys.argv[1:] == ["--self-test"]:
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                serve(Path(tmp), test=True)
            finally:
                os.chdir(previous)
        return
    folder = profile()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(folder / "sistema.log", encoding="utf-8"), notifiche.LogHandler()])
    logging.captureWarnings(True)
    try:
        serve(folder)
    except Exception:
        logging.exception("Avvio di Aurum")
        release.open_path(folder)
        raise


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
