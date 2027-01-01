import math


def oblicz_r_sfery(R: float, h: float) -> float:
    """Zwraca promień przekroju kuli o promieniu R na głębokości h od wierzchołka."""
    return math.sqrt(max(0.0, R**2 - (R - h)**2))


def oblicz_h_dla_r(R: float, r_target: float) -> float:
    """Zwraca głębokość h od wierzchołka kuli odpowiadającą zadanemu promieniowi przekroju r_target."""
    if r_target >= R:
        return R
    return R - math.sqrt(max(0.0, R**2 - r_target**2))


def generuj_gcode_sfery_pelne():
    print("--- Generator G-code: Wycinek Sfery (Dynamiczne ap + Pełne skrawanie od zewnątrz) ---")
    try:
        R = float(input("Podaj promień kuli R [mm]: "))
        h1 = float(input("Podaj wysokość początkową wycinka h1 (od góry sfery) [mm]: "))
        h2 = float(input("Podaj wysokość końcową wycinka h2 (od góry sfery) [mm]: "))
        D = float(input("Podaj średnicę frezu walcowego płaskiego D [mm]: "))
        krok_z = float(input("Podaj bazową głębokość skrawania w osi Z (ap) [mm] (np. 1.0): "))
        krok_xy = float(input(f"Podaj szerokość skrawania promieniowego (ae) [mm] (np. {D*0.5:.1f}, max {D}): "))
        posuw = float(input("Podaj posuw roboczy F [mm/min] (np. 800): "))
    except ValueError:
        print("Błąd: Wprowadź poprawne wartości liczbowe.")
        return

    # Walidacja danych wejściowych
    if R <= 0 or D <= 0 or krok_z <= 0 or krok_xy <= 0 or posuw <= 0:
        print("Błąd: Wymiary, kroki i posuw muszą być większe od 0.")
        return
    if h1 < 0 or h2 <= h1 or h2 > R:
        print(f"Błąd: Wymagane jest 0 <= h1 < h2 <= R (maksymalnie do równika: {R} mm).")
        return
    if krok_xy > D:
        print("Uwaga: Krok promieniowy (ae) jest większy niż średnica frezu – zostanie zostawiony nieobrobiony materiał!")

    r_tool = D / 2.0
    bezpieczny_odstep = 1.0  # Luz promieniowy poza materiałem [mm]

    # Samodzielne wyliczenie promienia półfabrykatu na podstawie dolnego wymiaru wycinka (h2)
    r_mat = oblicz_r_sfery(R, h2)
    d_mat = 2.0 * r_mat

    # Stały promień bezpiecznej strefy poza materiałem dla ruchów w osi Z
    r_path_zewn = r_mat + r_tool + bezpieczny_odstep

    gcode = []
    gcode.append("%")
    gcode.append(f"(Wycinek sfery: R={R}, h1={h1}, h2={h2})")
    gcode.append(f"(Wyliczona srednica polfabrykatu na poziomie h2: D_mat={d_mat:.3f} mm)")
    gcode.append(f"(Frez plaski D={D}, bazowe ap={krok_z}, ae={krok_xy})")
    gcode.append("(Punkt Z0 znajduje sie na wysokosci h1 - warstwa Z0 jest pomijana)")
    gcode.append("G21 (Jednostki: mm)")
    gcode.append("G90 (Pozycjonowanie absolutne)")
    gcode.append("G17 (Plaszczyzna XY)")
    gcode.append("G0 Z10.000 (Bezpieczna wysokosc)")
    gcode.append("M3 S12000 (Start wrzeciona)")

    # Jednorazowy dojazd do bezpiecznej strefy na zewnątrz półfabrykatu
    gcode.append(f"G0 X{r_path_zewn:.3f} Y0.000")

    poprzednie_h = h1
    poprzednie_r = oblicz_r_sfery(R, poprzednie_h)
    skorygowane_warstwy = 0

    while poprzednie_h < h2 - 1e-9:
        # 1. Kandydat na następną warstwę przy standardowym kroku Z
        kandydat_h = min(poprzednie_h + krok_z, h2)
        kandydat_r = oblicz_r_sfery(R, kandydat_h)

        # 2. Sprawdzenie różnicy promieni między warstwami
        roznica_r = kandydat_r - poprzednie_r

        if roznica_r > D + 1e-9:
            # Różnica promieni jest większa od średnicy freza -> korygujemy wysokość Z
            docelowe_r = poprzednie_r + D
            aktualne_h = min(oblicz_h_dla_r(R, docelowe_r), h2)
            aktualne_r = oblicz_r_sfery(R, aktualne_h)
            skorygowane_warstwy += 1
            info_ap = f"ap skorygowane={aktualne_h - poprzednie_h:.3f} mm, dr={aktualne_r - poprzednie_r:.3f} mm"
        else:
            # Standardowy krok Z jest bezpieczny (różnica promieni <= D)
            aktualne_h = kandydat_h
            aktualne_r = kandydat_r
            info_ap = f"ap standard={aktualne_h - poprzednie_h:.3f} mm, dr={roznica_r:.3f} mm"

        # Docelowy promień ścieżki środka frezu dla gotowego obrysu sfery na tej warstwie
        r_path_docelowy = aktualne_r + r_tool

        # Zewnętrzny promień ścieżki środka frezu (dokładnie na obrysie półfabrykatu r_mat)
        r_path_start_skrawania = r_mat + r_tool

        # Współrzędna Z (przesunięta tak, aby h1 = Z0.000)
        z_gcode = -(aktualne_h - h1)

        gcode.append(f"\n(--- Warstwa h={aktualne_h:.3f} mm -> Z={z_gcode:.3f} mm | {info_ap} ---)")

        # Budujemy listę przejść zaczynając ZAWSZE od zewnętrznej średnicy półfabrykatu
        promienie_przejsc = []
        aktualny_r_xy = r_path_start_skrawania

        while aktualny_r_xy > r_path_docelowy + 1e-6:
            promienie_przejsc.append(aktualny_r_xy)
            aktualny_r_xy -= krok_xy

        # Ostatnie przejście na danej warstwie to zawsze dokładny obrys sfery
        promienie_przejsc.append(r_path_docelowy)

        # Bezpośrednie zejście w osi Z w bezpiecznej strefie poza materiałem
        gcode.append(f"G0 Z{z_gcode:.3f}")

        # Wykonanie kolejnych okręgów od zewnętrznej średnicy do docelowego obrysu sfery
        for r_p in promienie_przejsc:
            gcode.append(f"G1 X{r_p:.3f} Y0.000 F{posuw:.0f}")
            gcode.append(f"G2 X{r_p:.3f} Y0.000 I{-r_p:.3f} J0.000 F{posuw:.0f}")

        # Odjazd promieniowy na zewnątrz do strefy bezpiecznej (bez podnoszenia osi Z)
        gcode.append(f"G0 X{r_path_zewn:.3f} Y0.000")

        # Aktualizacja stanu dla kolejnej iteracji
        poprzednie_h = aktualne_h
        poprzednie_r = aktualne_r

    gcode.append("\nG0 Z15.000 (Koncowy odjazd na bezpieczna wysokosc)")
    gcode.append("M5 (Stop wrzeciona)")
    gcode.append("G0 X0.000 Y0.000")
    gcode.append("M30 (Koniec programu)")
    gcode.append("%")

    nazwa_pliku = "wycinek_sfery_pelne.nc"
    with open(nazwa_pliku, "w", encoding="utf-8") as f:
        f.write("\n".join(gcode))

    print(f"\nWyliczona minimalna średnica półfabrykatu (na h2={h2} mm): {d_mat:.3f} mm")
    print(f"Liczba warstw ze skorygowaną (zagęszczoną) wysokością Z: {skorygowane_warstwy}")
    print(f"Sukces! Wygenerowano {len(gcode)} linii kodu i zapisano w pliku '{nazwa_pliku}'.")


if __name__ == "__main__":
    generuj_gcode_sfery_pelne()
