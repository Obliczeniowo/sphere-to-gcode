import math
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure


class GRBLViewer3DApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Przeglądarka G-code (GRBL) + Podgląd 3D z filtrem Z")
        self.root.geometry("1380x800")
        self.root.configure(bg="#1e1e1e")

        self.aktualna_sciezka = None
        self.segmenty_3d = []
        self.granice_xyz = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        self.global_z_min = 0.0
        self.global_z_max = 10.0
        self._blokuj_aktualizacje_suwakow = False

        self._zbuduj_interfejs()
        self._konfiguruj_kolory_skladni()

    def _zbuduj_interfejs(self):
        toolbar = tk.Frame(self.root, bg="#252526", pady=6, padx=8)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        btn_otworz = tk.Button(
            toolbar,
            text="Otwórz plik G-code",
            command=self.otworz_plik,
            bg="#0e639c",
            fg="white",
            activebackground="#1177bb",
            activeforeground="white",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        btn_otworz.pack(side=tk.LEFT, padx=(0, 8))

        btn_odswiez = tk.Button(
            toolbar,
            text="Odśwież z dysku",
            command=self.odswiez_plik,
            bg="#3c3c3c",
            fg="#cccccc",
            activebackground="#505050",
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        btn_odswiez.pack(side=tk.LEFT, padx=(0, 8))

        btn_przerysuj = tk.Button(
            toolbar,
            text="Przerysuj z edytora",
            command=self.przelicz_i_rysuj,
            bg="#6a1b9a",
            fg="white",
            activebackground="#8e24aa",
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        btn_przerysuj.pack(side=tk.LEFT, padx=(0, 8))

        btn_wyczysc_kom = tk.Button(
            toolbar,
            text="Czysty GRBL (usuń komentarze)",
            command=self.oczysc_pod_grbl,
            bg="#3c3c3c",
            fg="#cccccc",
            activebackground="#505050",
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        btn_wyczysc_kom.pack(side=tk.LEFT, padx=(0, 8))

        btn_zapisz = tk.Button(
            toolbar,
            text="Zapisz jako...",
            command=self.zapisz_jako,
            bg="#2e7d32",
            fg="white",
            activebackground="#388e3c",
            activeforeground="white",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        btn_zapisz.pack(side=tk.RIGHT)

        # Podzielony widok: lewa strona (kod) | prawa strona (wykres 3D + filtr Z)
        paned = tk.PanedWindow(self.root, orient=tk.HORIZONTAL, bg="#2d2d2d", sashwidth=6)
        paned.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # --- LEWY PANEL: EDYTOR KODU ---
        left_frame = tk.Frame(paned, bg="#1e1e1e")
        paned.add(left_frame, width=540)

        self.line_numbers = tk.Text(
            left_frame,
            width=6,
            padx=6,
            pady=6,
            takefocus=0,
            border=0,
            background="#252526",
            foreground="#858585",
            state="disabled",
            font=("Consolas", 10),
            wrap="none",
        )
        self.line_numbers.pack(side=tk.LEFT, fill=tk.Y)

        self.text_area = scrolledtext.ScrolledText(
            left_frame,
            wrap=tk.NONE,
            background="#1e1e1e",
            foreground="#d4d4d4",
            insertbackground="white",
            selectbackground="#264f78",
            border=0,
            padx=8,
            pady=6,
            font=("Consolas", 10),
            undo=True,
        )
        self.text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.text_area.vbar.config(command=self._on_scroll)
        self.text_area.bind("<MouseWheel>", self._on_mousewheel)
        self.text_area.bind("<Button-4>", self._on_mousewheel)
        self.text_area.bind("<Button-5>", self._on_mousewheel)
        self.text_area.bind("<KeyRelease>", self._on_text_change)

        # --- PRAWY PANEL: PODGLĄD 3D + FILTR Z ---
        right_frame = tk.Frame(paned, bg="#1e1e1e")
        paned.add(right_frame)

        # Panel filtrowania po wysokości Z (na dole prawego panelu)
        filter_frame = tk.Frame(right_frame, bg="#252526", padx=10, pady=8)
        filter_frame.pack(side=tk.BOTTOM, fill=tk.X)

        tk.Label(
            filter_frame,
            text="Filtr wysokości Z [mm]:",
            bg="#252526",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 10))

        # Suwak i pole Z MIN (od)
        tk.Label(filter_frame, text="Z od:", bg="#252526", fg="#9cdcfe", font=("Segoe UI", 9)).grid(
            row=0, column=1, padx=(0, 4)
        )
        self.z_min_var = tk.DoubleVar(value=0.0)
        self.entry_z_min = tk.Entry(
            filter_frame,
            textvariable=self.z_min_var,
            width=8,
            bg="#1e1e1e",
            fg="white",
            insertbackground="white",
            relief=tk.FLAT,
            font=("Consolas", 9),
        )
        self.entry_z_min.grid(row=0, column=2, padx=(0, 8))
        self.entry_z_min.bind("<Return>", self._on_entry_z_change)

        self.scale_z_min = tk.Scale(
            filter_frame,
            from_=0.0,
            to=10.0,
            resolution=0.05,
            orient=tk.HORIZONTAL,
            variable=self.z_min_var,
            command=self._on_slider_z_min,
            showvalue=False,
            bg="#252526",
            fg="white",
            troughcolor="#1e1e1e",
            highlightthickness=0,
            length=180,
        )
        self.scale_z_min.grid(row=0, column=3, padx=(0, 14))

        # Suwak i pole Z MAX (do)
        tk.Label(filter_frame, text="Z do:", bg="#252526", fg="#9cdcfe", font=("Segoe UI", 9)).grid(
            row=0, column=4, padx=(0, 4)
        )
        self.z_max_var = tk.DoubleVar(value=10.0)
        self.entry_z_max = tk.Entry(
            filter_frame,
            textvariable=self.z_max_var,
            width=8,
            bg="#1e1e1e",
            fg="white",
            insertbackground="white",
            relief=tk.FLAT,
            font=("Consolas", 9),
        )
        self.entry_z_max.grid(row=0, column=5, padx=(0, 8))
        self.entry_z_max.bind("<Return>", self._on_entry_z_change)

        self.scale_z_max = tk.Scale(
            filter_frame,
            from_=0.0,
            to=10.0,
            resolution=0.05,
            orient=tk.HORIZONTAL,
            variable=self.z_max_var,
            command=self._on_slider_z_max,
            showvalue=False,
            bg="#252526",
            fg="white",
            troughcolor="#1e1e1e",
            highlightthickness=0,
            length=180,
        )
        self.scale_z_max.grid(row=0, column=6, padx=(0, 12))

        btn_reset_z = tk.Button(
            filter_frame,
            text="Pełny zakres Z",
            command=self.resetuj_filtr_z,
            bg="#3c3c3c",
            fg="white",
            activebackground="#505050",
            activeforeground="white",
            relief=tk.FLAT,
            padx=8,
            pady=2,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        btn_reset_z.grid(row=0, column=7)

        # Wykres 3D Matplotlib
        self.fig = Figure(figsize=(6, 6), dpi=100, facecolor="#1e1e1e")
        self.ax = self.fig.add_subplot(111, projection="3d")
        self._stylizuj_osie_3d()

        self.canvas = FigureCanvasTkAgg(self.fig, master=right_frame)
        self.canvas_widget = self.canvas.get_tk_widget()
        self.canvas_widget.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        nav_toolbar = NavigationToolbar2Tk(self.canvas, right_frame)
        nav_toolbar.update()

        # Dolny pasek statusu
        self.status_var = tk.StringVar(value="Gotowy. Wczytaj plik G-code, aby wyświetlić kod i podgląd 3D.")
        status_bar = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg="#007acc",
            fg="white",
            anchor=tk.W,
            padx=10,
            pady=4,
            font=("Segoe UI", 9),
        )
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def _stylizuj_osie_3d(self):
        self.ax.set_facecolor("#1e1e1e")
        self.ax.tick_params(colors="#cccccc", labelsize=8)
        self.ax.xaxis.label.set_color("#cccccc")
        self.ax.yaxis.label.set_color("#cccccc")
        self.ax.zaxis.label.set_color("#cccccc")
        self.ax.title.set_color("white")
        self.ax.xaxis.pane.fill = False
        self.ax.yaxis.pane.fill = False
        self.ax.zaxis.pane.fill = False
        self.ax.grid(True, color="#333333", linestyle=":")
        self.ax.set_xlabel("X [mm]")
        self.ax.set_ylabel("Y [mm]")
        self.ax.set_zlabel("Z [mm]")

    def _konfiguruj_kolory_skladni(self):
        self.text_area.tag_configure("komentarz", foreground="#6a9955", font=("Consolas", 10, "italic"))
        self.text_area.tag_configure("g0", foreground="#f44747", font=("Consolas", 10, "bold"))
        self.text_area.tag_configure("g1", foreground="#4ec9b0", font=("Consolas", 10, "bold"))
        self.text_area.tag_configure("g2_g3", foreground="#569cd6", font=("Consolas", 10, "bold"))
        self.text_area.tag_configure("g_inne", foreground="#c586c0")
        self.text_area.tag_configure("m_kod", foreground="#dcdcaa", font=("Consolas", 10, "bold"))
        self.text_area.tag_configure("osie", foreground="#9cdcfe")
        self.text_area.tag_configure("parametry", foreground="#ce9178")
        self.text_area.tag_configure("ostrzezenie_grbl", background="#5a1d1d", foreground="#ff8080")

    def _on_scroll(self, *args):
        self.text_area.yview(*args)
        self.line_numbers.yview(*args)

    def _on_mousewheel(self, event):
        if event.num == 4 or getattr(event, "delta", 0) > 0:
            self.text_area.yview_scroll(-3, "units")
            self.line_numbers.yview_scroll(-3, "units")
        elif event.num == 5 or getattr(event, "delta", 0) < 0:
            self.text_area.yview_scroll(3, "units")
            self.line_numbers.yview_scroll(3, "units")
        return "break"

    def _on_text_change(self, event=None):
        self._aktualizuj_numery_linii()
        self._podswietl_skladnie()

    def _aktualizuj_numery_linii(self):
        liczba_linii = int(self.text_area.index("end-1c").split(".")[0])
        numery = "\n".join(str(i) for i in range(1, liczba_linii + 1))

        self.line_numbers.config(state="normal")
        self.line_numbers.delete("1.0", tk.END)
        self.line_numbers.insert("1.0", numery)
        self.line_numbers.config(state="disabled")
        self.line_numbers.yview_moveto(self.text_area.yview()[0])

    def _podswietl_skladnie(self):
        tagi = ["komentarz", "g0", "g1", "g2_g3", "g_inne", "m_kod", "osie", "parametry", "ostrzezenie_grbl"]
        for tag in tagi:
            self.text_area.tag_remove(tag, "1.0", tk.END)

        tresc = self.text_area.get("1.0", tk.END)
        linie = tresc.splitlines()

        wzorce = [
            (r"\(.*?\)|;.*", "komentarz"),
            (r"\bG0?0\b", "g0"),
            (r"\bG0?1\b", "g1"),
            (r"\bG0?[23]\b", "g2_g3"),
            (r"\bG\d+(?:\.\d+)?\b", "g_inne"),
            (r"\bM\d+\b", "m_kod"),
            (r"\b[XYZ][+-]?\d*\.?\d+\b", "osie"),
            (r"\b[FSIJKR][+-]?\d*\.?\d+\b", "parametry"),
        ]

        for nr_linii, linia in enumerate(linie, start=1):
            if linia.strip() == "%":
                self.text_area.tag_add("ostrzezenie_grbl", f"{nr_linii}.0", f"{nr_linii}.end")
                continue

            for wzorzec, tag in wzorce:
                for dopasowanie in re.finditer(wzorzec, linia, re.IGNORECASE):
                    start_col, end_col = dopasowanie.span()
                    self.text_area.tag_add(tag, f"{nr_linii}.{start_col}", f"{nr_linii}.{end_col}")

    def _parsuj_gcode_do_3d(self, tresc: str):
        segmenty = []
        akt_x, akt_y, akt_z = 0.0, 0.0, 0.0
        tryb_ruchu = "G0"
        absolutny = True

        wszystkie_x, wszystkie_y, wszystkie_z = [], [], []

        for linia in tresc.splitlines():
            czysta = re.sub(r"\(.*?\)|;.*", "", linia).strip().upper()
            if not czysta or czysta == "%":
                continue

            tokeny = re.findall(r"([A-Z])([+-]?\d*\.?\d+)", czysta)
            if not tokeny:
                continue

            parametry = {}
            for litera, wartosc_str in tokeny:
                wartosc = float(wartosc_str)
                if litera == "G":
                    kod_g = int(round(wartosc))
                    if kod_g in (0, 1, 2, 3):
                        tryb_ruchu = f"G{kod_g}"
                    elif kod_g == 90:
                        absolutny = True
                    elif kod_g == 91:
                        absolutny = False
                else:
                    parametry[litera] = wartosc

            if any(k in parametry for k in ("X", "Y", "Z", "I", "J")):
                if absolutny:
                    nowy_x = parametry.get("X", akt_x)
                    nowy_y = parametry.get("Y", akt_y)
                    nowy_z = parametry.get("Z", akt_z)
                else:
                    nowy_x = akt_x + parametry.get("X", 0.0)
                    nowy_y = akt_y + parametry.get("Y", 0.0)
                    nowy_z = akt_z + parametry.get("Z", 0.0)

                if tryb_ruchu in ("G0", "G1"):
                    segmenty.append((tryb_ruchu, [(akt_x, akt_y, akt_z), (nowy_x, nowy_y, nowy_z)]))
                    wszystkie_x.extend([akt_x, nowy_x])
                    wszystkie_y.extend([akt_y, nowy_y])
                    wszystkie_z.extend([akt_z, nowy_z])

                elif tryb_ruchu in ("G2", "G3"):
                    offset_i = parametry.get("I", 0.0)
                    offset_j = parametry.get("J", 0.0)
                    cx = akt_x + offset_i
                    cy = akt_y + offset_j

                    r = math.hypot(akt_x - cx, akt_y - cy)
                    kat_start = math.atan2(akt_y - cy, akt_x - cx)
                    kat_stop = math.atan2(nowy_y - cy, nowy_x - cx)

                    if tryb_ruchu == "G2":
                        roznica = kat_start - kat_stop
                        if roznica <= 1e-6:
                            roznica += 2 * math.pi
                        katy = np.linspace(kat_start, kat_start - roznica, 64)
                    else:
                        roznica = kat_stop - kat_start
                        if roznica <= 1e-6:
                            roznica += 2 * math.pi
                        katy = np.linspace(kat_start, kat_start + roznica, 64)

                    z_punkty = np.linspace(akt_z, nowy_z, 64)
                    punkty_luku = []
                    for k, zp in zip(katy, z_punkty):
                        px = cx + r * math.cos(k)
                        py = cy + r * math.sin(k)
                        punkty_luku.append((px, py, float(zp)))
                        wszystkie_x.append(px)
                        wszystkie_y.append(py)
                        wszystkie_z.append(float(zp))

                    segmenty.append((tryb_ruchu, punkty_luku))

                akt_x, akt_y, akt_z = nowy_x, nowy_y, nowy_z

        return segmenty, (wszystkie_x, wszystkie_y, wszystkie_z)

    def przelicz_i_rysuj(self, reset_filtra: bool = True):
        """Parsuje tekst z edytora, aktualizuje granice filtra Z oraz przerysowuje wykres 3D."""
        tresc = self.text_area.get("1.0", tk.END)
        self.segmenty_3d, (xs, ys, zs) = self._parsuj_gcode_do_3d(tresc)

        if xs and ys and zs:
            self.granice_xyz = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
            self.global_z_min = round(min(zs), 3)
            self.global_z_max = round(max(zs), 3)
        else:
            self.granice_xyz = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
            self.global_z_min = 0.0
            self.global_z_max = 10.0

        self._blokuj_aktualizacje_suwakow = True
        z_od = self.global_z_min
        z_do = self.global_z_max if self.global_z_max > self.global_z_min else self.global_z_min + 1.0

        self.scale_z_min.config(from_=z_od, to=z_do)
        self.scale_z_max.config(from_=z_od, to=z_do)

        if reset_filtra:
            self.z_min_var.set(self.global_z_min)
            self.z_max_var.set(self.global_z_max)
        self._blokuj_aktualizacje_suwakow = False

        self.rysuj_przefiltrowane_3d()

    def resetuj_filtr_z(self):
        self._blokuj_aktualizacje_suwakow = True
        self.z_min_var.set(self.global_z_min)
        self.z_max_var.set(self.global_z_max)
        self._blokuj_aktualizacje_suwakow = False
        self.rysuj_przefiltrowane_3d()

    def _on_slider_z_min(self, val):
        if self._blokuj_aktualizacje_suwakow:
            return
        v_min = float(val)
        if v_min > self.z_max_var.get():
            self._blokuj_aktualizacje_suwakow = True
            self.z_max_var.set(v_min)
            self._blokuj_aktualizacje_suwakow = False
        self.rysuj_przefiltrowane_3d()

    def _on_slider_z_max(self, val):
        if self._blokuj_aktualizacje_suwakow:
            return
        v_max = float(val)
        if v_max < self.z_min_var.get():
            self._blokuj_aktualizacje_suwakow = True
            self.z_min_var.set(v_max)
            self._blokuj_aktualizacje_suwakow = False
        self.rysuj_przefiltrowane_3d()

    def _on_entry_z_change(self, event=None):
        try:
            v_min = float(str(self.entry_z_min.get()).replace(",", "."))
            v_max = float(str(self.entry_z_max.get()).replace(",", "."))
        except ValueError:
            return

        if v_min > v_max:
            v_min, v_max = v_max, v_min

        self._blokuj_aktualizacje_suwakow = True
        self.z_min_var.set(round(v_min, 3))
        self.z_max_var.set(round(v_max, 3))
        self._blokuj_aktualizacje_suwakow = False
        self.rysuj_przefiltrowane_3d()

    def rysuj_przefiltrowane_3d(self):
        """Rysuje wyłącznie segmenty mieszczące się w zadanym przedziale [z_filtr_min, z_filtr_max]."""
        self.ax.clear()
        self._stylizuj_osie_3d()

        if not self.segmenty_3d:
            self.ax.set_title("Brak ścieżek ruchu do wyświetlenia", color="#cccccc")
            self.canvas.draw()
            return

        filtr_min = self.z_min_var.get() - 1e-6
        filtr_max = self.z_max_var.get() + 1e-6

        dodane_etykiety = set()
        style = {
            "G0": ("#f44747", "--", 1.0, 0.65, "Ruch szybki (G0)"),
            "G1": ("#4ec9b0", "-", 1.5, 0.9, "Ruch liniowy (G1)"),
            "G2": ("#569cd6", "-", 1.6, 0.95, "Łuk CW (G2)"),
            "G3": ("#c586c0", "-", 1.6, 0.95, "Łuk CCW (G3)"),
        }

        widoczne_segmenty = 0

        for typ, punkty in self.segmenty_3d:
            zs_seg = [p[2] for p in punkty]
            if min(zs_seg) >= filtr_min and max(zs_seg) <= filtr_max:
                px, py, pz = zip(*punkty)
                kolor, styl_linii, grubosc, alpha, etykieta = style.get(typ, ("white", "-", 1.0, 1.0, typ))
                label = etykieta if typ not in dodane_etykiety else ""
                dodane_etykiety.add(typ)
                self.ax.plot(px, py, pz, color=kolor, linestyle=styl_linii, linewidth=grubosc, alpha=alpha, label=label)
                widoczne_segmenty += 1

        min_x, max_x, min_y, max_y, min_z, max_z = self.granice_xyz
        srodek_x = (min_x + max_x) / 2.0
        srodek_y = (min_y + max_y) / 2.0
        srodek_z = (min_z + max_z) / 2.0

        rozpietosc = max(max_x - min_x, max_y - min_y, max_z - min_z, 1.0) / 2.0 * 1.1

        self.ax.set_xlim(srodek_x - rozpietosc, srodek_x + rozpietosc)
        self.ax.set_ylim(srodek_y - rozpietosc, srodek_y + rozpietosc)
        self.ax.set_zlim(srodek_z - rozpietosc, srodek_z + rozpietosc)
        self.ax.set_box_aspect([1, 1, 1])

        self.ax.set_title(
            f"Widok 3D | Filtr Z: [{self.z_min_var.get():.2f} .. {self.z_max_var.get():.2f}] mm "
            f"(segmenty: {widoczne_segmenty}/{len(self.segmenty_3d)})",
            fontsize=9.5,
        )

        if dodane_etykiety:
            legenda = self.ax.legend(loc="upper right", facecolor="#252526", edgecolor="#444444", fontsize=8)
            for tekst in legenda.get_texts():
                tekst.set_color("white")

        self.canvas.draw()

    def _formatuj_statystyki_paska(self, liczba_linii: int) -> str:
        min_x, max_x, min_y, max_y, min_z, max_z = self.granice_xyz
        if not self.segmenty_3d:
            return f"Linie: {liczba_linii}  |  Brak współrzędnych ruchu"
        return (
            f"Linie: {liczba_linii}  |  "
            f"X: [{min_x:.2f} .. {max_x:.2f}] mm  |  "
            f"Y: [{min_y:.2f} .. {max_y:.2f}] mm  |  "
            f"Z: [{min_z:.2f} .. {max_z:.2f}] mm"
        )

    def otworz_plik(self):
        sciezka = filedialog.askopenfilename(
            title="Wybierz plik G-code",
            filetypes=[
                ("Pliki G-code", "*.nc *.gcode *.ngc *.tap *.cnc"),
                ("Pliki tekstowe", "*.txt"),
                ("Wszystkie pliki", "*.*"),
            ],
        )
        if not sciezka:
            return

        self.aktualna_sciezka = sciezka
        self._wczytaj_z_dysku(sciezka)

    def odswiez_plik(self):
        if self.aktualna_sciezka and os.path.exists(self.aktualna_sciezka):
            self._wczytaj_z_dysku(self.aktualna_sciezka)
        else:
            messagebox.showinfo("Informacja", "Najpierw otwórz plik G-code.")

    def _wczytaj_z_dysku(self, sciezka: str):
        try:
            with open(sciezka, "r", encoding="utf-8", errors="replace") as f:
                zawartosc = f.read()
        except Exception as e:
            messagebox.showerror("Błąd odczytu", f"Nie udało się otworzyć pliku:\n{e}")
            return

        self.text_area.delete("1.0", tk.END)
        self.text_area.insert("1.0", zawartosc)

        self._aktualizuj_numery_linii()
        self._podswietl_skladnie()
        self.przelicz_i_rysuj(reset_filtra=True)

        nazwa = os.path.basename(sciezka)
        statystyki = self._formatuj_statystyki_paska(len(zawartosc.splitlines()))
        self.root.title(f"Przeglądarka G-code (GRBL) + 3D - {nazwa}")
        self.status_var.set(f"Plik: {nazwa}  |  {statystyki}")

    def oczysc_pod_grbl(self):
        tresc = self.text_area.get("1.0", tk.END)
        oczyszczone_linie = []

        for linia in tresc.splitlines():
            bez_kom = re.sub(r"\(.*?\)|;.*", "", linia).strip()
            if bez_kom and bez_kom != "%":
                oczyszczone_linie.append(bez_kom)

        nowa_tresc = "\n".join(oczyszczone_linie)
        self.text_area.delete("1.0", tk.END)
        self.text_area.insert("1.0", nowa_tresc)

        self._aktualizuj_numery_linii()
        self._podswietl_skladnie()
        self.przelicz_i_rysuj(reset_filtra=False)
        statystyki = self._formatuj_statystyki_paska(len(oczyszczone_linie))
        self.status_var.set(f"Oczyszczono pod GRBL  |  {statystyki}")

    def zapisz_jako(self):
        sciezka = filedialog.asksaveasfilename(
            title="Zapisz plik G-code",
            defaultextension=".nc",
            filetypes=[("Plik NC", "*.nc"), ("Plik G-code", "*.gcode"), ("Wszystkie pliki", "*.*")],
        )
        if not sciezka:
            return

        try:
            with open(sciezka, "w", encoding="utf-8") as f:
                f.write(self.text_area.get("1.0", tk.END).strip() + "\n")
            self.aktualna_sciezka = sciezka
            self.status_var.set(f"Zapisano plik: {os.path.basename(sciezka)}")
        except Exception as e:
            messagebox.showerror("Błąd zapisu", f"Nie udało się zapisać pliku:\n{e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = GRBLViewer3DApp(root)
    root.mainloop()
