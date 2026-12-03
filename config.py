"""Pengaturan proyek. Ubah nilai di file ini sesuai kebutuhan analisismu."""

from pathlib import Path

ROOT = Path(__file__).parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

# --- Sumber data -----------------------------------------------------------
# Dataset Opentender (ICW) dalam format OCDS, dari Open Contracting Data Registry.
# Lisensi: Open Data Commons Open Database License (ODbL) -> wajib cantumkan sumber.
DOWNLOAD_BASE = "https://data.open-contracting.org/en/publication/101/download?name="
# Data Opentender praktis berhenti sejak akhir 2023 (file 2024 & 2025 < 1 MB, nyaris kosong),
# jadi ambil tahun-tahun lengkap. Riwayat beberapa tahun juga membuat indikator
# "pemenang baru" dan "vendor dominan" lebih akurat. Tiap file ~15-22 MB.
YEARS = [2021, 2022, 2023]

# --- Filter wilayah / instansi -------------------------------------------
# Kata kunci (tidak peka huruf besar/kecil) yang dicari di nama pembeli (buyer).
# Contoh: ["kota bandung"], ["provinsi jawa timur", "kab. sidoarjo"].
# Kosongkan list ([]) untuk mengambil seluruh Indonesia (data jadi sangat besar).
BUYER_KEYWORDS = ["kota bandung"]

# --- Ambang batas red flag ---------------------------------------------------
RF_HARGA_MEPET_HPS = 0.98        # nilai menang >= 98% HPS/pagu
RF_MASA_TENDER_PENDEK_HARI = 7   # masa tender kurang dari N hari
RF_VENDOR_DOMINAN_PORSI = 0.30   # vendor menguasai >= 30% nilai kontrak satu instansi per tahun
RF_VENDOR_DOMINAN_MIN_PAKET = 3  # ...dengan minimal N paket
RF_MEPET_AMBANG_BAWAH = 0.95     # nilai paket 95-100% dari ambang batas pengadaan langsung

# Ambang batas pengadaan langsung (Rupiah). CEK ULANG ke Perpres pengadaan terbaru
# sebelum dipakai, karena nilainya bisa berubah.
AMBANG_PENGADAAN_LANGSUNG = {
    "goods": 200_000_000,
    "works": 200_000_000,
    "services": 200_000_000,
    "consultingServices": 100_000_000,
}

# Bobot tiap red flag untuk skor risiko (total dinormalisasi ke 0-100).
BOBOT = {
    "rf_harga_mepet_hps": 3,
    "rf_metode_tertutup": 2,
    "rf_masa_tender_pendek": 2,
    "rf_vendor_dominan": 3,
    "rf_mepet_ambang": 2,
    "rf_tender_ulang": 1,
    "rf_pemenang_baru_nilai_besar": 2,
}
