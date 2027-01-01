import math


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
            # Zamiana przecinka na kropkę dla wygody wpisywania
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


def generuj_gcode_sfery_kontur():
    print("--- Generator G-code: Wycinek Sfery (Wciśnij Enter, aby użyć wartości domyślnej) ---")
    R = pobierz_float("Podaj promień kuli R [mm]")
    h1 = pobierz_float("Podaj wysokość początkową wycinka h1 (od góry sfery) [mm]")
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

    # Najpierw budujemy listę wszystkich wysokości h warstw, aby znać pozycję kolejnej warstwy
    warstwy_h = []
    temp_h = h1
    temp_r = oblicz_r_sfery(R, h1)

    while temp_h < h2 - 1e-9:
        nastepne_h = wyznacz_kolejne_h(R, temp_h, temp_r, krok_z, D, h2)
        warstwy_h.append(nastepne_h)
        temp_h = nastepne_h
        temp_r = oblicz_r_sfery(R, temp_h)

    gcode = []
    gcode.append("%")
    gcode.append(f"(Wycinek sfery: R={R}, h1={h1}, h2={h2}, D_mat={d_mat:.3f} mm)")
    gcode.append(f"(Frez plaski D={D}, krok warstw={krok_z} mm, max zaglebienie na przejscie={D} mm)")
    gcode.append("(Punkt Z0 znajduje sie na wysokosci h1 - warstwa Z0 jest pomijana)")
    gcode.append("G21 (Jednostki: mm)")
    gcode.append("G90 (Pozycjonowanie absolutne)")
    gcode.append("G17 (Plaszczyzna XY)")
    gcode.append("G0 Z10.000 (Bezpieczna wysokosc)")
    gcode.append("M3 S12000 (Start wrzeciona)")

    aktualne_z_narzedzia = 10.0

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

        # Wykonywanie kolejnych etapów głębokości (co max D) na tym samym promieniu r_path
        for etap in range(1, liczba_etapow + 1):
            glebokosc_etapu = min(etap * D, calkowita_glebokosc)
            z_etapu = -glebokosc_etapu

            gcode.append(f"(Etap {etap}/{liczba_etapow}: Z={z_etapu:.3f} mm)")

            if abs(aktualne_z_narzedzia - z_etapu) > 1e-6:
                gcode.append(f"G1 Z{z_etapu:.3f} F{posuw / 2:.0f}")
                aktualne_z_narzedzia = z_etapu

            # Frezowanie pełnego okręgu po promieniu wyliczonym dla tej warstwy
            gcode.append(f"G2 X{r_path:.3f} Y0.000 I{-r_path:.3f} J0.000 F{posuw:.0f}")

        # Inteligentne wycofanie po zakończeniu warstwy pod kątem następnej warstwy
        if idx + 1 < len(warstwy_h):
            nastepne_h = warstwy_h[idx + 1]
            glebokosc_nastepnej = nastepne_h - h1
            wysokosc_wycofania = -min(glebokosc_nastepnej, D)

            gcode.append(f"G0 Z{wysokosc_wycofania:.3f} (Wycofanie pod kolejna warstwe)")
            aktualne_z_narzedzia = wysokosc_wycofania
        else:
            gcode.append("G0 Z15.000 (Koncowy odjazd na bezpieczna wysokosc)")
            aktualne_z_narzedzia = 15.0

    gcode.append("M5 (Stop wrzeciona)")
    gcode.append("G0 X0.000 Y0.000")
    gcode.append("M30 (Koniec programu)")
    gcode.append("%")

    nazwa_pliku = "wycinek_sfery_kontur_z_opt.nc"
    with open(nazwa_pliku, "w", encoding="utf-8") as f:
        f.write("\n".join(gcode))

    print(f"\nWyliczona średnica półfabrykatu (na h2={h2} mm): {d_mat:.3f} mm")
    print(f"Sukces! Wygenerowano {len(gcode)} linii kodu w pliku '{nazwa_pliku}'.")


if __name__ == "__main__":
    generuj_gcode_sfery_kontur()
