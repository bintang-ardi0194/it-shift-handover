# IT Shift Handover & Jadwal Petugas IT

Aplikasi web berbasis Python **Flask** + **SQLite** untuk manajemen serah terima shift IT (handover) dan jadwal petugas IT (pola rotasi 4 hari kerja - 2 hari libur: `S1-S1-S2-S2-L-L`).

## Persyaratan & Instalasi (Windows)

```powershell
# 1. Buat virtual environment (jika belum ada)
python -m venv .venv

# 2. Aktifkan virtual environment
.venv\Scripts\activate

# 3. Instal dependensi
pip install -r requirements.txt
```

## Cara Menjalankan

```powershell
.venv\Scripts\python.exe app.py
```

Akses aplikasi di browser melalui:
- **http://localhost:5000** (atau `http://127.0.0.1:5000`)

Untuk menghentikan server, tekan `Ctrl + C` di terminal.

## Catatan Penyimpanan Data

- **Database Lokal (`it_handover.db`)**: Menyimpan arsip laporan handover (`handover_reports`), daftar petugas (`officers`), dan jadwal shift (`schedules`) secara otomatis di sisi server Python.
- **`localStorage` Browser (`it_handover_python_draft`)**: Tetap digunakan untuk menyimpan draf sementara form handover yang sedang diisi agar tidak hilang saat halaman di-refresh.
