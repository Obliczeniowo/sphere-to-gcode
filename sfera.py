import math
import numpy as np
import matplotlib.pyplot as plt


def pobierz_float(prompt: str, domyslna: float | None = None) -> float:
    """Pobiera liczbę zmiennoprzecinkową od użytkownika z obsługą wartości domyślnej (Enter)."""
    while True:
        if domyslna is not None:
            tekst = input(f"{prompt} [domyślnie: {domyslna}]: ").strip()
            if tekst == "":
                return domyslna
        else:
            tekst = input(f"{prompt}: ").strip()

        try:
            return float(tekst.replace(",", "."))
        except ValueError:
            print("Błąd: Wprowadź poprawną wartość liczbową.")


def oblicz_r_sfery(R: float, h: float) -> float:
    """Zwraca promień przekroju kuli o promieniu R na głębokości h od wierzchołka."""
    return math.sqrt(max(0.0, R**2 - (R - h)**2))


def oblicz_h_dla_r(R: float, r_target: float) -> float:
    """Zwraca głębokość h od wierzchołka kuli odpowiadającą zadanemu promieniowi przekroju r_target."""
    if r_target >= R:
        return R
    return R - math.sqrt(max(0.0, R**2 - r_target**2))


def wyznacz_kolejne_h(R: float, poprzednie_h: float, poprzednie_r: float, krok_z: float, D: float, h2: float) -> float:
    """Wyznacza wysokość h kolejnej warstwy z uwzględnieniem dynamicznego zagęszczania (dr <= D)."""
    kandydat_h = min(poprzednie_h + krok_z, h2)
    kandydat_r = oblicz_r_sfery(R, kandydat_h)

    if (kandydat_r - poprzednie_r) > D + 1e-9:
        return min(oblicz_h_dla_r(R, poprzednie_r + D), h2)
    return kandydat_h


def pokaz_podglad_3d(R: float, h1: float, h2: float, D: float, segmenty_ruchu: list):
    """Rysuje podgląd 3D wycinka sfery oraz wygenerowanej ścieżki narzędzia (G0 / G1 / G2)."""
    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection="3d")

    # 1. Rysowanie docelowej powierzchni wycinka sfery (przesuniętej tak, aby h1 -> Z=0)
    h_siatka = np.linspace(h1, h2, 30)
    kat_siatka = np.linspace(0, 2 * np.pi, 50)
    H_grid, K_grid = np.meshgrid(h_siatka, kat_siatka)

    R_grid = np.sqrt(np.maximum(0.0, R**2 - (R - H_grid)**2))
    X_sfera = R_grid * np.cos(K_grid)
    Y_sfera = R_grid * np.sin(K_grid)
    Z_sfera = -(H_grid - h1)

    ax.plot_surface(X_sfera, Y_sfera, Z_sfera, color="royalblue", alpha=0.25, edgecolor="none")

    # 2. Rysowanie ścieżek narzędzia (środka freza)
    etykieta_g0_dodana = False
    etykieta_g1_dodana = False
    etykieta_g2_dodana = False

    for typ, punkty in segmenty_ruchu:
        xs, ys, zs = zip(*punkty)
        if typ == "G0":
            label = "Ruch szybki (G0)" if not etykieta_g0_dodana else ""
            ax.plot(xs, ys, zs, color="red", linestyle="--", linewidth=1.0, alpha=0.7, label=label)
            etykieta_g0_dodana = True
        elif typ == "G1":
            label = "Zagłębianie (G1)" if not etykieta_g1_dodana else ""
            ax.plot(xs, ys, zs, color="darkorange", linestyle="-", linewidth=1.5, label=label)
            etykieta_g1_dodana = True
        elif typ == "G2":
            label = "Frezowanie okręgu (G2)" if not etykieta_g2_dodana else ""
            ax.plot(xs, ys, zs, color="forestgreen", linestyle="-", linewidth=1.8, label=label)
            etykieta_g2_dodana = True

    # Ustawienie równych proporcji osi, aby kula nie była spłaszczona
    r_max = oblicz_r_sfery(R, h2) + D / 2.0 + 2.0
    z_min = -(h2 - h1) - 2.0
    z_max = 16.0

    ax.set_xlim(-r_max, r_max)
    ax.set_ylim(-r_max, r_max)
    ax.set_zlim(z_min, z_max)

    # Wyrównanie skali wizualnej osi 3D
    ax.set_box_aspect([2 * r_max, 2 * r_max, z_max - z_min])

    ax.set_title(f"Podgląd ścieżki narzędzia 3D (R={R} mm, h1={h1} mm, h2={h2} mm, Frez D={D} mm)")
    ax.set_xlabel("X [mm]")
    ax.set_ylabel("Y [mm]")
    ax.set_zlabel("Z [mm] (Z=0 na wysokości h1)")
    ax.legend(loc="upper right")

    plt.tight_layout()
    plt.show()


def generuj_gcode_sfery_kontur():
    print("--- Generator G-code: Wycinek Sfery + Podgląd 3D ---")
    R = pobierz_float("Podaj promień kuli R [mm]")
    h1 = pobierz_float("Podaj wysokość początkową wycinka h1 (od góry sfery) [mm]", domyslna=0.0)
    h2 = pobierz_float("Podaj wysokość końcową wycinka h2 (od góry sfery) [mm]")
    D = pobierz_float("Podaj średnicę frezu walcowego płaskiego D [mm]", domyslna=6.0)
    krok_z = pobierz_float("Podaj krok warstw sfery w osi Z [mm]", domyslna=1.0)
    posuw = pobierz_float("Podaj posuw roboczy F [mm/min]", domyslna=2000.0)

    # Walidacja danych wejściowych
    if R <= 0 or D <= 0 or krok_z <= 0 or posuw <= 0:
        print("Błąd: Wymiary, krok Z i posuw muszą być większe od 0.")
        return
    if h1 < 0 or h2 <= h1 or h2 > R:
        print(f"Błąd: Wymagane jest 0 <= h1 < h2 <= R (maksymalnie do równika: {R} mm).")
        return

    r_tool = D / 2.0
    r_mat = oblicz_r_sfery(R, h2)
    d_mat = 2.0 * r_mat

    warstwy_h = []
    temp_h = h1
    temp_r = oblicz_r_sfery(R, h1)

    while temp_h < h2 - 1e-9:
        nastepne_h = wyznacz_kolejne_h(R, temp_h, temp_r, krok_z, D, h2)
        warstwy_h.append(nastepne_h)
        temp_h = nastepne_h
        temp_r = oblicz_r_sfery(R, temp_h)

    gcode = []
    segmenty_ruchu = []  # Lista krotek (typ_ruchu, [(x1, y1, z1), (x2, y2, z2), ...])

    gcode.append("%")
    gcode.append(f"(Wycinek sfery: R={R}, h1={h1}, h2={h2}, D_mat={d_mat:.3f} mm)")
    gcode.append(f"(Frez plaski D={D}, krok warstw={krok_z} mm, max zaglebienie na przejscie={D} mm)")
    gcode.append("(Punkt Z0 znajduje sie na wysokosci h1 - warstwa Z0 jest pomijana)")
    gcode.append("G21 (Jednostki: mm)")
    gcode.append("G90 (Pozycjonowanie absolutne)")
    gcode.append("G17 (Plaszczyzna XY)")
    gcode.append("G0 Z10.000 (Bezpieczna wysokosc)")
    gcode.append("M3 S12000 (Start wrzeciona)")

    # Pozycja startowa narzędzia do symulacji ścieżki
    akt_x, akt_y, akt_z = 0.0, 0.0, 10.0

    for idx, aktualne_h in enumerate(warstwy_h):
        nr_warstwy = idx + 1
        aktualne_r = oblicz_r_sfery(R, aktualne_h)
        r_path = aktualne_r + r_tool

        calkowita_glebokosc = aktualne_h - h1
        z_docelowe = -calkowita_glebokosc
        liczba_etapow = math.ceil(calkowita_glebokosc / D)

        gcode.append(f"\n(=== Warstwa {nr_warstwy}/{len(warstwy_h)}: h={aktualne_h:.3f} mm | R_sfery={aktualne_r:.3f} mm | Z_docelowe={z_docelowe:.3f} mm | Etapy={liczba_etapow} ===)")

        # Dojazd promieniowy do nowej warstwy (na aktualnej wysokości Z narzędzia)
        gcode.append(f"G0 X{r_path:.3f} Y0.000")
        segmenty_ruchu.append(("G0", [(akt_x, akt_y, akt_z), (r_path, 0.0, akt_z)]))
        akt_x, akt_y = r_path, 0.0

        # Wykonywanie kolejnych etapów głębokości (co max D) na tym samym promieniu r_path
        for etap in range(1, liczba_etapow + 1):
            glebokosc_etapu = min(etap * D, calkowita_glebokosc)
            z_etapu = -glebokosc_etapu

            gcode.append(f"(Etap {etap}/{liczba_etapow}: Z={z_etapu:.3f} mm)")

            if abs(akt_z - z_etapu) > 1e-6:
                gcode.append(f"G1 Z{z_etapu:.3f} F{posuw / 2:.0f}")
                segmenty_ruchu.append(("G1", [(akt_x, akt_y, akt_z), (akt_x, akt_y, z_etapu)]))
                akt_z = z_etapu

            # Frezowanie pełnego okręgu po promieniu wyliczonym dla tej warstwy
            gcode.append(f"G2 X{r_path:.3f} Y0.000 I{-r_path:.3f} J0.000 F{posuw:.0f}")

            # Dyskretyzacja okręgu G2 (zgodnie ze wskazówkami zegara) na punkty 3D do podglądu
            katy = np.linspace(0, -2 * np.pi, 72)
            punkty_okregu = [(r_path * math.cos(k), r_path * math.sin(k), akt_z) for k in katy]
            segmenty_ruchu.append(("G2", punkty_okregu))

        # Inteligentne wycofanie po zakończeniu warstwy pod kątem następnej warstwy
        if idx + 1 < len(warstwy_h):
            nastepne_h = warstwy_h[idx + 1]
            glebokosc_nastepnej = nastepne_h - h1
            wysokosc_wycofania = -min(glebokosc_nastepnej, D)

            gcode.append(f"G0 Z{wysokosc_wycofania:.3f} (Wycofanie pod kolejna warstwe)")
            segmenty_ruchu.append(("G0", [(akt_x, akt_y, akt_z), (akt_x, akt_y, wysokosc_wycofania)]))
            akt_z = wysokosc_wycofania
        else:
            gcode.append("G0 Z15.000 (Koncowy odjazd na bezpieczna wysokosc)")
            segmenty_ruchu.append(("G0", [(akt_x, akt_y, akt_z), (akt_x, akt_y, 15.0)]))
            akt_z = 15.0

    gcode.append("M5 (Stop wrzeciona)")
    gcode.append("G0 X0.000 Y0.000")
    segmenty_ruchu.append(("G0", [(akt_x, akt_y, akt_z), (0.0, 0.0, akt_z)]))
    gcode.append("M30 (Koniec programu)")
    gcode.append("%")

    nazwa_pliku = "wycinek_sfery_kontur_z_opt.nc"
    with open(nazwa_pliku, "w", encoding="utf-8") as f:
        f.write("\n".join(gcode))

    print(f"\nWyliczona średnica półfabrykatu (na h2={h2} mm): {d_mat:.3f} mm")
    print(f"Sukces! Wygenerowano {len(gcode)} linii kodu w pliku '{nazwa_pliku}'.")
    print("Otwieram okno podglądu 3D...")

    pokaz_podglad_3d(R, h1, h2, D, segmenty_ruchu)


if __name__ == "__main__":
    generuj_gcode_sfery_kontur()
