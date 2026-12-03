# 🚩 Dashboard Red Flag Pengadaan Pemerintah

Dashboard untuk mendeteksi indikasi risiko (red flag) pada paket pengadaan barang/jasa
pemerintah daerah, memakai data rill dari **Opentender.net (Indonesia Corruption Watch)**.

> Red flag adalah sinyal untuk ditelusuri lebih lanjut, **bukan bukti** pelanggaran atau korupsi.

## Sumber data

- Opentender.net oleh Indonesia Corruption Watch (ICW), data bersumber dari LKPP.
- Diunduh dari Open Contracting Data Registry: https://data.open-contracting.org/en/publication/101
- Format: Open Contracting Data Standard (OCDS), JSON Lines.
- Lisensi: Open Data Commons Open Database License (ODbL).

## Red flag yang dihitung

| Kode | Indikator |
|---|---|
| `rf_harga_mepet_hps` | Nilai menang ≥ 98% HPS/pagu |
| `rf_metode_tertutup` | Penunjukan langsung / pemilihan terbatas |
| `rf_masa_tender_pendek` | Masa tender < 7 hari |
| `rf_vendor_dominan` | Satu vendor menguasai ≥ 30% nilai kontrak satu instansi dalam setahun (min. 3 paket) |
| `rf_mepet_ambang` | Nilai paket 95–100% dari ambang pengadaan langsung (indikasi pemecahan paket) |
| `rf_tender_ulang` | Tender ulang atau pernah gagal |
| `rf_pemenang_baru_nilai_besar` | Vendor baru langsung memenangkan paket bernilai besar (top 10%) |

Semua ambang dan bobot bisa diubah di `config.py`.
Catatan: jumlah peserta tender (`numberOfTenderers`) tidak terisi di dataset ini,
jadi indikator "peserta tunggal" belum bisa dihitung.

## Cara menjalankan (VS Code)

```bash
# 1. Buat virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 2. Install library
pip install -r requirements.txt

# 3. Atur tahun & instansi di config.py (YEARS, BUYER_KEYWORDS)

# 4. Jalankan pipeline
python -m src.download     # unduh data Opentender
python -m src.etl          # olah jadi tabel
python -m src.redflags     # hitung red flag & skor risiko

# 5. Buka dashboard
streamlit run app.py
```

Tips: jalankan `python -m src.etl --inspect` untuk melihat struktur satu data mentah
dan contoh nama instansi, supaya `BUYER_KEYWORDS` tepat.

### Mau coba dulu tanpa unduh data?

```bash
python sample/buat_data_contoh.py
python -m src.etl --files sample/contoh_dummy.jsonl.gz
python -m src.redflags
streamlit run app.py
```
Data contoh ini **dummy/fiktif**, hanya untuk mengecek bahwa semuanya berjalan.

## Struktur proyek

```
├── app.py               # dashboard Streamlit
├── config.py            # pengaturan: tahun, filter instansi, ambang red flag
├── src/
│   ├── download.py      # unduh data
│   ├── etl.py           # OCDS JSON -> tabel datar
│   └── redflags.py      # indikator & skor risiko
├── sample/              # pembuat data dummy
└── data/                # raw & processed (tidak di-commit)
```

## Deploy

Push ke GitHub, lalu deploy gratis di Streamlit Community Cloud.
Karena folder `data/` tidak di-commit, sertakan file hasil olahan yang kecil
(mis. `paket_redflag.parquet` untuk satu daerah) atau jalankan pipeline saat build.
