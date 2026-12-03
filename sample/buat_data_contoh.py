"""Buat data DUMMY berformat OCDS untuk mencoba pipeline tanpa mengunduh data asli.

Jalankan:  python sample/buat_data_contoh.py
Lalu:      python -m src.etl --files sample/contoh_dummy.jsonl.gz
Semua nama instansi dan vendor di sini FIKTIF.
"""

import gzip
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)
INSTANSI = [f"Dinas {d} Kota Bandung" for d in
            ["Pendidikan", "Kesehatan", "PUPR", "Perhubungan", "Lingkungan Hidup"]]
VENDOR = [f"CV CONTOH {i:02d}" for i in range(1, 26)] + ["PT DOMINAN JAYA"]
KATEGORI = ["goods", "works", "services", "consultingServices"]


def paket(i: int) -> dict:
    mulai = datetime(2023, 1, 1) + timedelta(days=random.randint(0, 700))
    durasi = random.choice([3, 5, 10, 14, 21, 30])
    hps = random.choice([random.randint(50, 2000) * 1_000_000, 195_000_000, 198_500_000])
    instansi = random.choice(INSTANSI)
    vendor = "PT DOMINAN JAYA" if instansi.endswith("PUPR Kota Bandung") and random.random() < 0.5 \
        else random.choice(VENDOR)
    rasio = random.choice([random.uniform(0.80, 0.97), random.uniform(0.98, 0.999)])
    metode = random.choices(["open", "limited"], weights=[9, 1])[0]
    return {
        "ocid": f"ocds-dummy-{i:05d}",
        "date": mulai.isoformat() + "Z",
        "buyer": {"id": instansi, "name": instansi},
        "parties": [{"id": instansi, "name": instansi, "roles": ["buyer"],
                     "address": {"region": "Jawa Barat", "locality": "Kota Bandung"}}],
        "planning": {"budget": {"amount": {"amount": hps * 1.05, "currency": "IDR"}}},
        "tender": {
            "title": f"Paket contoh {i}" + (" (Ulang)" if random.random() < 0.05 else ""),
            "status": "complete",
            "procurementMethod": metode,
            "procurementMethodDetails": "Penunjukan Langsung" if metode == "limited" else "Tender",
            "mainProcurementCategory": random.choice(KATEGORI),
            "value": {"amount": hps, "currency": "IDR"},
            "tenderPeriod": {"startDate": mulai.isoformat() + "Z",
                             "endDate": (mulai + timedelta(days=durasi)).isoformat() + "Z"},
        },
        "awards": [{
            "id": f"aw-{i}", "status": "active",
            "date": (mulai + timedelta(days=durasi + 7)).isoformat() + "Z",
            "value": {"amount": round(hps * rasio), "currency": "IDR"},
            "suppliers": [{"id": vendor, "name": vendor}],
        }],
    }


if __name__ == "__main__":
    out = Path(__file__).parent / "contoh_dummy.jsonl.gz"
    with gzip.open(out, "wt", encoding="utf-8") as f:
        for i in range(1500):
            f.write(json.dumps({"compiledRelease": paket(i)}) + "\n")
    print(f"[selesai] {out}")
