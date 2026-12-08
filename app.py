"""
Aplikasi IT Shift Handover & Jadwal Petugas IT (Berbasis Python Flask + SQLite)
Fitur Utama:
1. Form Serah Terima (Handover) dengan 2 Shift:
   - Shift 1 (08.00 - 17.00)
   - Shift 2 (17.00 - 23.00 & 06.00 - 08.00)
2. Penyimpanan otomatis (SQLite Database lokal 'it_handover.db') & Riwayat Arsip Laporan.
3. Cetak Laporan Handover siap format A4 dengan kolom tanda tangan.
4. Generator Jadwal Otomatis pola 6 hari (4 Masuk - 2 Libur: Shift 1 - Shift 1 - Shift 2 - Shift 2 - Libur - Libur)
   serta fitur edit manual jadwal per tanggal.

Cara Menjalankan:
1. Install Flask jika belum terpasang:
   pip install flask
2. Jalankan aplikasi:
   python app.py
3. Buka browser dan akses:
   http://127.0.0.1:5000
"""

import json
import sqlite3
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)
DB_PATH = "it_handover.db"

# Pola Rotasi Siklus 6 Hari: 4 Kerja (2x Shift 1, 2x Shift 2) & 2 Libur
ROTATION_PATTERN = [
    {"code": "SHIFT1", "label": "Shift 1 (Hari 1)"},
    {"code": "SHIFT1", "label": "Shift 1 (Hari 2)"},
    {"code": "SHIFT2", "label": "Shift 2 (Hari 1)"},
    {"code": "SHIFT2", "label": "Shift 2 (Hari 2)"},
    {"code": "LIBUR",  "label": "Libur (Hari 1)"},
    {"code": "LIBUR",  "label": "Libur (Hari 2)"},
]


# ==============================================================================
# INISIALISASI & HELPER DATABASE SQLITE
# ==============================================================================
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Membuat tabel SQLite jika belum ada dan mengisi data default awal."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Tabel Arsip Laporan Handover
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS handover_reports (
            id TEXT PRIMARY KEY,
            date TEXT NOT NULL,
            shift TEXT NOT NULL,
            sender TEXT NOT NULL,
            receiver TEXT NOT NULL,
            tickets INTEGER DEFAULT 0,
            notes TEXT,
            tasks_json TEXT,
            saved_at TEXT NOT NULL
        )
    """)

    # Tabel Konfigurasi Petugas IT (untuk Generator Otomatis)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS officers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            offset INTEGER DEFAULT 0
        )
    """)

    # Tabel Jadwal Shift Harian
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS schedules (
            date TEXT PRIMARY KEY,
            shift1 TEXT DEFAULT '',
            shift2 TEXT DEFAULT '',
            libur TEXT DEFAULT ''
        )
    """)

    # Isi petugas default jika tabel officers masih kosong
    cursor.execute("SELECT COUNT(*) FROM officers")
    if cursor.fetchone()[0] == 0:
        default_officers = [
            ("off-1", "Budi Santoso", 0),
            ("off-2", "Siti Aminah", 2),
            ("off-3", "Andi Wijaya", 4),
        ]
        cursor.executemany(
            "INSERT INTO officers (id, name, offset) VALUES (?, ?, ?)",
            default_officers,
        )

    # Generate jadwal default 14 hari dari hari ini jika tabel schedules masih kosong
    cursor.execute("SELECT COUNT(*) FROM schedules")
    if cursor.fetchone()[0] == 0:
        cursor.execute("SELECT id, name, offset FROM officers")
        officers = [dict(row) for row in cursor.fetchall()]
        today_str = datetime.now().strftime("%Y-%m-%d")
        initial_schedules = generate_schedule_rows(today_str, 14, officers)
        cursor.executemany(
            "INSERT INTO schedules (date, shift1, shift2, libur) VALUES (?, ?, ?, ?)",
            [(r["date"], r["shift1"], r["shift2"], r["libur"]) for r in initial_schedules],
        )

    conn.commit()
    conn.close()


def generate_schedule_rows(start_date_str, duration_days, officers):
    """Menghasilkan daftar jadwal harian berdasarkan pola 4 Masuk - 2 Libur."""
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
    results = []

    for day_idx in range(duration_days):
        current_date = start_date + timedelta(days=day_idx)
        iso_date = current_date.strftime("%Y-%m-%d")

        shift1_staff = []
        shift2_staff = []
        libur_staff = []

        for off in officers:
            name = (off.get("name") or "").strip()
            if not name:
                continue
            offset = int(off.get("offset") or 0)
            cycle_index = (day_idx + offset) % 6
            status = ROTATION_PATTERN[cycle_index]["code"]

            if status == "SHIFT1":
                shift1_staff.append(name)
            elif status == "SHIFT2":
                shift2_staff.append(name)
            else:
                libur_staff.append(name)

        results.append({
            "date": iso_date,
            "shift1": ", ".join(shift1_staff),
            "shift2": ", ".join(shift2_staff),
            "libur": ", ".join(libur_staff),
        })

    return results


# ==============================================================================
# TEMPLATE HTML (ANTARMUKA CORPORATE CLEAN BIRU & PUTIH)
# ==============================================================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>IT Shift Handover & Jadwal Petugas IT (Python)</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    fontFamily: { sans: ['Inter', 'sans-serif'] },
                    colors: {
                        brand: {
                            50: '#eff6ff', 100: '#dbeafe', 200: '#bfdbfe',
                            500: '#3b82f6', 600: '#2563eb', 700: '#1d4ed8',
                            800: '#1e40af', 900: '#1e3a8a',
                        }
                    }
                }
            }
        }
    </script>
    <style>
        .custom-checkbox {
            appearance: none; -webkit-appearance: none;
            width: 1.75rem; height: 1.75rem;
            border: 2px solid #93c5fd; border-radius: 0.5rem;
            background-color: #ffffff; cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center;
            transition: all 0.15s ease-in-out; flex-shrink: 0;
        }
        .custom-checkbox:checked { background-color: #2563eb; border-color: #2563eb; }
        .custom-checkbox:checked::after {
            content: '\\f00c'; font-family: 'Font Awesome 6 Free';
            font-weight: 900; color: white; font-size: 1rem;
        }
        @media print {
            @page { size: A4 portrait; margin: 12mm 15mm; }
            body { background-color: #ffffff !important; color: #000000 !important; font-size: 11pt !important; }
            .no-print { display: none !important; }
            .print-only { display: block !important; }
            .print-container { max-width: 100% !important; padding: 0 !important; margin: 0 !important; }
            .card-print { border: 1px solid #cbd5e1 !important; box-shadow: none !important; break-inside: avoid; margin-bottom: 12px !important; padding: 14px !important; }
            input, select, textarea { border: none !important; border-bottom: 1px solid #94a3b8 !important; border-radius: 0 !important; padding-left: 0 !important; background: transparent !important; font-weight: 600 !important; }
            textarea { border: 1px solid #cbd5e1 !important; padding: 8px !important; border-radius: 4px !important; }
            body.printing-handover #tab-handover { display: block !important; }
            body.printing-handover #tab-schedule { display: none !important; }
        }
    </style>
</head>
<body class="bg-slate-50 text-slate-800 antialiased min-h-screen flex flex-col">

    <!-- Toast Notification -->
    <div id="toast-container" class="fixed top-5 right-5 z-50 flex flex-col gap-3 max-w-sm w-full pointer-events-none no-print"></div>

    <!-- Header Utama -->
    <header class="bg-gradient-to-r from-brand-800 via-brand-700 to-brand-600 text-white shadow-md no-print">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div class="flex items-center gap-3.5">
                <div class="bg-white/15 p-3 rounded-xl border border-white/20 backdrop-blur-sm">
                    <i class="fa-solid fa-server text-2xl text-white"></i>
                </div>
                <div>
                    <h1 class="text-xl sm:text-2xl font-extrabold tracking-tight">IT Shift Handover & Jadwal</h1>
                    <p class="text-brand-100 text-sm font-medium">Sistem Serah Terima Tugas & Manajemen Shift IT (Python Backend)</p>
                </div>
            </div>
            <div class="flex items-center gap-2.5 bg-brand-900/50 border border-brand-400/30 px-4 py-2.5 rounded-xl self-start sm:self-auto">
                <span id="autosave-dot" class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
                <span id="autosave-text" class="text-xs sm:text-sm font-medium text-brand-50">Terhubung ke Server Python & SQLite</span>
            </div>
        </div>
    </header>

    <!-- Header Cetak A4 -->
    <div class="hidden print-only border-b-2 border-brand-800 pb-3 mb-5">
        <div class="flex justify-between items-end">
            <div>
                <h1 class="text-xl font-extrabold text-brand-900 uppercase tracking-wide">Laporan Serah Terima Shift IT (Handover)</h1>
                <p class="text-xs text-slate-600">Dokumen Operasional Harian Divisi Teknologi Informasi</p>
            </div>
            <div class="text-right text-xs text-slate-500">
                <p>Dicetak pada: <span id="print-timestamp" class="font-semibold text-slate-700"></span></p>
            </div>
        </div>
    </div>

    <!-- Navigasi Tab Besar -->
    <nav class="max-w-6xl w-full mx-auto px-4 sm:px-6 pt-6 no-print">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4 bg-white p-2 rounded-2xl shadow-sm border border-slate-200">
            <button id="btn-tab-handover" onclick="switchTab('handover')" type="button"
                class="flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-brand-600 text-white shadow-md">
                <i class="fa-solid fa-clipboard-check text-xl"></i>
                <span>Form Serah Terima (Handover)</span>
            </button>
            <button id="btn-tab-schedule" onclick="switchTab('schedule')" type="button"
                class="flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-slate-100 text-slate-600 hover:bg-brand-50 hover:text-brand-700">
                <i class="fa-solid fa-calendar-days text-xl"></i>
                <span>Jadwal & Shift Petugas</span>
            </button>
        </div>
    </nav>

    <main class="max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 flex-grow print-container">

        <!-- ================================================================= -->
        <!-- TAB 1: FORM SERAH TERIMA (HANDOVER)                               -->
        <!-- ================================================================= -->
        <section id="tab-handover" class="space-y-6">
            <div id="archive-view-banner" class="hidden bg-amber-50 border-2 border-amber-300 rounded-2xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 no-print">
                <div class="flex items-center gap-3 text-amber-900">
                    <i class="fa-solid fa-clock-rotate-left text-xl text-amber-600"></i>
                    <div>
                        <p class="font-bold text-base">Sedang Melihat Arsip Laporan Lama</p>
                        <p class="text-sm text-amber-800">Anda sedang membuka data serah terima dari database arsip.</p>
                    </div>
                </div>
                <button type="button" onclick="exitArchiveView()" class="bg-amber-600 hover:bg-amber-700 text-white font-bold py-2.5 px-4 rounded-xl text-sm whitespace-nowrap transition shadow-sm">
                    <i class="fa-solid fa-pen-to-square mr-1.5"></i> Kembali ke Form Aktif
                </button>
            </div>

            <form id="handover-form" onsubmit="event.preventDefault(); saveAndArchiveHandover();" novalidate class="space-y-6">
                <!-- Bagian 1: Informasi Dasar Shift -->
                <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7 card-print">
                    <div class="flex items-center gap-3 border-b border-slate-100 pb-4 mb-5">
                        <div class="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center font-bold text-lg">1</div>
                        <div>
                            <h2 class="text-lg sm:text-xl font-bold text-slate-800">Informasi Dasar Shift</h2>
                            <p class="text-sm text-slate-500 no-print">Isi tanggal, waktu shift, serta nama petugas yang bertugas</p>
                        </div>
                    </div>

                    <div class="grid grid-cols-1 md:grid-cols-2 gap-5">
                        <div>
                            <label for="ho-date" class="block text-sm font-bold text-slate-700 mb-2">Tanggal Serah Terima <span class="text-red-600">*</span></label>
                            <input type="date" id="ho-date" required class="w-full rounded-xl border-2 border-slate-200 px-4 py-3 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none transition">
                        </div>

                        <div>
                            <label for="ho-shift" class="block text-sm font-bold text-slate-700 mb-2">Pilihan Shift <span class="text-red-600">*</span></label>
                            <select id="ho-shift" required class="w-full rounded-xl border-2 border-slate-200 px-4 py-3 text-base font-medium text-slate-800 bg-white focus:border-brand-600 focus:outline-none transition">
                                <option value="Shift 1 (08.00 - 17.00)">Shift 1 (08.00 - 17.00)</option>
                                <option value="Shift 2 (17.00 - 23.00 & 06.00 - 08.00)">Shift 2 (17.00 - 23.00 & 06.00 - 08.00)</option>
                            </select>
                        </div>

                        <div>
                            <label for="ho-sender" class="block text-sm font-bold text-slate-700 mb-2">Nama Petugas Menyerahkan <span class="text-red-600">*</span></label>
                            <input type="text" id="ho-sender" placeholder="Contoh: Budi Santoso" required class="w-full rounded-xl border-2 border-slate-200 px-4 py-3 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none transition">
                            <p id="err-sender" class="hidden text-red-600 text-sm font-semibold mt-1.5"><i class="fa-solid fa-circle-exclamation mr-1"></i> Nama petugas yang menyerahkan wajib diisi.</p>
                        </div>

                        <div>
                            <label for="ho-receiver" class="block text-sm font-bold text-slate-700 mb-2">Nama Petugas Menerima <span class="text-red-600">*</span></label>
                            <input type="text" id="ho-receiver" placeholder="Contoh: Siti Aminah" required class="w-full rounded-xl border-2 border-slate-200 px-4 py-3 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none transition">
                            <p id="err-receiver" class="hidden text-red-600 text-sm font-semibold mt-1.5"><i class="fa-solid fa-circle-exclamation mr-1"></i> Nama petugas yang menerima wajib diisi.</p>
                        </div>
                    </div>
                </div>

                <!-- Bagian 2: Ringkasan Tiket & Catatan Insiden -->
                <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7 card-print">
                    <div class="flex items-center gap-3 border-b border-slate-100 pb-4 mb-5">
                        <div class="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center font-bold text-lg">2</div>
                        <div>
                            <h2 class="text-lg sm:text-xl font-bold text-slate-800">Ringkasan Tiket & Catatan Insiden</h2>
                            <p class="text-sm text-slate-500 no-print">Isi jumlah tiket terbuka serta catatan insiden atau kejadian penting selama shift</p>
                        </div>
                    </div>

                    <div class="space-y-5">
                        <div class="max-w-xs">
                            <label for="ho-tickets" class="block text-sm font-bold text-slate-700 mb-2">Jumlah Alert / Tiket Terbuka</label>
                            <input type="number" id="ho-tickets" min="0" value="0" class="w-full rounded-xl border-2 border-slate-200 px-4 py-3 text-lg font-bold text-brand-700 focus:border-brand-600 focus:outline-none transition">
                        </div>

                        <div>
                            <label for="ho-notes" class="block text-sm font-bold text-slate-700 mb-2">Catatan Insiden & Kejadian Penting Selama Shift</label>
                            <textarea id="ho-notes" rows="4" placeholder="Tuliskan detail insiden, restart server, keluhan user penting, atau informasi khusus lainnya..." class="w-full rounded-xl border-2 border-slate-200 p-4 text-base text-slate-800 focus:border-brand-600 focus:outline-none transition"></textarea>
                        </div>
                    </div>
                </div>

                <!-- Bagian 3: Pending Tasks -->
                <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7 card-print">
                    <div class="flex items-center gap-3 border-b border-slate-100 pb-4 mb-5">
                        <div class="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center font-bold text-lg">3</div>
                        <div>
                            <h2 class="text-lg sm:text-xl font-bold text-slate-800">Tugas Tertunda (Pending Tasks) / Tindak Lanjut</h2>
                            <p class="text-sm text-slate-500 no-print">Daftar pekerjaan yang harus dilanjutkan oleh petugas shift berikutnya</p>
                        </div>
                    </div>

                    <div>
                        <label class="block text-sm font-bold text-slate-700 mb-2">Daftar Tugas untuk Shift Berikutnya</label>
                        <div class="flex flex-col sm:flex-row gap-2.5 mb-4 no-print">
                            <input type="text" id="new-task-input" placeholder="Ketik tugas tertunda baru (misal: Pantau sinkronisasi database cabang)..."
                                onkeypress="if(event.key === 'Enter'){ event.preventDefault(); addPendingTask(); }"
                                class="flex-grow rounded-xl border-2 border-slate-200 px-4 py-3 text-base text-slate-800 focus:border-brand-600 focus:outline-none transition">
                            <button type="button" onclick="addPendingTask()"
                                class="bg-brand-600 hover:bg-brand-700 text-white font-bold px-6 py-3 rounded-xl transition flex items-center justify-center gap-2 whitespace-nowrap shadow-sm">
                                <i class="fa-solid fa-plus"></i><span>Tambah Tugas</span>
                            </button>
                        </div>

                        <ul id="pending-tasks-list" class="space-y-2.5"></ul>
                        <p id="empty-tasks-msg" class="text-sm text-slate-500 italic bg-slate-50 p-4 rounded-xl border border-dashed border-slate-300 text-center">
                            Belum ada tugas tertunda yang ditambahkan.
                        </p>
                    </div>
                </div>

                <!-- Tanda Tangan Cetak A4 -->
                <div class="hidden print-only pt-6">
                    <div class="grid grid-cols-2 gap-12 text-center text-sm">
                        <div>
                            <p class="font-semibold text-slate-700 mb-16">Diserahkan Oleh (Petugas Shift Sebelumnya),</p>
                            <p id="print-sign-sender" class="font-bold text-slate-900 border-t border-slate-800 inline-block px-8 pt-1">( ........................................ )</p>
                        </div>
                        <div>
                            <p class="font-semibold text-slate-700 mb-16">Diterima Oleh (Petugas Shift Berikutnya),</p>
                            <p id="print-sign-receiver" class="font-bold text-slate-900 border-t border-slate-800 inline-block px-8 pt-1">( ........................................ )</p>
                        </div>
                    </div>
                </div>

                <!-- Tombol Aksi -->
                <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-6 no-print">
                    <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <button type="submit" class="bg-brand-600 hover:bg-brand-700 text-white font-bold text-base sm:text-lg py-4 px-6 rounded-xl shadow-md transition flex items-center justify-center gap-3">
                            <i class="fa-solid fa-floppy-disk text-xl"></i><span>Simpan & Arsipkan Handover</span>
                        </button>
                        <button type="button" onclick="printHandoverReport()" class="bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-base sm:text-lg py-4 px-6 rounded-xl shadow-md transition flex items-center justify-center gap-3">
                            <i class="fa-solid fa-print text-xl"></i><span>Cetak Laporan (A4)</span>
                        </button>
                        <button type="button" onclick="confirmResetForm()" class="bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-base sm:text-lg py-4 px-6 rounded-xl border border-slate-300 transition flex items-center justify-center gap-3">
                            <i class="fa-solid fa-rotate-left text-xl"></i><span>Reset Form</span>
                        </button>
                    </div>
                </div>
            </form>

            <!-- Bagian 4: Riwayat Arsip -->
            <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7 no-print">
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-4 mb-5">
                    <div class="flex items-center gap-3">
                        <div class="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center text-lg"><i class="fa-solid fa-box-archive"></i></div>
                        <div>
                            <h2 class="text-lg sm:text-xl font-bold text-slate-800">Riwayat Serah Terima Tersimpan (Database SQLite)</h2>
                            <p class="text-sm text-slate-500">Klik pada riwayat di bawah untuk melihat detail atau mencetak ulang laporan</p>
                        </div>
                    </div>
                    <span id="archive-count-badge" class="bg-brand-100 text-brand-800 text-xs font-bold px-3 py-1.5 rounded-full self-start sm:self-auto">0 Laporan</span>
                </div>
                <div id="archive-list" class="space-y-3"></div>
            </div>
        </section>

        <!-- ================================================================= -->
        <!-- TAB 2: JADWAL & SHIFT PETUGAS                                     -->
        <!-- ================================================================= -->
        <section id="tab-schedule" class="hidden space-y-6">
            <!-- Petugas Bertugas Hari Ini -->
            <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7">
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-5">
                    <div>
                        <h2 class="text-lg sm:text-xl font-bold text-slate-800 flex items-center gap-2.5">
                            <i class="fa-solid fa-user-shield text-brand-600"></i>
                            <span>Petugas Bertugas Hari Ini</span>
                        </h2>
                        <p id="today-date-label" class="text-sm font-medium text-slate-500 mt-0.5"></p>
                    </div>
                    <span class="inline-flex items-center gap-2 bg-emerald-50 text-emerald-700 border border-emerald-200 px-3.5 py-1.5 rounded-xl text-sm font-bold self-start sm:self-auto">
                        <span class="w-2 h-2 rounded-full bg-emerald-500"></span> Pola Rotasi 4 Masuk - 2 Libur
                    </span>
                </div>

                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="rounded-2xl border-2 border-brand-200 bg-gradient-to-br from-brand-50 to-white p-5">
                        <div class="flex items-center justify-between gap-2 mb-3">
                            <span class="bg-brand-600 text-white text-xs font-bold px-3 py-1 rounded-lg uppercase tracking-wider">Shift 1</span>
                            <span class="text-xs sm:text-sm font-semibold text-brand-800"><i class="fa-regular fa-clock mr-1"></i>08.00 - 17.00</span>
                        </div>
                        <p id="today-shift1-staff" class="text-lg sm:text-xl font-extrabold text-slate-800">-</p>
                        <p class="text-xs text-slate-500 mt-1">Operasional Utama Siang Hari</p>
                    </div>

                    <div class="rounded-2xl border-2 border-indigo-200 bg-gradient-to-br from-indigo-50 to-white p-5">
                        <div class="flex items-center justify-between gap-2 mb-3">
                            <span class="bg-indigo-700 text-white text-xs font-bold px-3 py-1 rounded-lg uppercase tracking-wider">Shift 2</span>
                            <span class="text-xs font-semibold text-indigo-800"><i class="fa-regular fa-clock mr-1"></i>17.00-23.00 & 06.00-08.00</span>
                        </div>
                        <p id="today-shift2-staff" class="text-lg sm:text-xl font-extrabold text-slate-800">-</p>
                        <p class="text-xs text-slate-500 mt-1">Operasional Sore/Malam & Pagi Awal</p>
                    </div>

                    <div class="rounded-2xl border-2 border-slate-200 bg-gradient-to-br from-slate-100 to-white p-5">
                        <div class="flex items-center justify-between gap-2 mb-3">
                            <span class="bg-slate-600 text-white text-xs font-bold px-3 py-1 rounded-lg uppercase tracking-wider">Libur (Off)</span>
                            <span class="text-xs sm:text-sm font-semibold text-slate-600"><i class="fa-solid fa-mug-hot mr-1"></i>Istirahat</span>
                        </div>
                        <p id="today-libur-staff" class="text-lg sm:text-xl font-extrabold text-slate-700">-</p>
                        <p class="text-xs text-slate-500 mt-1">Petugas dalam masa libur siklus</p>
                    </div>
                </div>
            </div>

            <!-- Panel Generator Jadwal Otomatis -->
            <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-5 sm:p-7">
                <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4 mb-5">
                    <div class="flex items-center gap-3">
                        <div class="w-10 h-10 rounded-xl bg-brand-600 text-white flex items-center justify-center text-lg shadow-sm"><i class="fa-solid fa-wand-magic-sparkles"></i></div>
                        <div>
                            <h2 class="text-lg sm:text-xl font-bold text-slate-800">Generate Jadwal Otomatis (4 Kerja - 2 Libur)</h2>
                            <p class="text-sm text-slate-500">Pola siklus 6 hari berulang: <strong>Shift 1 &rarr; Shift 1 &rarr; Shift 2 &rarr; Shift 2 &rarr; Libur &rarr; Libur</strong></p>
                        </div>
                    </div>
                    <button type="button" onclick="addOfficerConfigRow()" class="bg-brand-50 hover:bg-brand-100 text-brand-700 border border-brand-200 font-bold text-sm px-4 py-2.5 rounded-xl transition self-start sm:self-auto flex items-center gap-2">
                        <i class="fa-solid fa-user-plus"></i><span>Tambah Petugas</span>
                    </button>
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6 bg-slate-50 p-4 rounded-xl border border-slate-200">
                    <div>
                        <label for="gen-start-date" class="block text-sm font-bold text-slate-700 mb-1.5">Tanggal Mulai Jadwal</label>
                        <input type="date" id="gen-start-date" class="w-full rounded-xl border-2 border-slate-200 px-4 py-2.5 text-base font-medium text-slate-800 bg-white focus:border-brand-600 focus:outline-none">
                    </div>
                    <div>
                        <label for="gen-duration" class="block text-sm font-bold text-slate-700 mb-1.5">Rentang Durasi Jadwal</label>
                        <select id="gen-duration" class="w-full rounded-xl border-2 border-slate-200 px-4 py-2.5 text-base font-medium text-slate-800 bg-white focus:border-brand-600 focus:outline-none">
                            <option value="7">7 Hari (1 Minggu)</option>
                            <option value="14" selected>14 Hari (2 Minggu)</option>
                            <option value="30">30 Hari (1 Bulan)</option>
                        </select>
                    </div>
                    <div class="flex items-end">
                        <button type="button" onclick="generateAutoSchedule()" class="w-full bg-brand-600 hover:bg-brand-700 text-white font-bold text-base py-3 px-5 rounded-xl shadow-md transition flex items-center justify-center gap-2">
                            <i class="fa-solid fa-gears"></i><span>Generate Jadwal Otomatis</span>
                        </button>
                    </div>
                </div>

                <div>
                    <div class="flex items-center justify-between mb-2.5">
                        <label class="block text-sm font-bold text-slate-700">Daftar Petugas IT & Posisi Awal Siklus (Hari ke-1)</label>
                        <span class="text-xs text-slate-500">Atur urutan mulai agar setiap hari ada petugas di Shift 1 & Shift 2</span>
                    </div>
                    <div id="officer-config-list" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5"></div>
                </div>
            </div>

            <!-- Tabel Hasil Jadwal -->
            <div class="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
                <div class="p-5 sm:p-7 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                        <h2 class="text-lg sm:text-xl font-bold text-slate-800">Daftar Jadwal Shift Petugas IT</h2>
                        <p class="text-sm text-slate-500">Klik tombol <strong>"Edit"</strong> pada tanggal tertentu untuk menyesuaikan petugas secara manual</p>
                    </div>
                    <span id="schedule-range-badge" class="bg-brand-100 text-brand-800 text-xs font-bold px-3.5 py-1.5 rounded-full self-start sm:self-auto">0 Hari Terjadwal</span>
                </div>

                <div class="overflow-x-auto">
                    <table class="w-full text-left border-collapse">
                        <thead>
                            <tr class="bg-brand-50 text-brand-900 border-b border-brand-100 text-xs sm:text-sm uppercase tracking-wider">
                                <th class="py-4 px-5 font-extrabold">Hari / Tanggal</th>
                                <th class="py-4 px-5 font-extrabold"><div>Shift 1</div><div class="text-xs font-normal text-brand-700">08.00 - 17.00</div></th>
                                <th class="py-4 px-5 font-extrabold"><div>Shift 2</div><div class="text-xs font-normal text-brand-700">17.00 - 23.00 & 06.00 - 08.00</div></th>
                                <th class="py-4 px-5 font-extrabold"><div>Libur (Off)</div><div class="text-xs font-normal text-slate-500">Jadwal Istirahat</div></th>
                                <th class="py-4 px-5 font-extrabold text-center">Aksi</th>
                            </tr>
                        </thead>
                        <tbody id="generated-schedule-tbody" class="divide-y divide-slate-100 text-sm sm:text-base"></tbody>
                    </table>
                </div>
            </div>
        </section>
    </main>

    <!-- Modal Edit Manual Jadwal Harian -->
    <div id="edit-day-modal" class="hidden fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 no-print">
        <div class="bg-white rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200">
            <div class="flex items-center justify-between border-b border-slate-100 pb-3 mb-4">
                <div class="flex items-center gap-2.5 text-brand-700">
                    <i class="fa-solid fa-calendar-day text-xl"></i>
                    <h3 id="edit-day-title" class="text-lg font-extrabold text-slate-800">Edit Jadwal Harian</h3>
                </div>
                <button type="button" onclick="closeEditDayModal()" class="text-slate-400 hover:text-slate-600 p-1"><i class="fa-solid fa-xmark text-xl"></i></button>
            </div>
            <div class="space-y-4">
                <input type="hidden" id="edit-day-date">
                <div>
                    <label for="edit-day-shift1" class="block text-sm font-bold text-slate-700 mb-1.5">Petugas Shift 1 <span class="text-xs font-normal text-brand-600">(08.00 - 17.00)</span></label>
                    <input type="text" id="edit-day-shift1" class="w-full rounded-xl border-2 border-slate-200 px-4 py-2.5 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none">
                </div>
                <div>
                    <label for="edit-day-shift2" class="block text-sm font-bold text-slate-700 mb-1.5">Petugas Shift 2 <span class="text-xs font-normal text-indigo-600">(17.00 - 23.00 & 06.00 - 08.00)</span></label>
                    <input type="text" id="edit-day-shift2" class="w-full rounded-xl border-2 border-slate-200 px-4 py-2.5 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none">
                </div>
                <div>
                    <label for="edit-day-libur" class="block text-sm font-bold text-slate-700 mb-1.5">Petugas Libur (Off)</label>
                    <input type="text" id="edit-day-libur" class="w-full rounded-xl border-2 border-slate-200 px-4 py-2.5 text-base font-medium text-slate-800 focus:border-brand-600 focus:outline-none">
                </div>
            </div>
            <div class="flex justify-end gap-3 mt-6 pt-4 border-t border-slate-100">
                <button type="button" onclick="closeEditDayModal()" class="px-5 py-2.5 rounded-xl font-bold text-slate-600 bg-slate-100 hover:bg-slate-200 transition">Batal</button>
                <button type="button" onclick="saveManualDayEdit()" class="px-5 py-2.5 rounded-xl font-bold text-white bg-brand-600 hover:bg-brand-700 transition">Simpan Perubahan</button>
            </div>
        </div>
    </div>

    <!-- Modal Konfirmasi Custom -->
    <div id="confirm-modal" class="hidden fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-xs flex items-center justify-center p-4 no-print">
        <div class="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200">
            <div class="flex items-center gap-3 text-amber-600 mb-3">
                <div class="w-10 h-10 rounded-full bg-amber-100 flex items-center justify-center text-xl"><i class="fa-solid fa-triangle-exclamation"></i></div>
                <h3 id="modal-title" class="text-lg font-extrabold text-slate-800">Konfirmasi</h3>
            </div>
            <p id="modal-message" class="text-slate-600 text-base mb-6">Apakah Anda yakin?</p>
            <div class="flex justify-end gap-3">
                <button type="button" onclick="closeConfirmModal()" class="px-5 py-2.5 rounded-xl font-bold text-slate-600 bg-slate-100 hover:bg-slate-200 transition">Batal</button>
                <button type="button" id="modal-confirm-btn" class="px-5 py-2.5 rounded-xl font-bold text-white bg-red-600 hover:bg-red-700 transition">Ya, Lanjutkan</button>
            </div>
        </div>
    </div>

    <footer class="bg-white border-t border-slate-200 py-4 mt-8 no-print">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 text-center text-sm text-slate-500">
            Sistem Operasional IT (Python Flask + SQLite) &bull; Data tersimpan aman di database lokal server.
        </div>
    </footer>

    <script>
        const DRAFT_KEY = 'it_handover_python_draft';
        const ROTATION_LABELS = [
            'Shift 1 (Hari 1)', 'Shift 1 (Hari 2)',
            'Shift 2 (Hari 1)', 'Shift 2 (Hari 2)',
            'Libur (Hari 1)', 'Libur (Hari 2)'
        ];

        let pendingTasks = [];
        let archivedReports = [];
        let officersList = [];
        let generatedSchedule = [];
        let isViewingArchive = false;
        let modalCallback = null;

        document.addEventListener('DOMContentLoaded', async () => {
            initDateDefault();
            loadDraftData();
            setupAutoSaveListeners();
            renderPendingTasks();
            await fetchInitialServerData();
        });

        function getTodayISO() {
            const today = new Date();
            return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
        }

        function initDateDefault() {
            const todayStr = getTodayISO();
            document.getElementById('ho-date').value = todayStr;
            document.getElementById('gen-start-date').value = todayStr;
        }

        async function fetchInitialServerData() {
            try {
                const res = await fetch('/api/init');
                const data = await res.json();
                archivedReports = data.reports || [];
                officersList = data.officers || [];
                generatedSchedule = data.schedules || [];
                renderArchiveList();
                renderOfficerConfigList();
                renderScheduleTab();
            } catch (err) {
                showToast('Gagal memuat data dari server Python.', 'error');
            }
        }

        function switchTab(tabName) {
            const tabHandover = document.getElementById('tab-handover');
            const tabSchedule = document.getElementById('tab-schedule');
            const btnHandover = document.getElementById('btn-tab-handover');
            const btnSchedule = document.getElementById('btn-tab-schedule');

            if (tabName === 'handover') {
                tabHandover.classList.remove('hidden');
                tabSchedule.classList.add('hidden');
                btnHandover.className = 'flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-brand-600 text-white shadow-md';
                btnSchedule.className = 'flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-slate-100 text-slate-600 hover:bg-brand-50 hover:text-brand-700';
            } else {
                tabHandover.classList.add('hidden');
                tabSchedule.classList.remove('hidden');
                btnSchedule.className = 'flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-brand-600 text-white shadow-md';
                btnHandover.className = 'flex items-center justify-center gap-3 py-4 px-5 rounded-xl font-bold text-base sm:text-lg transition-all duration-200 bg-slate-100 text-slate-600 hover:bg-brand-50 hover:text-brand-700';
                renderScheduleTab();
            }
        }

        function setupAutoSaveListeners() {
            ['ho-date', 'ho-shift', 'ho-sender', 'ho-receiver', 'ho-tickets', 'ho-notes'].forEach(id => {
                const el = document.getElementById(id);
                if (el) {
                    el.addEventListener('input', () => { clearValidationError(id); triggerAutoSave(); });
                    el.addEventListener('change', () => { clearValidationError(id); triggerAutoSave(); });
                }
            });
        }

        function triggerAutoSave() {
            if (isViewingArchive) return;
            localStorage.setItem(DRAFT_KEY, JSON.stringify(getFormValues()));
        }

        function getFormValues() {
            return {
                date: document.getElementById('ho-date').value,
                shift: document.getElementById('ho-shift').value,
                sender: document.getElementById('ho-sender').value.trim(),
                receiver: document.getElementById('ho-receiver').value.trim(),
                tickets: parseInt(document.getElementById('ho-tickets').value || '0', 10),
                notes: document.getElementById('ho-notes').value,
                tasks: pendingTasks
            };
        }

        function populateFormValues(data) {
            if (!data) return;
            document.getElementById('ho-date').value = data.date || '';
            document.getElementById('ho-shift').value = data.shift || 'Shift 1 (08.00 - 17.00)';
            document.getElementById('ho-sender').value = data.sender || '';
            document.getElementById('ho-receiver').value = data.receiver || '';
            document.getElementById('ho-tickets').value = data.tickets !== undefined ? data.tickets : 0;
            document.getElementById('ho-notes').value = data.notes || '';
            pendingTasks = Array.isArray(data.tasks) ? JSON.parse(JSON.stringify(data.tasks)) : [];
            renderPendingTasks();
        }

        function loadDraftData() {
            try {
                const saved = localStorage.getItem(DRAFT_KEY);
                if (saved) populateFormValues(JSON.parse(saved));
            } catch (e) {}
        }

        function addPendingTask() {
            const input = document.getElementById('new-task-input');
            const text = input.value.trim();
            if (!text) {
                showToast('Silakan ketik deskripsi tugas terlebih dahulu.', 'warning');
                return;
            }
            pendingTasks.push({ id: Date.now(), text: text, completed: false });
            input.value = '';
            renderPendingTasks();
            triggerAutoSave();
        }

        function togglePendingTask(id) {
            const task = pendingTasks.find(t => t.id === id);
            if (task) {
                task.completed = !task.completed;
                renderPendingTasks();
                triggerAutoSave();
            }
        }

        function deletePendingTask(id) {
            pendingTasks = pendingTasks.filter(t => t.id !== id);
            renderPendingTasks();
            triggerAutoSave();
        }

        function renderPendingTasks() {
            const listEl = document.getElementById('pending-tasks-list');
            const emptyMsg = document.getElementById('empty-tasks-msg');
            listEl.innerHTML = '';

            if (pendingTasks.length === 0) {
                emptyMsg.classList.remove('hidden');
                return;
            }
            emptyMsg.classList.add('hidden');

            pendingTasks.forEach(task => {
                const li = document.createElement('li');
                li.className = `flex items-center justify-between gap-3 p-3.5 rounded-xl border-2 transition ${task.completed ? 'bg-slate-50 border-slate-200' : 'bg-white border-brand-100'}`;
                li.innerHTML = `
                    <label class="flex items-center gap-3.5 cursor-pointer flex-grow select-none">
                        <input type="checkbox" ${task.completed ? 'checked' : ''} onchange="togglePendingTask(${task.id})" class="custom-checkbox">
                        <span class="text-base font-medium ${task.completed ? 'line-through text-slate-400' : 'text-slate-800'}">${escapeHTML(task.text)}</span>
                    </label>
                    <button type="button" onclick="deletePendingTask(${task.id})" class="text-slate-400 hover:text-red-600 hover:bg-red-50 p-2 rounded-lg transition no-print">
                        <i class="fa-solid fa-trash-can text-lg"></i>
                    </button>
                `;
                listEl.appendChild(li);
            });
        }

        function validateForm() {
            let isValid = true;
            const sender = document.getElementById('ho-sender');
            const receiver = document.getElementById('ho-receiver');
            if (!sender.value.trim()) {
                sender.classList.add('border-red-500');
                document.getElementById('err-sender').classList.remove('hidden');
                isValid = false;
            }
            if (!receiver.value.trim()) {
                receiver.classList.add('border-red-500');
                document.getElementById('err-receiver').classList.remove('hidden');
                isValid = false;
            }
            if (!isValid) showToast('Mohon lengkapi nama petugas yang menyerahkan dan menerima.', 'error');
            return isValid;
        }

        function clearValidationError(inputId) {
            const el = document.getElementById(inputId);
            if (el) el.classList.remove('border-red-500');
            if (inputId === 'ho-sender') document.getElementById('err-sender').classList.add('hidden');
            if (inputId === 'ho-receiver') document.getElementById('err-receiver').classList.add('hidden');
        }

        async function saveAndArchiveHandover() {
            if (!validateForm()) return;
            const payload = getFormValues();
            try {
                const res = await fetch('/api/handover', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                const result = await res.json();
                if (result.status === 'ok') {
                    archivedReports = result.reports;
                    renderArchiveList();
                    if (isViewingArchive) {
                        isViewingArchive = false;
                        document.getElementById('archive-view-banner').classList.add('hidden');
                    }
                    showToast('Laporan berhasil disimpan ke database Python SQLite!', 'success');
                }
            } catch (err) {
                showToast('Gagal menyimpan laporan ke server.', 'error');
            }
        }

        function renderArchiveList() {
            const container = document.getElementById('archive-list');
            document.getElementById('archive-count-badge').textContent = `${archivedReports.length} Laporan`;
            container.innerHTML = '';

            if (archivedReports.length === 0) {
                container.innerHTML = `
                    <div class="text-center py-8 bg-slate-50 rounded-xl border border-dashed border-slate-300">
                        <i class="fa-regular fa-folder-open text-3xl text-slate-400 mb-2"></i>
                        <p class="text-slate-600 font-medium">Belum ada riwayat laporan di database.</p>
                    </div>`;
                return;
            }

            archivedReports.forEach(item => {
                const ticketCount = parseInt(item.tickets || '0', 10);
                const badgeClass = ticketCount > 0 ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800';
                const div = document.createElement('div');
                div.className = 'flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 rounded-xl border-2 border-slate-100 hover:border-brand-300 bg-slate-50/50 hover:bg-white transition';
                div.innerHTML = `
                    <div class="space-y-1 cursor-pointer flex-grow" onclick="viewArchivedReport('${item.id}')">
                        <div class="flex flex-wrap items-center gap-2">
                            <span class="font-extrabold text-slate-800 text-base">${formatDateIndo(item.date)}</span>
                            <span class="text-xs font-bold bg-brand-100 text-brand-800 px-2.5 py-0.5 rounded-md">${escapeHTML(item.shift)}</span>
                            <span class="text-xs font-bold ${badgeClass} px-2.5 py-0.5 rounded-md">${ticketCount} Tiket Terbuka</span>
                        </div>
                        <p class="text-sm text-slate-600">
                            <span class="font-semibold text-slate-700">${escapeHTML(item.sender)}</span>
                            <i class="fa-solid fa-arrow-right mx-1.5 text-brand-500 text-xs"></i>
                            <span class="font-semibold text-slate-700">${escapeHTML(item.receiver)}</span>
                            <span class="text-xs text-slate-400 ml-2">&bull; Disimpan: ${escapeHTML(item.saved_at)}</span>
                        </p>
                    </div>
                    <div class="flex items-center gap-2 self-end sm:self-center">
                        <button type="button" onclick="viewArchivedReport('${item.id}')" class="bg-white hover:bg-brand-50 text-brand-700 border border-brand-200 font-bold px-3.5 py-2 rounded-lg text-sm transition"><i class="fa-solid fa-eye mr-1"></i> Buka</button>
                        <button type="button" onclick="printArchivedReport('${item.id}')" class="bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-200 font-bold px-3.5 py-2 rounded-lg text-sm transition"><i class="fa-solid fa-print"></i></button>
                        <button type="button" onclick="confirmDeleteArchive('${item.id}')" class="bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 font-bold px-3 py-2 rounded-lg text-sm transition"><i class="fa-solid fa-trash"></i></button>
                    </div>
                `;
                container.appendChild(div);
            });
        }

        function viewArchivedReport(id) {
            const item = archivedReports.find(r => r.id === id);
            if (!item) return;
            isViewingArchive = true;
            document.getElementById('archive-view-banner').classList.remove('hidden');
            populateFormValues(item);
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        function exitArchiveView() {
            isViewingArchive = false;
            document.getElementById('archive-view-banner').classList.add('hidden');
            resetFormToBlank();
            loadDraftData();
        }

        function printArchivedReport(id) {
            viewArchivedReport(id);
            setTimeout(() => printHandoverReport(), 250);
        }

        function confirmDeleteArchive(id) {
            openConfirmModal('Hapus Riwayat Laporan?', 'Laporan ini akan dihapus permanen dari database SQLite. Lanjutkan?', async () => {
                const res = await fetch(`/api/handover/${id}`, { method: 'DELETE' });
                const result = await res.json();
                if (result.status === 'ok') {
                    archivedReports = result.reports;
                    renderArchiveList();
                    showToast('Riwayat laporan berhasil dihapus.', 'info');
                }
            });
        }

        function confirmResetForm() {
            openConfirmModal('Reset Form Handover?', 'Semua isian pada form saat ini akan dikosongkan. Lanjutkan?', () => {
                isViewingArchive = false;
                document.getElementById('archive-view-banner').classList.add('hidden');
                resetFormToBlank();
                localStorage.removeItem(DRAFT_KEY);
                showToast('Form berhasil di-reset.', 'info');
            });
        }

        function resetFormToBlank() {
            initDateDefault();
            document.getElementById('ho-shift').value = 'Shift 1 (08.00 - 17.00)';
            document.getElementById('ho-sender').value = '';
            document.getElementById('ho-receiver').value = '';
            document.getElementById('ho-tickets').value = 0;
            document.getElementById('ho-notes').value = '';
            pendingTasks = [];
            clearValidationError('ho-sender');
            clearValidationError('ho-receiver');
            renderPendingTasks();
        }

        function printHandoverReport() {
            const sender = document.getElementById('ho-sender').value.trim();
            const receiver = document.getElementById('ho-receiver').value.trim();
            document.getElementById('print-sign-sender').textContent = sender ? `( ${sender} )` : '( ........................................ )';
            document.getElementById('print-sign-receiver').textContent = receiver ? `( ${receiver} )` : '( ........................................ )';
            document.getElementById('print-timestamp').textContent = new Date().toLocaleString('id-ID', {
                day: '2-digit', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit'
            });
            document.body.classList.add('printing-handover');
            window.print();
            document.body.classList.remove('printing-handover');
        }

        // =====================================================================
        // TAB 2: GENERATOR JADWAL OTOMATIS (4 KERJA - 2 LIBUR)
        // =====================================================================
        function renderOfficerConfigList() {
            const container = document.getElementById('officer-config-list');
            container.innerHTML = '';

            officersList.forEach((off, idx) => {
                const card = document.createElement('div');
                card.className = 'p-3.5 rounded-xl border-2 border-slate-200 bg-slate-50/60 flex flex-col gap-2.5';
                let optionsHtml = '';
                ROTATION_LABELS.forEach((label, stepIdx) => {
                    const selected = Number(off.offset) === stepIdx ? 'selected' : '';
                    optionsHtml += `<option value="${stepIdx}" ${selected}>Hari ke-${stepIdx + 1}: ${label}</option>`;
                });

                card.innerHTML = `
                    <div class="flex items-center justify-between gap-2">
                        <span class="text-xs font-extrabold uppercase tracking-wider text-brand-700 bg-brand-100 px-2.5 py-0.5 rounded-md">Petugas #${idx + 1}</span>
                        ${officersList.length > 1 ? `<button type="button" onclick="removeOfficerConfigRow('${off.id}')" class="text-slate-400 hover:text-red-600 text-sm p-1 transition"><i class="fa-solid fa-trash-can"></i></button>` : ''}
                    </div>
                    <input type="text" value="${escapeHTML(off.name)}" placeholder="Nama Petugas IT"
                        onchange="updateOfficerConfig('${off.id}', 'name', this.value)"
                        class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-bold text-slate-800 bg-white focus:border-brand-600 focus:outline-none">
                    <div>
                        <label class="block text-[11px] font-semibold text-slate-500 mb-1">Posisi Siklus di Tanggal Mulai:</label>
                        <select onchange="updateOfficerConfig('${off.id}', 'offset', this.value)"
                            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs sm:text-sm font-semibold text-slate-700 bg-white focus:border-brand-600 focus:outline-none">
                            ${optionsHtml}
                        </select>
                    </div>
                `;
                container.appendChild(card);
            });
        }

        function addOfficerConfigRow() {
            officersList.push({
                id: 'off-' + Date.now(),
                name: `Petugas IT ${officersList.length + 1}`,
                offset: (officersList.length * 2) % 6
            });
            renderOfficerConfigList();
        }

        function removeOfficerConfigRow(id) {
            if (officersList.length <= 1) return;
            officersList = officersList.filter(o => o.id !== id);
            renderOfficerConfigList();
        }

        function updateOfficerConfig(id, field, value) {
            const target = officersList.find(o => o.id === id);
            if (!target) return;
            if (field === 'name') target.name = value.trim() || 'Tanpa Nama';
            else if (field === 'offset') target.offset = parseInt(value, 10) || 0;
        }

        async function generateAutoSchedule() {
            const startDate = document.getElementById('gen-start-date').value;
            const duration = parseInt(document.getElementById('gen-duration').value, 10) || 14;
            if (!startDate) {
                showToast('Silakan pilih tanggal mulai jadwal.', 'warning');
                return;
            }
            try {
                const res = await fetch('/api/schedule/generate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ start_date: startDate, duration: duration, officers: officersList })
                });
                const result = await res.json();
                if (result.status === 'ok') {
                    generatedSchedule = result.schedules;
                    renderScheduleTab();
                    showToast(`Jadwal ${duration} hari berhasil di-generate & disimpan di Python!`, 'success');
                }
            } catch (err) {
                showToast('Gagal membuat jadwal otomatis.', 'error');
            }
        }

        function renderScheduleTab() {
            const todayISO = getTodayISO();
            document.getElementById('today-date-label').textContent = new Date().toLocaleDateString('id-ID', {
                weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
            });

            const todayEntry = generatedSchedule.find(item => item.date === todayISO);
            document.getElementById('today-shift1-staff').textContent = (todayEntry && todayEntry.shift1) ? todayEntry.shift1 : 'Belum terjadwal';
            document.getElementById('today-shift2-staff').textContent = (todayEntry && todayEntry.shift2) ? todayEntry.shift2 : 'Belum terjadwal';
            document.getElementById('today-libur-staff').textContent = (todayEntry && todayEntry.libur) ? todayEntry.libur : '-';

            document.getElementById('schedule-range-badge').textContent = `${generatedSchedule.length} Hari Terjadwal`;
            const tbody = document.getElementById('generated-schedule-tbody');
            tbody.innerHTML = '';

            generatedSchedule.forEach(row => {
                const isToday = row.date === todayISO;
                const tr = document.createElement('tr');
                tr.className = isToday ? 'bg-brand-50/80 font-semibold' : 'hover:bg-slate-50 transition';

                const s1 = row.shift1 ? `<span class="inline-flex items-center bg-brand-100/80 text-brand-900 font-bold px-3 py-1 rounded-lg text-xs sm:text-sm">${escapeHTML(row.shift1)}</span>` : `<span class="text-slate-400 italic text-xs">- Kosong -</span>`;
                const s2 = row.shift2 ? `<span class="inline-flex items-center bg-indigo-100/80 text-indigo-900 font-bold px-3 py-1 rounded-lg text-xs sm:text-sm">${escapeHTML(row.shift2)}</span>` : `<span class="text-slate-400 italic text-xs">- Kosong -</span>`;
                const lb = row.libur ? `<span class="inline-flex items-center bg-slate-100 text-slate-700 font-semibold px-3 py-1 rounded-lg text-xs sm:text-sm">${escapeHTML(row.libur)}</span>` : `<span class="text-slate-400 text-xs">-</span>`;

                tr.innerHTML = `
                    <td class="py-3.5 px-5">
                        <div class="flex flex-wrap items-center gap-2">
                            <span class="font-bold text-slate-800">${formatDateIndo(row.date)}</span>
                            ${isToday ? '<span class="bg-brand-600 text-white text-[11px] font-bold px-2.5 py-0.5 rounded-full">Hari Ini</span>' : ''}
                        </div>
                    </td>
                    <td class="py-3.5 px-5">${s1}</td>
                    <td class="py-3.5 px-5">${s2}</td>
                    <td class="py-3.5 px-5">${lb}</td>
                    <td class="py-3.5 px-5 text-center">
                        <button type="button" onclick="openEditDayModal('${row.date}')" class="bg-white hover:bg-brand-600 text-brand-700 hover:text-white border border-brand-200 font-bold text-xs sm:text-sm px-3.5 py-1.5 rounded-lg transition"><i class="fa-solid fa-pen mr-1"></i> Edit</button>
                    </td>
                `;
                tbody.appendChild(tr);
            });
        }

        function openEditDayModal(dateStr) {
            const entry = generatedSchedule.find(item => item.date === dateStr);
            if (!entry) return;
            document.getElementById('edit-day-date').value = entry.date;
            document.getElementById('edit-day-title').textContent = `Edit Jadwal: ${formatDateIndo(entry.date)}`;
            document.getElementById('edit-day-shift1').value = entry.shift1 || '';
            document.getElementById('edit-day-shift2').value = entry.shift2 || '';
            document.getElementById('edit-day-libur').value = entry.libur || '';
            document.getElementById('edit-day-modal').classList.remove('hidden');
        }

        function closeEditDayModal() {
            document.getElementById('edit-day-modal').classList.add('hidden');
        }

        async function saveManualDayEdit() {
            const dateStr = document.getElementById('edit-day-date').value;
            const payload = {
                date: dateStr,
                shift1: document.getElementById('edit-day-shift1').value.trim(),
                shift2: document.getElementById('edit-day-shift2').value.trim(),
                libur: document.getElementById('edit-day-libur').value.trim()
            };
            const res = await fetch('/api/schedule/update', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const result = await res.json();
            if (result.status === 'ok') {
                generatedSchedule = result.schedules;
                closeEditDayModal();
                renderScheduleTab();
                showToast('Perubahan jadwal berhasil disimpan!', 'success');
            }
        }

        function showToast(message, type = 'success') {
            const container = document.getElementById('toast-container');
            const toast = document.createElement('div');
            const styles = {
                success: 'bg-emerald-600 text-white',
                error: 'bg-red-600 text-white',
                warning: 'bg-amber-500 text-white',
                info: 'bg-brand-700 text-white'
            };
            toast.className = `${styles[type] || styles.success} px-4 py-3.5 rounded-xl shadow-lg flex items-center gap-3 font-semibold text-sm pointer-events-auto transition-all duration-300`;
            toast.innerHTML = `<i class="fa-solid fa-circle-info text-lg"></i><span>${escapeHTML(message)}</span>`;
            container.appendChild(toast);
            setTimeout(() => toast.remove(), 3500);
        }

        function openConfirmModal(title, message, onConfirm) {
            document.getElementById('modal-title').textContent = title;
            document.getElementById('modal-message').textContent = message;
            modalCallback = onConfirm;
            document.getElementById('modal-confirm-btn').onclick = () => {
                if (typeof modalCallback === 'function') modalCallback();
                closeConfirmModal();
            };
            document.getElementById('confirm-modal').classList.remove('hidden');
        }

        function closeConfirmModal() {
            document.getElementById('confirm-modal').classList.add('hidden');
            modalCallback = null;
        }

        function formatDateIndo(dateStr) {
            if (!dateStr) return '-';
            const p = dateStr.split('-');
            if (p.length !== 3) return dateStr;
            return new Date(p[0], p[1] - 1, p[2]).toLocaleDateString('id-ID', {
                weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
            });
        }

        function escapeHTML(str) {
            if (!str) return '';
            return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        }
    </script>
</body>
</html>
"""


# ==============================================================================
# ROUTES API FLASK
# ==============================================================================
def fetch_all_reports(conn):
    rows = conn.execute("SELECT * FROM handover_reports ORDER BY rowid DESC").fetchall()
    reports = []
    for r in rows:
        item = dict(r)
        item["tasks"] = json.loads(item.pop("tasks_json") or "[]")
        reports.append(item)
    return reports


def fetch_all_schedules(conn):
    rows = conn.execute("SELECT * FROM schedules ORDER BY date ASC").fetchall()
    return [dict(r) for r in rows]


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/init", methods=["GET"])
def api_init():
    conn = get_db_connection()
    reports = fetch_all_reports(conn)
    officers = [dict(r) for r in conn.execute("SELECT * FROM officers").fetchall()]
    schedules = fetch_all_schedules(conn)
    conn.close()
    return jsonify({"reports": reports, "officers": officers, "schedules": schedules})


@app.route("/api/handover", methods=["POST"])
def api_save_handover():
    data = request.get_json()
    report_id = f"HO-{int(datetime.now().timestamp() * 1000)}"
    saved_at = datetime.now().strftime("%d %b %Y, %H:%M")

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO handover_reports (id, date, shift, sender, receiver, tickets, notes, tasks_json, saved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_id,
            data.get("date", ""),
            data.get("shift", ""),
            data.get("sender", ""),
            data.get("receiver", ""),
            int(data.get("tickets") or 0),
            data.get("notes", ""),
            json.dumps(data.get("tasks") or []),
            saved_at,
        ),
    )
    conn.commit()
    reports = fetch_all_reports(conn)
    conn.close()
    return jsonify({"status": "ok", "reports": reports})


@app.route("/api/handover/<report_id>", methods=["DELETE"])
def api_delete_handover(report_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM handover_reports WHERE id = ?", (report_id,))
    conn.commit()
    reports = fetch_all_reports(conn)
    conn.close()
    return jsonify({"status": "ok", "reports": reports})


@app.route("/api/schedule/generate", methods=["POST"])
def api_generate_schedule():
    data = request.get_json()
    start_date = data.get("start_date")
    duration = int(data.get("duration") or 14)
    officers = data.get("officers") or []

    conn = get_db_connection()
    # Simpan konfigurasi petugas terbaru
    conn.execute("DELETE FROM officers")
    conn.executemany(
        "INSERT INTO officers (id, name, offset) VALUES (?, ?, ?)",
        [(o.get("id"), o.get("name"), int(o.get("offset") or 0)) for o in officers],
    )

    # Generate jadwal baru dan timpa tabel schedules
    new_rows = generate_schedule_rows(start_date, duration, officers)
    conn.execute("DELETE FROM schedules")
    conn.executemany(
        "INSERT INTO schedules (date, shift1, shift2, libur) VALUES (?, ?, ?, ?)",
        [(r["date"], r["shift1"], r["shift2"], r["libur"]) for r in new_rows],
    )
    conn.commit()
    schedules = fetch_all_schedules(conn)
    conn.close()
    return jsonify({"status": "ok", "schedules": schedules})


@app.route("/api/schedule/update", methods=["POST"])
def api_update_schedule():
    data = request.get_json()
    conn = get_db_connection()
    conn.execute(
        "UPDATE schedules SET shift1 = ?, shift2 = ?, libur = ? WHERE date = ?",
        (data.get("shift1", ""), data.get("shift2", ""), data.get("libur", ""), data.get("date")),
    )
    conn.commit()
    schedules = fetch_all_schedules(conn)
    conn.close()
    return jsonify({"status": "ok", "schedules": schedules})


if __name__ == "__main__":
    init_db()
    print("=================================================================")
    print(" Server IT Shift Handover & Jadwal Petugas IT Berjalan!")
    print(" Buka browser di: http://127.0.0.1:5000")
    print("=================================================================")
    app.run(host="0.0.0.0", port=5000, debug=True)
