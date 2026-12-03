"""Langkah 3: hitung indikator red flag dan skor risiko per paket.

Jalankan:  python -m src.redflags

PENTING: red flag adalah sinyal untuk diperiksa lebih lanjut, BUKAN bukti korupsi.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

PENJELASAN = {
    "rf_harga_mepet_hps": "Nilai menang sangat dekat dengan HPS/pagu (persaingan harga rendah)",
    "rf_metode_tertutup": "Metode pemilihan tidak terbuka (penunjukan langsung / terbatas)",
    "rf_masa_tender_pendek": "Masa tender sangat pendek, peluang peserta lain kecil",
    "rf_vendor_dominan": "Pemenang menguasai porsi besar kontrak di instansi ini pada tahun yang sama",
    "rf_mepet_ambang": "Nilai paket sedikit di bawah ambang pengadaan langsung (indikasi pemecahan paket)",
    "rf_tender_ulang": "Tender ulang / pernah gagal",
    "rf_pemenang_baru_nilai_besar": "Pemenang baru muncul pertama kali tapi langsung dapat paket bernilai besar",
}


def load_paket() -> pd.DataFrame:
    for ext, reader in [("parquet", pd.read_parquet), ("csv", pd.read_csv)]:
        path = config.PROCESSED_DIR / f"paket.{ext}"
        if path.exists():
            df = reader(path)
            for col in ["tanggal", "tender_mulai", "tender_selesai", "tanggal_menang"]:
                df[col] = pd.to_datetime(df[col], errors="coerce")
            return df
    sys.exit("Belum ada data olahan. Jalankan dulu: python -m src.etl")


def hitung_redflags(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    acuan = df["hps"].where(df["hps"] > 0, df["pagu"].where(df["pagu"] > 0))
    df["rasio_menang_hps"] = df["nilai_menang"] / acuan

    # 1. Harga mepet HPS
    df["rf_harga_mepet_hps"] = df["rasio_menang_hps"].between(
        config.RF_HARGA_MEPET_HPS, 1.0, inclusive="both")

    # 2. Metode tertutup
    detail = df["metode_detail"].fillna("").str.lower()
    df["rf_metode_tertutup"] = (df["metode"].isin(["limited", "direct"])
                                & ~detail.str.contains("pengadaan langsung")) | \
        detail.str.contains("penunjukan langsung")

    # 3. Masa tender pendek
    durasi = (df["tender_selesai"] - df["tender_mulai"]).dt.days
    df["durasi_tender_hari"] = durasi
    df["rf_masa_tender_pendek"] = durasi.notna() & (durasi >= 0) & \
        (durasi < config.RF_MASA_TENDER_PENDEK_HARI)

    # 4. Vendor dominan per instansi per tahun
    menang = df.dropna(subset=["pemenang", "nilai_menang"])
    g = menang.groupby(["instansi", "tahun", "pemenang"]).agg(
        nilai=("nilai_menang", "sum"), paket=("ocid", "nunique")).reset_index()
    g["porsi"] = g["nilai"] / g.groupby(["instansi", "tahun"])["nilai"].transform("sum")
    dominan = g[(g["porsi"] >= config.RF_VENDOR_DOMINAN_PORSI)
                & (g["paket"] >= config.RF_VENDOR_DOMINAN_MIN_PAKET)]
    kunci = set(zip(dominan["instansi"], dominan["tahun"], dominan["pemenang"]))
    df["rf_vendor_dominan"] = [
        (i, t, p) in kunci for i, t, p in zip(df["instansi"], df["tahun"], df["pemenang"])]

    # 5. Mepet ambang batas pengadaan langsung
    ambang = df["kategori"].map(config.AMBANG_PENGADAAN_LANGSUNG)
    nilai_paket = df["hps"].fillna(df["pagu"])
    df["rf_mepet_ambang"] = (nilai_paket >= ambang * config.RF_MEPET_AMBANG_BAWAH) & \
        (nilai_paket <= ambang)

    # 6. Tender ulang / gagal
    judul = df["judul"].fillna("").str.lower()
    status = df["status_detail"].fillna("").str.lower() + " " + df["status_tender"].fillna("").str.lower()
    df["rf_tender_ulang"] = judul.str.contains(r"\bulang\b", regex=True) | \
        status.str.contains("gagal|unsuccessful|cancelled|batal", regex=True)

    # 7. Pemenang baru dengan nilai besar (top 10% nilai di dataset)
    pertama = menang.groupby("pemenang")["tanggal"].transform("min")
    baru = menang[menang["tanggal"] == pertama]
    p90 = df["nilai_menang"].quantile(0.9)
    kunci_baru = set(zip(baru["ocid"], baru["pemenang"]))
    df["rf_pemenang_baru_nilai_besar"] = [
        (o, p) in kunci_baru and pd.notna(v) and v >= p90
        for o, p, v in zip(df["ocid"], df["pemenang"], df["nilai_menang"])]

    # Skor risiko 0-100
    flags = list(config.BOBOT)
    bobot = np.array([config.BOBOT[f] for f in flags])
    df["jumlah_redflag"] = df[flags].sum(axis=1)
    df["skor_risiko"] = (df[flags].astype(int).to_numpy() @ bobot) / bobot.sum() * 100
    df["level_risiko"] = pd.cut(df["skor_risiko"], [-0.1, 20, 45, 100],
                                labels=["Rendah", "Sedang", "Tinggi"])
    df["alasan"] = df[flags].apply(
        lambda r: "; ".join(PENJELASAN[f] for f in flags if r[f]), axis=1)
    return df


def main():
    df = hitung_redflags(load_paket())
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    try:
        path = config.PROCESSED_DIR / "paket_redflag.parquet"
        df.to_parquet(path, index=False)
    except ImportError:
        path = config.PROCESSED_DIR / "paket_redflag.csv"
        df.to_csv(path, index=False)
    print(f"[simpan] {path}")
    print(df["level_risiko"].value_counts().to_string())


if __name__ == "__main__":
    main()
