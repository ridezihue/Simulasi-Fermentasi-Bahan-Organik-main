import math
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk

from config import Config
from exceptions import (
    BacaFileError,
    FermentasiError,
    FormatDataError,
    InputTidakValidError,
)
from gui_logika import (
    CONFIG_KEYS,
    baca_spesifikasi,
    jalankan_semua,
    keterangan,
    ringkasan_akhir,
    simpan_hasil,
    teks_hasil,
)
from models.singkong import Singkong
from pembaca import LaporanSimulasi

BG = "#14171c"
KARTU = "#1c2027"
KARTU_DALAM = "#14171c"
TEKS = "#e8eaed"
REDUP = "#8b93a1"
GARIS = "#2a303a"
AKSEN = "#2fa572"

WARNA_STATUS = {          
    "MENTAH": ("#4b5563", "#ffffff"),
    "FERMENTASI": ("#f5a623", "#111111"),
    "MATANG": ("#2fa572", "#ffffff"),
    "BUSUK": ("#b4533c", "#ffffff"),
}
WARNA_SINGKONG = {"MENTAH": "#efe3c2", "FERMENTASI": "#f3dc8f", "MATANG": "#d9a441", "BUSUK": "#4a4132"}
KULIT_KACANG = "#e6d3a8"

def campur(w1: str, w2: str, t: float) -> str:
    """Warna di antara w1 dan w2 (t = 0..1)."""
    t = max(0.0, min(1.0, t))
    a = [int(w1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(w2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))

class PanelMesin(ctk.CTkFrame):
    """Satu kartu mesin: judul, status, indikator, gambar bahan, dan grafik pH."""

    def __init__(self, master, kode: str):
        super().__init__(master, fg_color=KARTU, corner_radius=12)
        self.kode = kode
        self.hasil = None
        self.jam = 0
        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text=f"Mesin {kode}", text_color=REDUP, font=ctk.CTkFont(size=12)
                     ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 0))
        kepala = ctk.CTkFrame(self, fg_color="transparent")
        kepala.grid(row=1, column=0, sticky="ew", padx=14)
        kepala.grid_columnconfigure(0, weight=1)
        self.judul = ctk.CTkLabel(kepala, text="", font=ctk.CTkFont(size=18, weight="bold"))
        self.judul.grid(row=0, column=0, sticky="w")
        self.badge = ctk.CTkLabel(kepala, text="", corner_radius=8, width=110, height=30,
                                  font=ctk.CTkFont(size=13, weight="bold"))
        self.badge.grid(row=0, column=1, sticky="e")

        self.ket = ctk.CTkLabel(self, text="", anchor="w", font=ctk.CTkFont(size=13))
        self.ket.grid(row=2, column=0, sticky="ew", padx=14, pady=(6, 0))
        self.info = ctk.CTkLabel(self, text="", anchor="w", text_color=REDUP, font=ctk.CTkFont(size=12))
        self.info.grid(row=3, column=0, sticky="ew", padx=14, pady=(2, 8))

        ind = ctk.CTkFrame(self, fg_color=KARTU_DALAM, corner_radius=8)
        ind.grid(row=4, column=0, sticky="ew", padx=14)
        ind.grid_columnconfigure(0, weight=1)
        self.ind_judul = ctk.CTkLabel(ind, text="", font=ctk.CTkFont(size=13, weight="bold"))
        self.ind_judul.grid(row=0, column=0, sticky="w", padx=10, pady=(8, 0))
        self.ind_nilai = ctk.CTkLabel(ind, text="", font=ctk.CTkFont(size=13, weight="bold"))
        self.ind_nilai.grid(row=0, column=1, sticky="e", padx=10, pady=(8, 0))
        self.bar = ctk.CTkProgressBar(ind, height=10, progress_color="#e6d28a", fg_color="#2b2f38")
        self.bar.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=4)
        self.ind_ket = ctk.CTkLabel(ind, text="", text_color=REDUP, font=ctk.CTkFont(size=11))
        self.ind_ket.grid(row=2, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 8))

        self.gambar = tk.Canvas(self, height=210, bg=KARTU_DALAM, highlightthickness=0)
        self.gambar.grid(row=5, column=0, sticky="ew", padx=14, pady=(10, 0))
        self.grafik = tk.Canvas(self, height=150, bg=KARTU_DALAM, highlightthickness=0)
        self.grafik.grid(row=6, column=0, sticky="ew", padx=14, pady=(10, 14))
        self.gambar.bind("<Configure>", lambda e: self._gambar())
        self.grafik.bind("<Configure>", lambda e: self._grafik())

    def tampilkan(self, hasil, jam: int) -> None:
        self.hasil, self.jam = hasil, jam
        h = hasil
        snap = h.snapshot_pada(jam)
        s = h.spesifikasi
        self.judul.configure(text=f"{h.nama_bahan} → {h.nama_produk}")
        latar, teks = WARNA_STATUS[snap.status]
        self.badge.configure(text=snap.status.capitalize(), fg_color=latar, text_color=teks)
        self.ket.configure(text=keterangan(h, snap))
        self.info.configure(
            text=f"Jam {snap.jam} · pH {snap.ph:.2f} · Tekstur {snap.tekstur:.0f} · {s.suhu:g} °C · "
                 f"{'kedap udara' if s.kedap else 'udara terbuka'}")
        if issubclass(h.kelas, Singkong):
            self.ind_judul.configure(text="Glukosa tersisa")
            self.ind_ket.configure(text="Matang saat habis")
            self.bar.configure(progress_color="#e6d28a")
            nilai = snap.sisa
            self.bar.set(nilai / h.target if h.target else 0)
        else:
            self.ind_judul.configure(text="Miselium")
            self.ind_ket.configure(text="Matang saat penuh")
            self.bar.configure(progress_color="#f1f1ea")
            nilai = snap.sisa
            self.bar.set(min(1.0, nilai / h.target) if h.target else 0)
        self.ind_nilai.configure(text=f"{nilai:.1f} / {h.target:.1f}")
        self._gambar()
        self._grafik()

    def _gambar(self) -> None:
        c = self.gambar
        c.delete("all")
        if self.hasil is None:
            return
        w = max(c.winfo_width(), 200)
        h_c = max(c.winfo_height(), 120)
        snap = self.hasil.snapshot_pada(self.jam)
        if issubclass(self.hasil.kelas, Singkong):
            self._gambar_singkong(c, w, h_c, snap)
        else:
            self._gambar_kedelai(c, w, h_c, snap)

    def _gambar_singkong(self, c, w, h, snap) -> None:
        kedap = self.hasil.spesifikasi.kedap
        lebar, tinggi = min(w * 0.55, 250), h - 70
        x0, y0 = (w - lebar) / 2, 36
        x1, y1 = x0 + lebar, y0 + tinggi
        if kedap:
            c.create_rectangle(x0 - 6, y0 - 14, x1 + 6, y0 - 4, fill="#5b6475", outline="")
        c.create_rectangle(x0, y0, x1, y1, outline="#c5d3ff" if kedap else "#7a8394", width=2,
                           dash=() if kedap else (6, 4))
        warna = WARNA_SINGKONG[snap.status]
        garis = "#ffffff" if snap.status == "FERMENTASI" else "#5b5240"
        for i in range(6):
            cx = x0 + lebar * (0.2 + 0.3 * (i % 3))
            cy = y0 + tinggi * (0.3 if i < 3 else 0.68)
            c.create_oval(cx - 20, cy - 12, cx + 20, cy + 12, fill=warna, outline=garis,
                          width=2 if snap.status == "FERMENTASI" else 1)
            if snap.status == "BUSUK":
                c.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill="#8be15a", outline="")
        if snap.status == "FERMENTASI" and kedap:  
            for k in range(3):
                fase = (snap.jam * 0.13 + k / 3) % 1
                bx = x0 + lebar * (0.2 + 0.3 * k) + 12
                by = y1 - 8 - fase * (tinggi - 16)
                c.create_oval(bx - 4, by - 4, bx + 4, by + 4, outline="#ffffff")
        c.create_text(w / 2, y1 + 18, fill="#c5d3ff" if kedap else REDUP,
                      text="Wadah kedap udara" if kedap else "Wadah terbuka", font=("Arial", 10))

    def _gambar_kedelai(self, c, w, h, snap) -> None:
        kedap = self.hasil.spesifikasi.kedap
        lebar, tinggi = min(w * 0.82, 380), h - 76
        x0, y0 = (w - lebar) / 2, 20
        x1, y1 = x0 + lebar, y0 + tinggi
        c.create_rectangle(x0, y0, x1, y1, fill="#7a5230", outline="#9c6d40")
        if kedap: 
            c.create_rectangle(x0 + 6, y0 + 6, x1 - 6, y1 - 6, outline="#ff9a8a", width=2, dash=(6, 4))
        frac = snap.sisa / self.hasil.target if self.hasil.target else 0
        if snap.status == "BUSUK":
            warna = "#4a4132"
        else:
            warna = campur(KULIT_KACANG, "#f6f6f0", frac)  
        bw, bh = lebar * 0.26, tinggi * 0.34
        for r in range(2):
            for k in range(3):
                bx = x0 + lebar * (0.05 + 0.32 * k)
                by = y0 + tinggi * (0.1 + 0.46 * r)
                c.create_rectangle(bx, by, bx + bw, by + bh, fill=warna, outline="#d8cdb0")
                for d in range(5):
                    dx = bx + bw * (0.12 + 0.19 * d)
                    c.create_oval(dx - 2, by + bh / 2 - 2, dx + 2, by + bh / 2 + 2,
                                  fill="#8be15a" if snap.status == "BUSUK" else "#cdb98a", outline="")
        if kedap:
            c.create_text(w / 2, y1 + 22, fill="#ff9a8a", font=("Arial", 10),
                          text="Bungkus rapat: jamur kekurangan udara")
        else:
            c.create_text(w / 2, y1 + 22, fill="#7ddc9a", font=("Arial", 10),
                          text="Bungkus terbuka: jamur mendapat udara")

    def _grafik(self) -> None:
        c = self.grafik
        c.delete("all")
        if self.hasil is None:
            return
        w, h = max(c.winfo_width(), 200), max(c.winfo_height(), 100)
        snaps = self.hasil.snapshots
        total = max(1, self.hasil.spesifikasi.jam)
        ph = [s.ph for s in snaps]
        batas = self.hasil.config["PH_MINIMUM_AMAN"]
        singkong = issubclass(self.hasil.kelas, Singkong)
        lo = math.floor(min(ph + ([batas] if singkong else [])) - 0.5)
        hi = math.ceil(max(ph) + 0.5)
        hi = lo + 3 * math.ceil((hi - lo) / 3)  
        kiri, kanan, atas, bawah = 38, 12, 24, 22

        def px(j):
            return kiri + (w - kiri - kanan) * j / total

        def py(v):
            return atas + (h - atas - bawah) * (1 - (v - lo) / (hi - lo))

        for k in range(4): 
            v = lo + (hi - lo) * k / 3
            c.create_line(kiri, py(v), w - kanan, py(v), fill=GARIS)
            c.create_text(kiri - 6, py(v), text=f"{v:.0f}", fill=REDUP, anchor="e", font=("Arial", 9))
        c.create_text(kiri, 10, text="pH per jam", fill=TEKS, anchor="w", font=("Arial", 10, "bold"))
        c.create_text(kiri, h - 8, text="jam 0", fill=REDUP, anchor="w", font=("Arial", 9))
        c.create_text(w - kanan, h - 8, text=f"jam {total}", fill=REDUP, anchor="e", font=("Arial", 9))
        if singkong:
            c.create_line(kiri, py(batas), w - kanan, py(batas), fill="#e05d5d", dash=(4, 3))
            c.create_text(w - kanan, 10, text=f"batas aman pH {batas:g}", fill="#e05d5d",
                          anchor="e", font=("Arial", 9))
        jam = min(self.jam, total)
        titik = [(px(s.jam), py(s.ph)) for s in snaps]
        c.create_line(*[v for p in titik for v in p], fill="#3b4350", width=2)          
        if jam > 0:
            c.create_line(*[v for p in titik[: jam + 1] for v in p], fill="#ffffff", width=2) 
        x, y = titik[jam]
        c.create_line(x, atas, x, h - bawah, fill="#5b6475")
        c.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#f5a623", outline="")

class Aplikasi(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        self.title("Simulasi Fermentasi Bahan Organik")
        self.geometry("1320x820")
        self.minsize(1120, 720)
        self.configure(fg_color=BG)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.hasil = {}
        self.jam = 0
        self.maks = 1
        self.berjalan = False
        self.isian = {}
        self._buat_sidebar()
        self._buat_utama()
        self._terapkan()

    def _buat_sidebar(self) -> None:
        kolom = ctk.CTkFrame(self, fg_color=KARTU, corner_radius=12, width=320)
        kolom.grid(row=0, column=0, sticky="ns", padx=(16, 8), pady=16)
        kolom.grid_propagate(False)
        kolom.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(kolom, text="Pengaturan", font=ctk.CTkFont(size=18, weight="bold")
                     ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))
        isi = ctk.CTkScrollableFrame(kolom, fg_color="transparent", width=270)
        isi.grid(row=1, column=0, sticky="nsew", padx=6)

        defaults = {"A": ("2.5", "31", "50", "5", True), "B": ("1.0", "30", "100", "10", False)}
        judul = {"A": "Singkong → Tape", "B": "Kedelai → Tempe"}
        petunjuk = {
            "A": "Ya: wadah tertutup rapat. Tape hanya jadi jika kedap udara.",
            "B": "Tidak: tempe butuh udara. Jika dibungkus rapat, tempe gagal.",
        }
        for kode in ("A", "B"):
            ctk.CTkLabel(isi, text=f"Mesin {kode}", text_color=REDUP, anchor="w"
                         ).pack(fill="x", padx=8, pady=(10, 0))
            ctk.CTkLabel(isi, text=judul[kode], anchor="w", font=ctk.CTkFont(size=15, weight="bold")
                         ).pack(fill="x", padx=8, pady=(0, 4))
            d = defaults[kode]
            self.isian[kode] = {
                "berat": self._isian(isi, "Berat awal (kg)", d[0]),
                "suhu": self._isian(isi, "Suhu (0–60 °C)", d[1]),
                "jam": self._isian(isi, "Total jam", d[2]),
                "interval": self._isian(isi, "Tabel tiap (jam)", d[3]),
            }
            baris = ctk.CTkFrame(isi, fg_color="transparent")
            baris.pack(fill="x", padx=8, pady=2)
            ctk.CTkLabel(baris, text="Kedap udara", anchor="w").pack(side="left")
            seg = ctk.CTkSegmentedButton(baris, values=["Ya", "Tidak"], width=110)
            seg.set("Ya" if d[4] else "Tidak")
            seg.pack(side="right")
            self.isian[kode]["kedap"] = seg
            ctk.CTkLabel(isi, text=petunjuk[kode], text_color=REDUP, anchor="w", justify="left",
                         wraplength=250, font=ctk.CTkFont(size=11)).pack(fill="x", padx=8, pady=(2, 6))

        ctk.CTkLabel(isi, text="Model (config.py)", text_color=REDUP, anchor="w"
                     ).pack(fill="x", padx=8, pady=(12, 0))
        ctk.CTkLabel(isi, text="Konfigurasi", anchor="w", font=ctk.CTkFont(size=15, weight="bold")
                     ).pack(fill="x", padx=8, pady=(0, 4))
        self.isian_config = {k: self._isian(isi, k, f"{getattr(Config, k):g}") for k in CONFIG_KEYS}

        bawah = ctk.CTkFrame(kolom, fg_color="transparent")
        bawah.grid(row=2, column=0, sticky="ew", padx=12, pady=(6, 12))
        bawah.grid_columnconfigure(0, weight=1)
        ctk.CTkButton(bawah, text="Terapkan & mulai ulang", command=self._terapkan
                      ).grid(row=0, column=0, sticky="ew")
        self.pesan = ctk.CTkLabel(bawah, text="", wraplength=280, justify="left", anchor="w",
                                  font=ctk.CTkFont(size=12))
        self.pesan.grid(row=1, column=0, sticky="ew", pady=(8, 0))

    def _isian(self, parent, label: str, nilai: str) -> ctk.CTkEntry:
        baris = ctk.CTkFrame(parent, fg_color="transparent")
        baris.pack(fill="x", padx=8, pady=2)
        ctk.CTkLabel(baris, text=label, anchor="w").pack(side="left")
        entry = ctk.CTkEntry(baris, width=100, justify="right")
        entry.insert(0, nilai)
        entry.pack(side="right")
        entry.bind("<Return>", lambda e: self._terapkan())
        return entry

    def _buat_utama(self) -> None:
        utama = ctk.CTkFrame(self, fg_color="transparent")
        utama.grid(row=0, column=1, sticky="nsew", padx=(8, 16), pady=16)
        utama.grid_columnconfigure(0, weight=1)
        utama.grid_rowconfigure(0, weight=1)

        self.tab = ctk.CTkTabview(utama, fg_color=BG)
        self.tab.grid(row=0, column=0, sticky="nsew")
        t_sim = self.tab.add("Simulasi")
        t_hasil = self.tab.add("Hasil")

        t_sim.grid_columnconfigure((0, 1), weight=1, uniform="panel")
        t_sim.grid_rowconfigure(0, weight=1)
        self.panel = {"A": PanelMesin(t_sim, "A"), "B": PanelMesin(t_sim, "B")}
        self.panel["A"].grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.panel["B"].grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        t_hasil.grid_columnconfigure(0, weight=1)
        t_hasil.grid_rowconfigure(1, weight=1)
        tombol = ctk.CTkFrame(t_hasil, fg_color="transparent")
        tombol.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkButton(tombol, text="Simpan hasil (CSV, JSON, TXT)", command=self._simpan).pack(side="left")
        ctk.CTkButton(tombol, text="Buka hasil tersimpan…", fg_color="#3a4150", hover_color="#4a5262",
                      command=self._buka).pack(side="left", padx=8)
        self.info_hasil = ctk.CTkLabel(tombol, text="", anchor="w", wraplength=700, justify="left")
        self.info_hasil.pack(side="left", padx=8)
        self.kotak = ctk.CTkTextbox(t_hasil, fg_color=KARTU, font=ctk.CTkFont(family="Courier", size=12))
        self.kotak.grid(row=1, column=0, sticky="nsew")

        kontrol = ctk.CTkFrame(utama, fg_color=KARTU, corner_radius=12)
        kontrol.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        kontrol.grid_columnconfigure(4, weight=1)
        self.tombol_jalan = ctk.CTkButton(kontrol, text="▶  Lanjut", width=110, command=self._toggle)
        self.tombol_jalan.grid(row=0, column=0, padx=(14, 6), pady=12)
        ctk.CTkButton(kontrol, text="Ulang", width=80, fg_color="#3a4150", hover_color="#4a5262",
                      command=self._ulang).grid(row=0, column=1, padx=6)
        self.kecepatan = ctk.CTkOptionMenu(kontrol, values=["1x", "2x", "5x", "10x"], width=70)
        self.kecepatan.set("2x")
        self.kecepatan.grid(row=0, column=2, padx=6)
        ctk.CTkLabel(kontrol, text="kecepatan", text_color=REDUP).grid(row=0, column=3, padx=(0, 10))
        self.slider = ctk.CTkSlider(kontrol, from_=0, to=1, number_of_steps=1, command=self._geser)
        self.slider.grid(row=0, column=4, sticky="ew", padx=8)
        self.label_jam = ctk.CTkLabel(kontrol, text="Jam 0 / 0", width=110, anchor="e",
                                      font=ctk.CTkFont(size=14, weight="bold"))
        self.label_jam.grid(row=0, column=5, padx=14)

        self.status = ctk.CTkLabel(utama, text="", anchor="w", text_color=REDUP)
        self.status.grid(row=2, column=0, sticky="ew", padx=6, pady=(8, 0))

    def _pesan(self, teks: str, galat: bool = False) -> None:
        self.pesan.configure(text=teks, text_color="#ff7b72" if galat else "#7ddc9a")

    def _terapkan(self) -> None:
        self._jeda()
        try:
            spek = {
                kode: baca_spesifikasi(
                    kode, f["berat"].get(), f["suhu"].get(),
                    f["kedap"].get() == "Ya", f["jam"].get(), f["interval"].get())
                for kode, f in self.isian.items()
            }
            config = {k: e.get() for k, e in self.isian_config.items()}
            hasil = jalankan_semua(spek, config)
        except InputTidakValidError as e:      
            self._pesan(f"Input tidak valid: {e}", galat=True)
            return
        except FermentasiError as e:
            self._pesan(f"Error simulasi: {e}", galat=True)
            return
        except Exception as e: 
            self._pesan(f"Kesalahan tak terduga ({type(e).__name__}): {e}", galat=True)
            raise
        self.hasil = hasil
        self.maks = max(h.spesifikasi.jam for h in hasil.values())
        self.slider.configure(to=self.maks, number_of_steps=self.maks)
        self.status.configure(text=ringkasan_akhir(hasil))
        self._isi_hasil()
        self._pesan("Pengaturan diterapkan. Tekan Lanjut untuk memulai.")
        self._set_jam(0)

    def _set_jam(self, jam: int) -> None:
        self.jam = max(0, min(int(jam), self.maks))
        self.slider.set(self.jam)
        self.label_jam.configure(text=f"Jam {self.jam} / {self.maks}")
        for kode, panel in self.panel.items():
            panel.tampilkan(self.hasil[kode], self.jam)

    def _geser(self, nilai) -> None:
        self._set_jam(round(nilai))

    def _toggle(self) -> None:
        if self.berjalan:
            self._jeda()
            return
        if self.jam >= self.maks:
            self._set_jam(0)
        self.berjalan = True
        self.tombol_jalan.configure(text="⏸  Jeda")
        self._langkah()

    def _jeda(self) -> None:
        self.berjalan = False
        self.tombol_jalan.configure(text="▶  Lanjut")

    def _ulang(self) -> None:
        self._jeda()
        self._set_jam(0)

    def _langkah(self) -> None:
        if not self.berjalan:
            return
        if self.jam >= self.maks:
            self._jeda()
            return
        self._set_jam(self.jam + 1)
        pengali = int(self.kecepatan.get().rstrip("x"))
        self.after(max(10, 160 // pengali), self._langkah)

    def _tulis(self, teks: str) -> None:
        self.kotak.configure(state="normal")
        self.kotak.delete("1.0", "end")
        self.kotak.insert("1.0", teks)
        self.kotak.configure(state="disabled")

    def _isi_hasil(self) -> None:
        self._tulis("\n\n".join(teks_hasil(h) for h in self.hasil.values()))
        self.info_hasil.configure(text="")

    def _simpan(self) -> None:
        file, galat = simpan_hasil(self.hasil, folder="hasil")
        if galat:
            self.info_hasil.configure(text="Sebagian gagal: " + "; ".join(galat), text_color="#ff7b72")
        else:
            self.info_hasil.configure(text=f"{len(file)} file tersimpan di folder 'hasil'.",
                                      text_color="#7ddc9a")

    def _buka(self) -> None:
        path = filedialog.askopenfilename(
            title="Buka hasil tersimpan", initialdir="hasil",
            filetypes=[("Hasil simulasi", "*.json *.csv"), ("Semua file", "*.*")])
        if not path:
            return
        try:
            if path.lower().endswith(".csv"):
                laporan = LaporanSimulasi.dari_csv(path)
            else:
                laporan = LaporanSimulasi.dari_json(path)
            ph = laporan.rata_rata_ph()
        except (BacaFileError, FormatDataError) as e:
            self.info_hasil.configure(text=f"Gagal membuka: {e}", text_color="#ff7b72")
            return
        matang = laporan.jam_pertama_status("MATANG")
        self.info_hasil.configure(
            text=f"Dimuat: {path} — {len(laporan.riwayat)} baris, rata-rata pH {ph:.2f}, "
                 f"MATANG pertama jam {matang if matang is not None else '-'}",
            text_color="#7ddc9a")

def jalankan_gui() -> None:
    Aplikasi().mainloop()

if __name__ == "__main__":
    jalankan_gui()
