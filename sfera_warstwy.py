import math
import os


def pobierz_float(prompt: str, domyslna: float | None = None) -> float:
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


def pobierz_int(prompt: str, domyslna: int) -> int:
    while True:
        tekst = input(f"{prompt} [domyślnie: {domyslna}]: ").strip()
        if tekst == "":
            return domyslna
        try:
            return int(tekst)
        except ValueError:
            print("Błąd: Wprowadź liczbę całkowitą.")


def oblicz_r_sfery(R: float, h: float) -> float:
    return math.sqrt(max(0.0, R**2 - (R - h) ** 2))


def oblicz_h_dla_r(R: float, r_target: float) -> float:
    if r_target >= R:
        return R
    return R - math.sqrt(max(0.0, R**2 - r_target**2))


def wyznacz_kolejne_h(R: float, pop_h: float, pop_r: float, krok_z: float, D: float, h2: float) -> float:
    kandydat_h = min(pop_h + krok_z, h2)
    kandydat_r = oblicz_r_sfery(R, kandydat_h)
    if (kandydat_r - pop_r) > D + 1e-9:
        return min(oblicz_h_dla_r(R, pop_r + D), h2)
    return kandydat_h


def generuj_otwory_kolkow(
    gcode: list,
    nr_plastra: int,
    r_gorny: float,
    r_rozstawu_wspolny: float,
    grubosc_plastra: float,
    D_freza: float,
    liczba_kolkow: int,
    d_kolka: float,
    glebokosc_kolka: float,
    posuw: float,
):
    """Generuje ścieżki frezowania otworów pod kołki montażowe dla warstw >= 2 na wspólnym promieniu."""
    if nr_plastra == 1:
        gcode.append("\n(=== WARSTWA 1: POMINIETO OTWORY POD KOLKI ===)")
        return

    if liczba_kolkow <= 0 or d_kolka <= 0 or glebokosc_kolka <= 0:
        return

    if d_kolka < D_freza - 1e-6:
        gcode.append(f"(POMINIETO KOLKI: srednica kolka {d_kolka} mm < srednica freza {D_freza} mm)")
        return

    r_freza = D_freza / 2.0
    r_otworu = d_kolka / 2.0
    r_helisy = r_otworu - r_freza

    # Sprawdzenie, czy wspólny rozstaw mieści się wewnątrz górnego promienia tego plastra (z zapasem 2 mm)
    if r_rozstawu_wspolny + r_otworu > r_gorny - 2.0:
        gcode.append(
            f"(POMINIETO KOLKI: za maly gorny promien R={r_gorny:.2f} mm dla wspolnego rozstawu {r_rozstawu_wspolny:.2f} mm)"
        )
        return

    # Ograniczenie głębokości otworu, aby nie przewiercić cienkiego ostatniego plastra na wylot
    max_bezpieczna_gl = max(0.0, grubosc_plastra - 1.0)
    gl_robocza = min(glebokosc_kolka, max_bezpieczna_gl)
    if gl_robocza < 0.5:
        gcode.append("(POMINIETO KOLKI: plaster zbyt cienki na bezpieczne osadzenie kolka)")
        return

    gcode.append(
        f"\n(=== OTWORY POD KOLKI ({liczba_kolkow} szt.): D={d_kolka} mm, "
        f"wspolny rozstaw R={r_rozstawu_wspolny:.2f} mm, glebokosc={gl_robocza:.2f} mm ===)"
    )

    punkty_otworow = []
    for i in range(liczba_kolkow):
        kat = (2.0 * math.pi * i) / liczba_kolkow
        px = r_rozstawu_wspolny * math.cos(kat)
        py = r_rozstawu_wspolny * math.sin(kat)
        punkty_otworow.append((px, py))

    z_docelowe = -gl_robocza
    skok_helisy = min(1.5, D_freza * 0.25)

    for idx, (cx, cy) in enumerate(punkty_otworow, start=1):
        gcode.append(f"(Otwor {idx}/{len(punkty_otworow)}: X={cx:.3f}, Y={cy:.3f})")
        gcode.append("G0 Z5.000")

        if r_helisy < 1e-4:
            gcode.append(f"G0 X{cx:.3f} Y{cy:.3f}")
            gcode.append(f"G1 Z{z_docelowe:.3f} F{posuw * 0.25:.0f}")
        else:
            start_x = cx + r_helisy
            start_y = cy
            gcode.append(f"G0 X{start_x:.3f} Y{start_y:.3f}")
            gcode.append(f"G1 Z0.000 F{posuw * 0.5:.0f}")

            liczba_zwojow = max(1, math.ceil(gl_robocza / skok_helisy))
            krok_z_na_zwoj = gl_robocza / liczba_zwojow

            for zwoj in range(1, liczba_zwojow + 1):
                z_etapu = -zwoj * krok_z_na_zwoj
                gcode.append(
                    f"G2 X{start_x:.3f} Y{start_y:.3f} Z{z_etapu:.3f} "
                    f"I{-r_helisy:.3f} J0.000 F{posuw * 0.6:.0f}"
                )

            gcode.append(f"G2 X{start_x:.3f} Y{start_y:.3f} I{-r_helisy:.3f} J0.000 F{posuw * 0.6:.0f}")
            gcode.append(f"G1 X{cx:.3f} Y{cy:.3f} F{posuw:.0f}")

        gcode.append("G0 Z5.000")


def generuj_plik_dla_plastra(
    nr_plastra: int,
    R: float,
    h1: float,
    h2: float,
    D: float,
    krok_z: float,
    posuw: float,
    liczba_kolkow: int,
    d_kolka: float,
    glebokosc_kolka: float,
    r_rozstawu_wspolny: float,
    katalog_wyjsciowy: str,
) -> tuple[str, float, int]:
    r_tool = D / 2.0
    r_gorny = oblicz_r_sfery(R, h1)
    r_mat = oblicz_r_sfery(R, h2)
    d_mat = 2.0 * r_mat
    grubosc_plastra = h2 - h1

    warstwy_h = []
    temp_h = h1
    temp_r = r_gorny

    while temp_h < h2 - 1e-9:
        nastepne_h = wyznacz_kolejne_h(R, temp_h, temp_r, krok_z, D, h2)
        warstwy_h.append(nastepne_h)
        temp_h = nastepne_h
        temp_r = oblicz_r_sfery(R, temp_h)

    gcode = [
        "%",
        f"(Plaster nr {nr_plastra}: R={R} mm, zakres h={h1:.3f} -> {h2:.3f} mm, grubosc={grubosc_plastra:.3f} mm)",
        f"(Wyliczona srednica polfabrykatu: D_mat={d_mat:.3f} mm)",
        f"(Frez plaski D={D} mm, krok Z={krok_z} mm | Wspolny rozstaw kolkow R={r_rozstawu_wspolny:.2f} mm)",
        "G21",
        "G90",
        "G17",
        "G0 Z10.000",
        "M3 S12000",
    ]

    generuj_otwory_kolkow(
        gcode=gcode,
        nr_plastra=nr_plastra,
        r_gorny=r_gorny,
        r_rozstawu_wspolny=r_rozstawu_wspolny,
        grubosc_plastra=grubosc_plastra,
        D_freza=D,
        liczba_kolkow=liczba_kolkow,
        d_kolka=d_kolka,
        glebokosc_kolka=glebokosc_kolka,
        posuw=posuw,
    )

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
            f"R_sfery={aktualne_r:.3f} mm | Z={z_docelowe:.3f} mm | Etapy={liczba_etapow} ===)"
        )
        gcode.append(f"G0 X{r_path:.3f} Y0.000")

        for etap in range(1, liczba_etapow + 1):
            glebokosc_etapu = min(etap * D, calkowita_glebokosc)
            z_etapu = -glebokosc_etapu
            gcode.append(f"(Etap {etap}/{liczba_etapow}: Z={z_etapu:.3f} mm)")

            if abs(akt_z - z_etapu) > 1e-6:
                gcode.append(f"G1 Z{z_etapu:.3f} F{posuw / 2:.0f}")
                akt_z = z_etapu

            gcode.append(f"G2 X{r_path:.3f} Y0.000 I{-r_path:.3f} J0.000 F{posuw:.0f}")

        if idx + 1 < len(warstwy_h):
            nastepne_h = warstwy_h[idx + 1]
            glebokosc_nastepnej = nastepne_h - h1
            wysokosc_wycofania = -min(glebokosc_nastepnej, D)
            gcode.append(f"G0 Z{wysokosc_wycofania:.3f}")
            akt_z = wysokosc_wycofania
        else:
            gcode.append("G0 Z15.000")
            akt_z = 15.0

    gcode.extend(["M5", "G0 X0.000 Y0.000", "M30", "%"])

    nazwa_pliku = f"plaster_{nr_plastra:02d}_h{h1:.1f}-{h2:.1f}mm_Dmat{d_mat:.2f}mm.nc"
    sciezka_pliku = os.path.join(katalog_wyjsciowy, nazwa_pliku)

    with open(sciezka_pliku, "w", encoding="utf-8") as f:
        f.write("\n".join(gcode))

    return sciezka_pliku, d_mat, len(gcode)


def generuj_serie_plastrow():
    print("--- Generator Serii Plików G-code (Półkula + Wspólny rozstaw kołków od warstwy 2) ---")
    R = pobierz_float("Podaj promień kuli R [mm]")
    grubosc_mat = pobierz_float("Podaj grubość pojedynczego materiału (płyty) [mm]")
    D = pobierz_float("Podaj średnicę frezu walcowego płaskiego D [mm]", domyslna=6.0)
    krok_z = pobierz_float("Podaj krok warstw sfery w osi Z [mm]", domyslna=1.0)
    posuw = pobierz_float("Podaj posuw roboczy F [mm/min]", domyslna=2000.0)

    print("\n--- Parametry kołków montażowych ---")
    liczba_kolkow = pobierz_int("Podaj liczbę kołków na plaster (0 = brak otworów)", domyslna=3)
    d_kolka = pobierz_float("Podaj średnicę kołka montażowego [mm]", domyslna=8.0)
    glebokosc_kolka = pobierz_float("Podaj głębokość otworu pod kołek [mm]", domyslna=10.0)

    if R <= 0 or grubosc_mat <= 0 or D <= 0 or krok_z <= 0 or posuw <= 0:
        print("Błąd: Wymiary, grubość materiału, krok Z i posuw muszą być większe od 0.")
        return

    # Wyznaczenie wspólnego promienia rozstawu kołków na podstawie 2. plastra (h = grubosc_mat)
    r_gorny_plastra_2 = oblicz_r_sfery(R, min(grubosc_mat, R))
    domyslny_rozstaw = round(max(0.0, r_gorny_plastra_2 * 0.5), 2)
    r_rozstawu_wspolny = pobierz_float(
        f"Podaj wspólny promień rozstawu kołków dla warstw >= 2 [mm] (max ok. {max(0.0, r_gorny_plastra_2 - d_kolka/2 - 2.0):.2f})",
        domyslna=domyslny_rozstaw,
    )

    katalog_wyjsciowy = "plastry_sfery"
    os.makedirs(katalog_wyjsciowy, exist_ok=True)

    aktualne_h1 = 0.0
    nr_plastra = 1
    podsumowanie = []

    while aktualne_h1 < R - 1e-9:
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
            liczba_kolkow=liczba_kolkow,
            d_kolka=d_kolka,
            glebokosc_kolka=glebokosc_kolka,
            r_rozstawu_wspolny=r_rozstawu_wspolny,
            katalog_wyjsciowy=katalog_wyjsciowy,
        )

        podsumowanie.append((nr_plastra, aktualne_h1, aktualne_h2, rzeczywista_grubosc, d_mat, sciezka, linie))
        aktualne_h1 = aktualne_h2
        nr_plastra += 1

    print(
        f"\nWygenerowano {len(podsumowanie)} plików w folderze '{katalog_wyjsciowy}/' "
        f"(wspólny rozstaw kołków R={r_rozstawu_wspolny:.2f} mm):"
    )
    print("-" * 85)
    for nr, h1, h2, grub, d_mat, sciezka, linie in podsumowanie:
        uwaga = " (OSTATNI - CIENSZY)" if grub < grubosc_mat - 1e-6 else ""
        info_kolki = " [bez kołków]" if nr == 1 else f" [kołki R={r_rozstawu_wspolny:.2f} mm]"
        print(
            f"Plaster {nr:02d} | Zakres: {h1:6.2f} -> {h2:6.2f} mm | "
            f"Grubość: {grub:5.2f} mm{uwaga} | D_mat: {d_mat:6.2f} mm{info_kolki}"
        )


if __name__ == "__main__":
    generuj_serie_plastrow()
