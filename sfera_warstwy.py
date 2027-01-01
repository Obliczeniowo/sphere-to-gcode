import math
import os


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


def generuj_plik_dla_plastra(
    nr_plastra: int,
    R: float,
    h1: float,
    h2: float,
    D: float,
    krok_z: float,
    posuw: float,
    katalog_wyjsciowy: str,
) -> tuple[str, float, int]:
    """Generuje pojedynczy plik G-code dla wycinka sfery [h1, h2] i zwraca (nazwa_pliku, d_mat, liczba_linii)."""
    r_tool = D / 2.0
    r_mat = oblicz_r_sfery(R, h2)
    d_mat = 2.0 * r_mat
    grubosc_plastra = h2 - h1

    # Wyznaczenie listy wysokości h wewnątrz danego plastra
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
    gcode.append(f"(Plaster nr {nr_plastra}: wycinek sfery R={R} mm, zakres h={h1:.3f} -> {h2:.3f} mm)")
    gcode.append(f"(Wymagana grubosc materialu dla tego plastra: {grubosc_plastra:.3f} mm)")
    gcode.append(f"(Wyliczona minimalna srednica polfabrykatu: D_mat={d_mat:.3f} mm)")
    gcode.append(f"(Frez plaski D={D}, krok warstw={krok_z} mm, max zaglebienie na przejscie={D} mm)")
    gcode.append("(Punkt Z0 znajduje sie na gornej powierzchni plastra [h1] - warstwa Z0 pomijana)")
    gcode.append("G21 (Jednostki: mm)")
    gcode.append("G90 (Pozycjonowanie absolutne)")
    gcode.append("G17 (Plaszczyzna XY)")
    gcode.append("G0 Z10.000 (Bezpieczna wysokosc)")
    gcode.append("M3 S12000 (Start wrzeciona)")

    akt_z = 10.0

    for idx, aktualne_h in enumerate(warstwy_h):
        nr_warstwy = idx + 1
        aktualne_r = oblicz_r_sfery(R, aktualne_h)
        r_path = aktualne_r + r_tool

        calkowita_glebokosc = aktualne_h - h1
        z_docelowe = -calkowita_glebokosc
        liczba_etapow = math.ceil(calkowita_glebokosc / D)

        gcode.append(
            f"\n(=== Warstwa {nr_warstwy}/{len(warstwy_h)}: h={aktualne_h:.3f} mm | "
            f"R_sfery={aktualne_r:.3f} mm | Z_docelowe={z_docelowe:.3f} mm | Etapy={liczba_etapow} ===)"
        )

        # Dojazd promieniowy do nowej warstwy
        gcode.append(f"G0 X{r_path:.3f} Y0.000")

        # Wykonywanie kolejnych etapów głębokości (co max D) na tym samym promieniu r_path
        for etap in range(1, liczba_etapow + 1):
            glebokosc_etapu = min(etap * D, calkowita_glebokosc)
            z_etapu = -glebokosc_etapu

            gcode.append(f"(Etap {etap}/{liczba_etapow}: Z={z_etapu:.3f} mm)")

            if abs(akt_z - z_etapu) > 1e-6:
                gcode.append(f"G1 Z{z_etapu:.3f} F{posuw / 2:.0f}")
                akt_z = z_etapu

            gcode.append(f"G2 X{r_path:.3f} Y0.000 I{-r_path:.3f} J0.000 F{posuw:.0f}")

        # Inteligentne wycofanie pod kątem następnej warstwy w obrębie tego plastra
        if idx + 1 < len(warstwy_h):
            nastepne_h = warstwy_h[idx + 1]
            glebokosc_nastepnej = nastepne_h - h1
            wysokosc_wycofania = -min(glebokosc_nastepnej, D)

            gcode.append(f"G0 Z{wysokosc_wycofania:.3f} (Wycofanie pod kolejna warstwe)")
            akt_z = wysokosc_wycofania
        else:
            gcode.append("G0 Z15.000 (Koncowy odjazd na bezpieczna wysokosc)")
            akt_z = 15.0

    gcode.append("M5 (Stop wrzeciona)")
    gcode.append("G0 X0.000 Y0.000")
    gcode.append("M30 (Koniec programu)")
    gcode.append("%")

    nazwa_pliku = f"plaster_{nr_plastra:02d}_h{h1:.1f}-{h2:.1f}mm_Dmat{d_mat:.2f}mm.nc"
    sciezka_pliku = os.path.join(katalog_wyjsciowy, nazwa_pliku)

    with open(sciezka_pliku, "w", encoding="utf-8") as f:
        f.write("\n".join(gcode))

    return sciezka_pliku, d_mat, len(gcode)


def generuj_serie_plastrow():
    print("--- Generator Serii Plików G-code: Podział Półkuli na Plastry (do środka kuli h=R) ---")
    R = pobierz_float("Podaj promień kuli R [mm]")
    grubosc_mat = pobierz_float("Podaj grubość pojedynczego materiału (płyty) [mm]")
    D = pobierz_float("Podaj średnicę frezu walcowego płaskiego D [mm]", domyslna=6.0)
    krok_z = pobierz_float("Podaj krok warstw sfery w osi Z [mm]", domyslna=1.0)
    posuw = pobierz_float("Podaj posuw roboczy F [mm/min]", domyslna=2000.0)

    # Walidacja danych wejściowych
    if R <= 0 or grubosc_mat <= 0 or D <= 0 or krok_z <= 0 or posuw <= 0:
        print("Błąd: Wszystkie parametry muszą być większe od 0.")
        return

    katalog_wyjsciowy = "plastry_sfery"
    os.makedirs(katalog_wyjsciowy, exist_ok=True)

    aktualne_h1 = 0.0
    nr_plastra = 1
    podsumowanie = []

    while aktualne_h1 < R - 1e-9:
        # Jeżeli ostatnia warstwa jest cieńsza niż grubość materiału, ograniczamy h2 do R
        aktualne_h2 = min(aktualne_h1 + grubosc_mat, R)
        rzeczywista_grubosc = aktualne_h2 - aktualne_h1

        sciezka, d_mat, linie = generuj_plik_dla_plastra(
            nr_plastra=nr_plastra,
            R=R,
            h1=aktualne_h1,
            h2=aktualne_h2,
            D=D,
            krok_z=krok_z,
            posuw=posuw,
            katalog_wyjsciowy=katalog_wyjsciowy,
        )

        podsumowanie.append((nr_plastra, aktualne_h1, aktualne_h2, rzeczywista_grubosc, d_mat, sciezka, linie))

        aktualne_h1 = aktualne_h2
        nr_plastra += 1

    print(f"\nWygenerowano {len(podsumowanie)} plików w folderze '{katalog_wyjsciowy}/':")
    print("-" * 85)
    for nr, h1, h2, grub, d_mat, sciezka, linie in podsumowanie:
        uwaga = " (OSTATNI - CIENSZY)" if grub < grubosc_mat - 1e-6 else ""
        print(
            f"Plaster {nr:02d} | Zakres: {h1:6.2f} -> {h2:6.2f} mm | "
            f"Grubość: {grub:5.2f} mm{uwaga} | D_mat: {d_mat:6.2f} mm | {os.path.basename(sciezka)}"
        )


if __name__ == "__main__":
    generuj_serie_plastrow()
