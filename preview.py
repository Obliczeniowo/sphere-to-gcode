import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext


class GRBLViewerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Przeglądarka G-code (GRBL)")
        self.root.geometry("950x680")
        self.root.configure(bg="#1e1e1e")

        self.aktualna_sciezka = None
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
            text="Odśwież",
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

        btn_wyczysc_kom = tk.Button(
            toolbar,
            text="Usuń komentarze i puste linie (Czysty GRBL)",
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

        main_frame = tk.Frame(self.root, bg="#1e1e1e")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.line_numbers = tk.Text(
            main_frame,
            width=6,
            padx=6,
            pady=6,
            takefocus=0,
            border=0,
            background="#252526",
            foreground="#858585",
            state="disabled",
            font=("Consolas", 11),
            wrap="none",
        )
        self.line_numbers.pack(side=tk.LEFT, fill=tk.Y)

        self.text_area = scrolledtext.ScrolledText(
            main_frame,
            wrap=tk.NONE,
            background="#1e1e1e",
            foreground="#d4d4d4",
            insertbackground="white",
            selectbackground="#264f78",
            border=0,
            padx=8,
            pady=6,
            font=("Consolas", 11),
            undo=True,
        )
        self.text_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.text_area.vbar.config(command=self._on_scroll)
        self.text_area.bind("<MouseWheel>", self._on_mousewheel)
        self.text_area.bind("<Button-4>", self._on_mousewheel)
        self.text_area.bind("<Button-5>", self._on_mousewheel)
        self.text_area.bind("<KeyRelease>", self._on_text_change)

        self.status_var = tk.StringVar(value="Gotowy. Wczytaj plik G-code, aby wyświetlić podgląd.")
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

    def _konfiguruj_kolory_skladni(self):
        self.text_area.tag_configure("komentarz", foreground="#6a9955", font=("Consolas", 11, "italic"))
        self.text_area.tag_configure("g0", foreground="#f44747", font=("Consolas", 11, "bold"))
        self.text_area.tag_configure("g1", foreground="#4ec9b0", font=("Consolas", 11, "bold"))
        self.text_area.tag_configure("g2_g3", foreground="#569cd6", font=("Consolas", 11, "bold"))
        self.text_area.tag_configure("g_inne", foreground="#c586c0")
        self.text_area.tag_configure("m_kod", foreground="#dcdcaa", font=("Consolas", 11, "bold"))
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

    def _analizuj_zakres_roboczy(self, tresc: str) -> str:
        xs, ys, zs = [], [], []
        linie = tresc.splitlines()

        for linia in linie:
            czysta = re.sub(r"\(.*?\)|;.*", "", linia)
            for m in re.finditer(r"\b([XYZ])([+-]?\d*\.?\d+)\b", czysta, re.IGNORECASE):
                os_nazwa = m.group(1).upper()
                wartosc = float(m.group(2))
                if os_nazwa == "X":
                    xs.append(wartosc)
                elif os_nazwa == "Y":
                    ys.append(wartosc)
                elif os_nazwa == "Z":
                    zs.append(wartosc)

        info_x = f"X: [{min(xs):.2f} .. {max(xs):.2f}]" if xs else "X: brak"
        info_y = f"Y: [{min(ys):.2f} .. {max(ys):.2f}]" if ys else "Y: brak"
        info_z = f"Z: [{min(zs):.2f} .. {max(zs):.2f}]" if zs else "Z: brak"
        return f"Linie: {len(linie)}  |  {info_x} mm  |  {info_y} mm  |  {info_z} mm"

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

        nazwa = os.path.basename(sciezka)
        statystyki = self._analizuj_zakres_roboczy(zawartosc)
        self.root.title(f"Przeglądarka G-code (GRBL) - {nazwa}")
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
        statystyki = self._analizuj_zakres_roboczy(nowa_tresc)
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
    app = GRBLViewerApp(root)
    root.mainloop()
