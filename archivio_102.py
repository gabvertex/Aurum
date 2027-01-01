"""Scarica gli archivi di controllo. Nessun dato del conto e nessuna chiave API."""
import calendar
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path("dati/controllo_102")
SOURCES = {
    "XAUUSD": ("Gold", "3b2c751e94a0bb45dd527554014d522bf3ebd7fd"),
    "XAGUSD": ("Silver", "a4228cf84dc277d0d0fa2cb3926036f26a597643"),
    "EURUSD": ("EURUSD", "dfe276cc646748bc959aea1eece17f5eaafc69dc"),
    "GBPUSD": ("GBPUSD", "0ee331e0c0c268c49c720e2eb4a69f2bb81a419b"),
    "USDJPY": ("USDJPY", "d2082fac650f3cf5e05c2d9224f26dee0be3bf65"),
}


def files(symbol):
    if symbol == "BTCUSD":
        # Limite dell'API di 1000 ore a richiesta. Intervalli disgiunti.
        for first, last in [("2011-09-01", "2013-12-01"), ("2026-12-27", "2027-01-01")]:
            start, end = [int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())
                          for d in (first, last)]
            for t in range(start, end, 1000 * 3600):
                n = min(1000, (end - t) // 3600)
                url = f"https://www.bitstamp.net/api/v2/ohlc/btcusd/?step=3600&limit={n}&start={t}"
                yield ROOT / symbol / f"{t}.json", url
        return
    suffix, revision = SOURCES[symbol]
    name = f"OANDA_{symbol}_{suffix}"
    root = f"https://huggingface.co/datasets/bunqi/{name}/resolve/{revision}/60"
    start = (2006, 3) if symbol.startswith("XA") else (2005, 1)
    for year, month in [(y, m) for y in range(start[0], 2010) for m in range(1, 13)
                        if (y, m) >= start] + [(2026, 12)]:
        day = calendar.monthrange(year, month)[1]
        date = f"{year}-{month:02d}"
        yield ROOT / symbol / f"{date}.parquet", f"{root}/{name}_60_{date}-01_to_{date}-{day}.parquet"


def checksum(symbol):
    h = hashlib.sha256()
    for path, _ in files(symbol):
        h.update(path.name.encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def fetch():
    with requests.Session() as session:
        for symbol in [*SOURCES, "BTCUSD"]:
            for path, url in files(symbol):
                if path.exists():
                    continue
                path.parent.mkdir(exist_ok=True, parents=True)
                for attempt in range(4):
                    try:
                        res = session.get(url, timeout=(10, 40))
                        res.raise_for_status()
                        if path.suffix == ".parquet":
                            if res.content[:4] != b"PAR1" or res.content[-4:] != b"PAR1":
                                raise ValueError(f"{path.name} non è Parquet")
                        elif "ohlc" not in json.loads(res.content).get("data", {}):
                            raise ValueError(f"{path.name} privo di OHLC")
                        tmp = path.with_suffix(".part")
                        tmp.write_bytes(res.content)
                        tmp.replace(path)
                        break
                    except requests.RequestException as exc:
                        if attempt == 3:
                            raise RuntimeError(f"Richiesta fallita per {path.name}") from exc
                        time.sleep(max(2 ** attempt, int(exc.response.headers.get("Retry-After", "0"))
                                       if exc.response is not None else 0))
            print(symbol, checksum(symbol), flush=True)


if __name__ == "__main__":
    fetch()
