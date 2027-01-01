"""Compila dalla radice del repository. Non includere mai l'intera cartella."""
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from release import VERSION, numbers, package

SYSTEM = platform.system()
ASSET = package(SYSTEM, platform.machine())
RESOURCES = ["VERSION", "config.yaml", ".env.example", "config.local.example.yaml", "LICENSE",
             "gui/index.html", "gui/aurum.svg", "risultati/confronto.csv",
             "risultati/verifica_102.csv"] + [
    f"parametri/{s}.json" for s in ("XAUUSD", "XAGUSD", "BTCUSD", "EURUSD", "GBPUSD", "USDJPY")]
MODULES = "aggiorna ai_brief backtest data_mt5 data_online desktop engine gui macro main ml news_ai notifiche release settings storage storico technical telegram_bot xkiro"


def run(*args):
    subprocess.run(args, check=True)


def linux():
    # WebKitGTK e PyGObject sono quelli di Ubuntu 24.04, con Python di sistema.
    root = Path("build/deb")
    app = root / "opt/aurum"
    app.mkdir(parents=True)
    run(sys.executable, "-m", "pip", "install", "--target", str(app), "--no-compile",
        "-r", "requirements.txt", "pywebview>=6,<7")
    for path in RESOURCES + [f"{m}.py" for m in MODULES.split()]:
        (app / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, app / path)
    (app / "desktop-install").touch()
    for path in ("DEBIAN", "usr/share/applications", "usr/bin"):
        (root / path).mkdir(parents=True, exist_ok=True)
    (root / "DEBIAN/control").write_text(f"""Package: aurum-desktop
Version: {VERSION}
Architecture: amd64
Maintainer: Aurum <gabvertex@users.noreply.github.com>
Depends: python3 (>= 3.12), python3 (<< 3.13), python3-gi, python3-gi-cairo, gir1.2-webkit2-4.1, gir1.2-gtk-3.0, xdg-utils
Description: Aurum desktop - Metalli, Forex e Bitcoin
""")
    (root / "usr/share/applications/aurum.desktop").write_text("""[Desktop Entry]
Type=Application
Name=Aurum
Exec=/usr/bin/aurum
Icon=/opt/aurum/gui/aurum.svg
Categories=Office;Finance;
Terminal=false
""")
    launcher = root / "usr/bin/aurum"
    launcher.write_text('#!/bin/sh\nexec /usr/bin/python3 -Es /opt/aurum/desktop.py "$@"\n')
    launcher.chmod(0o755)
    run("dpkg-deb", "--root-owner-group", "-Zgzip", "--build", str(root), f"dist/{ASSET}")


def freeze():
    mac = SYSTEM == "Darwin"
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--onedir",
           "--name", "Aurum", "--icon", "gui/aurum.icns" if mac else "gui/aurum.ico",
           "--exclude-module", "pytest", "--collect-data", "webview"]
    if mac:
        cmd.extend(["--osx-bundle-identifier", "io.github.gabvertex.aurum"])
    for path in RESOURCES:
        cmd.extend(["--add-data", f"{path}:{Path(path).parent}"])
    run(*cmd, "desktop.py")
    exe = "dist/Aurum.app/Contents/MacOS/Aurum" if mac else "dist/Aurum/Aurum.exe"
    run(exe, "--self-test")
    if mac:
        run("ditto", "-c", "-k", "--keepParent", "dist/Aurum.app", f"dist/{ASSET}")
    else:
        compiler = shutil.which("iscc") or r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
        run(compiler, f"/DAurumVersion={VERSION}", "installa/desktop.iss")


if __name__ == "__main__":
    numbers(VERSION)
    if not ASSET:
        raise SystemExit("Piattaforma non supportata")
    Path("dist").mkdir(exist_ok=True)
    linux() if SYSTEM == "Linux" else freeze()
    if not (Path("dist") / ASSET).is_file():
        raise SystemExit("Pacchetto assente")
