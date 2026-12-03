"""Langkah 1: unduh data Opentender (OCDS, JSON Lines terkompresi) per tahun.

Jalankan:  python -m src.download
"""

import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402


def download_year(year: int, overwrite: bool = False) -> Path:
    name = f"{year}.jsonl.gz"
    target = config.RAW_DIR / name
    if target.exists() and not overwrite:
        print(f"[lewati] {name} sudah ada")
        return target

    url = config.DOWNLOAD_BASE + name
    print(f"[unduh] {url}")
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".part")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done / 1e6:,.1f} / {total / 1e6:,.1f} MB", end="")
    tmp.rename(target)
    print(f"\n[selesai] {target}")
    return target


if __name__ == "__main__":
    for y in config.YEARS:
        download_year(y)
