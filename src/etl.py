"""Langkah 2: ubah file OCDS (JSON Lines) menjadi satu tabel datar per paket/pemenang.

Jalankan:  python -m src.etl
Opsional:  python -m src.etl --inspect   (lihat struktur 1 baris data mentah)
"""

import argparse
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402


def get(d, *path, default=None):
    """Ambil nilai bersarang dengan aman: get(rel, 'tender', 'value', 'amount')."""
    for key in path:
        if isinstance(d, dict):
            d = d.get(key)
        elif isinstance(d, list) and isinstance(key, int) and len(d) > key:
            d = d[key]
        else:
            return default
        if d is None:
            return default
    return d


def unwrap(obj: dict) -> dict:
    """Satu baris bisa berupa compiled release, record, atau release package."""
    if "compiledRelease" in obj:
        return obj["compiledRelease"]
    if "releases" in obj and isinstance(obj["releases"], list) and obj["releases"]:
        return obj["releases"][-1]
    if "records" in obj and obj["records"]:
        return unwrap(obj["records"][0])
    return obj


def buyer_name(rel: dict) -> str:
    name = get(rel, "buyer", "name")
    if name:
        return name
    for p in rel.get("parties", []) or []:
        if "buyer" in (p.get("roles") or []):
            return p.get("name") or ""
    return ""


def buyer_region(rel: dict) -> str | None:
    buyer_id = get(rel, "buyer", "id")
    for p in rel.get("parties", []) or []:
        if p.get("id") == buyer_id or "buyer" in (p.get("roles") or []):
            return get(p, "address", "region") or get(p, "address", "locality")
    return None


def flatten(rel: dict) -> list[dict]:
    base = {
        "ocid": rel.get("ocid"),
        "tanggal": rel.get("date"),
        "instansi": buyer_name(rel),
        "wilayah": buyer_region(rel),
        "judul": get(rel, "tender", "title"),
        "status_tender": get(rel, "tender", "status"),
        "status_detail": get(rel, "tender", "statusDetails"),
        "metode": get(rel, "tender", "procurementMethod"),
        "metode_detail": get(rel, "tender", "procurementMethodDetails"),
        "kategori": get(rel, "tender", "mainProcurementCategory"),
        # Opentender menaruh HPS di tender.minValue; tender.value hanya berisi mata uang.
        "hps": get(rel, "tender", "value", "amount") or get(rel, "tender", "minValue", "amount"),
        "pagu": get(rel, "planning", "budget", "amount", "amount"),
        # Paket tender menunjuk ke rencana (RUP) lewat relatedProcesses; pagu ada di RUP.
        "rup_terkait": [p.get("identifier") for p in rel.get("relatedProcesses") or []
                        if "planning" in (p.get("relationship") or []) and p.get("identifier")],
        "tender_mulai": get(rel, "tender", "tenderPeriod", "startDate")
        or get(rel, "tender", "datePublished"),
        "tender_selesai": get(rel, "tender", "tenderPeriod", "endDate"),
    }
    awards = rel.get("awards") or []
    if not awards:
        return [{**base, "pemenang": None, "pemenang_id": None,
                 "nilai_menang": None, "tanggal_menang": None}]
    rows = []
    for a in awards:
        sup = (a.get("suppliers") or [{}])[0]
        rows.append({
            **base,
            "pemenang": sup.get("name"),
            "pemenang_id": sup.get("id"),
            "nilai_menang": get(a, "value", "amount"),
            "tanggal_menang": a.get("date"),
        })
    return rows


def iter_releases(path: Path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield unwrap(json.loads(line))


def match_buyer(rel: dict, keywords: list[str]) -> bool:
    if not keywords:
        return True
    name = buyer_name(rel).lower()
    return any(k.lower() in name for k in keywords)


def gabung_rup(df: pd.DataFrame) -> pd.DataFrame:
    """Pindahkan pagu dari baris rencana (RUP) ke paket tendernya, lalu buang baris RUP
    yang sudah terhubung agar satu paket tidak terhitung dua kali."""
    pagu_rup = df.dropna(subset=["pagu"]).groupby("ocid")["pagu"].first()
    terkait = df["rup_terkait"].apply(lambda ids: [i for i in ids if i in pagu_rup.index])
    pagu_dari_rup = terkait.apply(lambda ids: pagu_rup[ids].sum() if ids else None)
    df["pagu"] = df["pagu"].fillna(pd.to_numeric(pagu_dari_rup, errors="coerce"))
    sudah_terhubung = {i for ids in terkait for i in ids}
    n = df["ocid"].isin(sudah_terhubung).sum()
    df = df[~df["ocid"].isin(sudah_terhubung)].drop(columns="rup_terkait")
    print(f"[gabung] {n:,} baris RUP digabung ke paket tendernya")
    return df


def build_table(files: list[Path], keywords: list[str]) -> pd.DataFrame:
    rows = []
    for path in files:
        n_all = n_keep = 0
        for rel in iter_releases(path):
            n_all += 1
            if match_buyer(rel, keywords):
                n_keep += 1
                rows.extend(flatten(rel))
        print(f"[baca] {path.name}: {n_keep:,} dari {n_all:,} paket cocok filter")
    df = pd.DataFrame(rows)
    if df.empty:
        return df

    for col in ["tanggal", "tender_mulai", "tender_selesai", "tanggal_menang"]:
        df[col] = pd.to_datetime(df[col], errors="coerce", utc=True).dt.tz_localize(None)
        # Data punya salah ketik tahun (mis. 3020): buang yang di luar rentang wajar
        df.loc[(df[col].dt.year < 2008) | (df[col].dt.year > 2030), col] = pd.NaT
    for col in ["hps", "pagu", "nilai_menang"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = gabung_rup(df)
    df["status_detail"] = (df["status_detail"].str.strip(" |").replace("", None))

    df["tahun"] = df["tanggal"].dt.year.astype("Int64")
    df["instansi"] = df["instansi"].fillna("").str.strip()
    df["pemenang"] = df["pemenang"].str.strip().str.upper()
    df = df.drop_duplicates(subset=["ocid", "pemenang", "nilai_menang"])
    return df


def save(df: pd.DataFrame, name: str) -> Path:
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    try:
        path = config.PROCESSED_DIR / f"{name}.parquet"
        df.to_parquet(path, index=False)
    except ImportError:
        path = config.PROCESSED_DIR / f"{name}.csv"
        df.to_csv(path, index=False)
    print(f"[simpan] {path} ({len(df):,} baris)")
    return path


def inspect(files: list[Path]):
    rel = next(iter_releases(files[0]))
    print(json.dumps(rel, indent=2, ensure_ascii=False)[:6000])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspect", action="store_true", help="tampilkan 1 data mentah")
    ap.add_argument("--files", nargs="*", help="file .jsonl/.jsonl.gz tertentu")
    args = ap.parse_args()

    files = [Path(f) for f in args.files] if args.files else sorted(config.RAW_DIR.glob("*.jsonl*"))
    if not files:
        sys.exit("Belum ada data. Jalankan dulu: python -m src.download")
    if args.inspect:
        return inspect(files)

    df = build_table(files, config.BUYER_KEYWORDS)
    if df.empty:
        sys.exit("Tidak ada paket yang cocok. Cek BUYER_KEYWORDS di config.py "
                 "(gunakan --inspect untuk melihat contoh nama instansi).")
    save(df, "paket")


if __name__ == "__main__":
    main()
