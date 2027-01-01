"""Aggiornamenti desktop dalle release stabili del repository ufficiale."""
import hashlib
import logging
import os
import platform
import re
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import requests

REPO = "gabvertex/Aurum"
VERSION = (Path(__file__).parent / "VERSION").read_text().strip()


def package(system, arch):
    if system == "Darwin" and arch in ("arm64", "x86_64"):
        return f"Aurum-macOS-{arch}.zip"
    if arch.lower() in ("amd64", "x86_64"):
        return {"Windows": "Aurum-Windows-x64.exe", "Linux": "Aurum-Linux-amd64.deb"}.get(system)
    return None


def numbers(version):
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version, re.ASCII):
        raise ValueError("Versione non valida")
    return tuple(map(int, version.split(".")))


def select(data, current, filename):
    tag = data["tag_name"]
    if data["draft"] or data["prerelease"]:
        return None
    if not tag.startswith("v"):
        raise ValueError("Tag non valido")
    if numbers(tag[1:]) <= numbers(current):
        return None
    asset = next(a for a in data["assets"] if a["name"] == filename and a["state"] == "uploaded")
    digest = asset["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest) or not 0 < asset["size"] <= 800_000_000:
        raise ValueError("Metadati del pacchetto assenti o non validi")
    return tag, filename, asset["size"], digest[7:]


def download(update, folder, progress):
    tag, filename, size, digest = update
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = folder / filename
    url = f"https://github.com/{REPO}/releases/download/{tag}/{filename}"
    count = 0
    sha = hashlib.sha256()
    temp = tempfile.NamedTemporaryFile(dir=folder, delete=False)
    try:
        with temp, requests.get(url, stream=True, timeout=(10, 60)) as response:
            response.raise_for_status()
            for chunk in response.iter_content(256 * 1024):
                count += len(chunk)
                if count > size:
                    raise ValueError("Dimensione errata")
                temp.write(chunk)
                sha.update(chunk)
                progress(count * 100 // size)
        if count != size or sha.hexdigest() != digest:
            raise ValueError("Verifica del pacchetto fallita")
        os.replace(temp.name, target)
        return target
    finally:
        Path(temp.name).unlink(missing_ok=True)


def open_path(path):
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


class Updates:
    def __init__(self, folder, close):
        self.folder = folder
        self.close = close
        self.lock = threading.Lock()
        self.pending = None
        self.checked_at = None
        self.message = "Controllo automatico disattivato"

    def status(self):
        pending = self.pending
        return dict(version=VERSION, tag=pending[0] if pending else "", busy=self.lock.locked(),
                    size=pending[2] if pending else 0, checked_at=self.checked_at,
                    message=self.message, system=platform.system())

    def schedule(self, config):
        if config.get("enabled", True):
            interval = max(900, 3600 * float(config.get("check_hours", 1)))

            def periodic():
                while True:
                    self.start("check")
                    threading.Event().wait(interval)
            threading.Thread(target=periodic, daemon=True).start()

    def start(self, action, tag=None):
        if not self.lock.acquire(blocking=False):
            return
        if action == "install" and (not self.pending or tag != self.pending[0]):
            self.lock.release()
            return
        self.message = "Controllo in corso…" if action == "check" else "Download in corso…"
        threading.Thread(target=self.run, args=(action,), daemon=True).start()

    def run(self, action):
        try:
            if action == "check":
                name = package(platform.system(), platform.machine())
                with requests.get(f"https://api.github.com/repos/{REPO}/releases/latest",
                                  headers={"Cache-Control": "no-cache"},
                                  timeout=(5, 15)) as response:
                    response.raise_for_status()
                    self.pending = select(response.json(), VERSION, name)
                self.checked_at = datetime.now(timezone.utc).isoformat()
                self.message = "Nuova versione disponibile" if self.pending else "Aurum è aggiornato"
            elif action == "install" and self.pending:
                def progress(percent):
                    self.message = f"Download {percent}%" if percent < 100 else "Verifica del pacchetto…"

                target = download(self.pending, self.folder / "Aggiornamenti", progress)
                if sys.platform == "win32":
                    self.message = "Avvio dell’installazione…"
                    subprocess.Popen([str(target), "/SILENT", "/NORESTART"])
                    self.close()
                else:
                    open_path(target)
                    self.message = ("Chiudi Aurum e sposta la nuova app in Applicazioni."
                                    if sys.platform == "darwin" else
                                    "Chiudi Aurum e conferma l'installazione del pacchetto .deb.")
        except Exception:
            logging.exception("Aggiornamento desktop")
            self.message = ("Controllo non riuscito. Riprova più tardi." if action == "check" else
                            "Aggiornamento non riuscito. Riprova o scarica la release da GitHub.")
        finally:
            self.lock.release()
