"""Проверка на целата пресметка. Пушти го ова по секоја измена.

    python proveri.py
"""
from __future__ import annotations

import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

import config
import korisnicki_profil
import lp_blokovi
import podatoci

OK, PAD = [], []


def test(ime):
    def obvivka(f):
        try:
            f()
            OK.append(ime)
            print(f"  ok   {ime}")
        except Exception as e:  # noqa: BLE001
            PAD.append((ime, e))
            print(f"  ПАД  {ime}\n         {type(e).__name__}: {e}")
        return f
    return obvivka


# ─────────────────────────── подготовка ───────────────────────────

SITE = podatoci.zemi_gi_site_podatoci(10000, "struja")
_lok = SITE.index.tz_convert(config.TIMEZONE)
GODINA = int(pd.Series(_lok.year).value_counts().idxmax())
BAZA = SITE[_lok.year == GODINA]
I = BAZA.index
PV5 = BAZA["pv_power_kw"] * (5.0 / config.PV_KWP)
NULA = pd.Series(0.0, index=I)

print(f"Сончева година {GODINA} · {len(BAZA):,} часа\n")


print("1 · ТАРИФНИ БЛОКОВИ")


@test("ширините се 210 / 420 / 420 / бесконечно")
def _():
    sirini = [x for x, _ in lp_blokovi.granici_na_blokovi()]
    assert sirini[:3] == [210.0, 420.0, 420.0], sirini
    assert np.isinf(sirini[3])


@test("800 kWh = 210×5.0502 + 420×6.3348 + 170×8.4573")
def _():
    ocekuvano = 210 * 5.0502 + 420 * 6.3348 + 170 * 8.4573
    assert abs(lp_blokovi.smetka_po_blokovi(800) - ocekuvano) < 0.01


@test("просечната цена расте со потрошувачката")
def _():
    p = [lp_blokovi.smetka_po_blokovi(k) / k for k in (150, 400, 800, 1300)]
    assert p == sorted(p), p


@test("секој календарски месец има свој праг од 210 kWh")
def _():
    # ова беше вистинска грешка: четири јануари делеа еден праг
    kluc = lp_blokovi.kluc_na_mesec(SITE.index)
    assert len(set(kluc)) >= 48, f"само {len(set(kluc))} пресметковни месеци"


print("\n2 · ОБЛИЦИ ОД ЕВН")


@test("три облика: струја, централно, ниска")
def _():
    o = podatoci.zemi_oblici()
    assert set(o.columns) == {"struja", "centralno", "niska"}, set(o.columns)


@test("секој облик се собира во 1.0")
def _():
    o = podatoci.zemi_oblici()
    for k in o.columns:
        assert abs(o[k].sum() - 1.0) < 1e-6, (k, o[k].sum())


@test("струјното греење има најголем однос зима/лето")
def _():
    r = podatoci.odnosi_zima_leto()
    assert r["struja"] > 3.0, r
    assert r["centralno"] < 1.0, r
    assert r["struja"] > r["niska"] > r["centralno"], r


@test("зимскиот ден кај струјно греење е рамен")
def _():
    p = podatoci.napravi_load_profil(I, None, 10000, "struja")
    lok = p.index.tz_convert(config.TIMEZONE)
    z = p[np.isin(np.asarray(lok.month), [12, 1, 2])]
    po_cas = z.groupby(z.index.tz_convert(config.TIMEZONE).hour).mean()
    ramnost = po_cas.min() / po_cas.max()
    assert ramnost > 0.6, ramnost


@test("профилот го погодува бараниот годишен збир")
def _():
    for g in ("struja", "toplinska", "drva"):
        p = podatoci.napravi_load_profil(I, None, 10000, g)
        assert abs(p.sum() - 10000) < 5, (g, p.sum())


print("\n3 · КЛАСИФИКАЦИЈА ОД СМЕТКИ")


@test("куќа со висок зимски однос паѓа во струја")
def _():
    r = podatoci.klasificiraj_od_smetki(
        {"zima": 9000, "prolet": 4500, "leto": 2500, "esen": 5000}, "struja")
    assert r["grupa"] == "struja", r


@test("рамна куќа паѓа во централно")
def _():
    r = podatoci.klasificiraj_od_smetki(
        {"zima": 2200, "prolet": 2300, "leto": 2800, "esen": 2400}, "drva")
    assert r["grupa"] == "centralno", r


@test("мала потрошувачка се бира по НИВО, не по облик")
def _():
    # Шест измерени мали броила имаат односи 0.50, 1.00, 2.07, 3.06, 7.11.
    # Без правилото за нивото, четири од нив паѓаа во погрешна група.
    for odnos_sez in (
        {"zima": 500, "prolet": 900, "leto": 1000, "esen": 900},   # однос 0.50
        {"zima": 1500, "prolet": 700, "leto": 490, "esen": 700},   # однос 3.06
        {"zima": 700, "prolet": 200, "leto": 100, "esen": 200},    # однос 7.00
    ):
        r = podatoci.klasificiraj_od_smetki(odnos_sez, None)
        assert r["grupa"] == "niska", (odnos_sez, r)


@test("голема куќа НЕ паѓа во ниска, колку и да ѝ е рамна годината")
def _():
    r = podatoci.klasificiraj_od_smetki(
        {"zima": 1800, "prolet": 1700, "leto": 1700, "esen": 1800}, None)
    assert r["grupa"] == "centralno", r


@test("сметките ја одредуваат групата, не одговорот за греење")
def _():
    # Сметките велат струјно греење (однос 3.64), одговорот вели дрва.
    # Победуваат сметките — тие се измерен податок, одговорот е мислење.
    r = podatoci.klasificiraj_od_smetki(
        {"zima": 8000, "prolet": 3000, "leto": 2200, "esen": 3500}, "drva")
    assert r["grupa"] == "struja", r
    assert r["sovpadnuva_so_greenje"] is False, r
    assert "poraka" not in r, "предупредувањата се тргнати"


@test("четири сметки во денари даваат смислена годишна")
def _():
    p, izv = podatoci.profil_od_4_smetki(
        I, {"dekemvri": 14000, "mart": 6000, "juni": 2500, "septemvri": 4000},
        "struja")
    assert izv["grupa"] == "struja", izv
    assert 8000 < izv["kwh_godisno"] < 25000, izv["kwh_godisno"]
    assert abs(p.sum() - izv["kwh_godisno"]) < 50


print("\n4 · КАЧЕН ПРОФИЛ")

DATOTEKA = None
for kandidat in ("data/evn_load_profiles.xlsx",
                 "../24.08.2026_LoadProfiles_Chasovni.xlsx"):
    import pathlib
    if pathlib.Path(kandidat).exists():
        DATOTEKA = kandidat
        break

if DATOTEKA is None:
    print("  — нема тест датотека, прескокнувам")
else:
    @test("качен профил се чита и се опишува")
    def _():
        red = korisnicki_profil.procitaj(DATOTEKA)
        izv = korisnicki_profil.opisi(red)
        assert izv["casovi"] > 8000, izv["casovi"]
        assert izv["grupa"] in ("struja", "centralno", "niska"), izv

    @test("порамнувањето го чува годишниот збир")
    def _():
        red = korisnicki_profil.procitaj(DATOTEKA)
        p = korisnicki_profil.poramni(red, I)
        god = red.sum() / korisnicki_profil._godini(red)
        assert abs(p.sum() - god) / god < 0.02, (p.sum(), god)


print("\n5 · ПРЕСМЕТКА БЕЗ БАТЕРИЈА")

PROFIL = podatoci.napravi_load_profil(I, None, 10000, "drva")


@test("панелите ја намалуваат сметката")
def _():
    bez = lp_blokovi.bez_baterija(PROFIL, NULA)
    so = lp_blokovi.bez_baterija(PROFIL, PV5)
    assert so["trosok_mkd"] < bez["trosok_mkd"]


@test("поевтиниот блок секогаш се полни прв")
def _():
    r = lp_blokovi.bez_baterija(PROFIL, PV5)
    greski = lp_blokovi.proveri(r)
    assert not greski, " | ".join(greski)


@test("мрежарината е точно 2.0339 по преземен kWh")
def _():
    r = lp_blokovi.bez_baterija(PROFIL, PV5)
    uvoz = r["uvoz_vt_kwh"] + r["uvoz_nt_kwh"]
    assert abs(r["mrezarina_mkd"] - uvoz * config.MREZARINA) < 5


@test("куќа во 4. блок плаќа повеќе по kWh од куќа во 1.")
def _():
    mala = podatoci.napravi_load_profil(I, None, 3000, "drva")
    golema = podatoci.napravi_load_profil(I, None, 22000, "struja")
    a = lp_blokovi.bez_baterija(mala, NULA)["trosok_mkd"] / 3000
    b = lp_blokovi.bez_baterija(golema, NULA)["trosok_mkd"] / 22000
    assert b > a, (a, b)


print("\n6 · LP СО БАТЕРИЈА  (бара PuLP)")

try:
    import pulp  # noqa: F401
    IMA_PULP = True
except ImportError:
    IMA_PULP = False
    print("  — PuLP не е инсталиран.  pip install pulp")

if IMA_PULP:
    lok = I.tz_convert(config.TIMEZONE)
    JAN = np.asarray(lok.month) == 1
    P1, V1 = PROFIL[JAN], PV5[JAN]

    @test("батеријата никогаш не ја зголемува сметката")
    def _():
        bez = lp_blokovi.bez_baterija(P1, V1)
        so = lp_blokovi.optimiziraj_godina(P1, V1, 10)
        assert so["trosok_mkd"] <= bez["trosok_mkd"] + 1

    @test("поголема батерија не е полоша")
    def _():
        a = lp_blokovi.optimiziraj_godina(P1, V1, 5)
        b = lp_blokovi.optimiziraj_godina(P1, V1, 20)
        assert b["trosok_mkd"] <= a["trosok_mkd"] + 1

    @test("нула капацитет = пресметка без батерија")
    def _():
        a = lp_blokovi.optimiziraj_godina(P1, V1, 0)
        b = lp_blokovi.bez_baterija(P1, V1)
        assert abs(a["trosok_mkd"] - b["trosok_mkd"]) < 1

    @test("блок-логиката се држи и со батерија")
    def _():
        r = lp_blokovi.optimiziraj_godina(P1, V1, 10)
        greski = lp_blokovi.proveri(r)
        assert not greski, " | ".join(greski)


print("\n7 · ЦЕНИ")


@test("16 kWh е поевтина по kWh од 10 kWh")
def _():
    a = config.BATERII[16] / 16
    b = config.BATERII[10] / 10
    assert a < b, (a, b)


@test("20 и 32 kWh се збир од два модула")
def _():
    assert config.BATERII[20] == 2 * config.BATERII[10]
    assert config.BATERII[32] == 2 * config.BATERII[16]


@test("инверторот се бира според моќноста на панелите")
def _():
    import ceni
    for kwp, ocekuvan in ((3, 6), (7.9, 6), (8, 6),
                          (8.1, 10), (12, 10), (15, 10),
                          (15.1, 15), (20, 15)):
        dobien = ceni.izberi_invertor_po_paneli(kwp)[0]
        assert dobien == ocekuvan, (kwp, dobien, ocekuvan)


@test("без панели инверторот се бира по полнењето на батеријата")
def _():
    import ceni
    # C-rate 0.5 → 32 kWh полни 16 kW
    assert ceni.izberi_invertor_po_baterija(32)[0] == 15
    assert ceni.izberi_invertor_po_baterija(10)[0] == 6
    assert ceni.izberi_invertor_po_baterija(16)[0] == 10


@test("кога има панели, тие одлучуваат, не батеријата")
def _():
    import ceni
    # 3 kWp панели со голема батерија → сепак 6 kW, по правилото
    assert ceni.izberi_invertor(3, 32)[0] == 6
    assert ceni.izberi_invertor(0, 32)[0] == 15


@test("цената е збир од ставките")
def _():
    import ceni
    r = ceni.presmetaj_cena(5, 10, "kjeramida")
    assert abs(sum(r["stavki_eur"].values()) - r["vkupno_eur"]) < 0.01


@test("нема откуп на вишокот никаде во моделот")
def _():
    import pathlib
    assert not hasattr(config, "FEED_IN"), "FEED_IN се вратил во config"
    for ime in ("lp_blokovi.py", "api.py", "index.html"):
        tekst = pathlib.Path(ime).read_text(encoding="utf-8")
        for zbor in ("feed_in", "feedIn", "cena_izvoz", "prihod"):
            assert zbor not in tekst, f"{ime} сè уште спомнува {zbor}"


@test("повиците кон lp_blokovi имаат точен број аргументи")
def _():
    import ast, inspect, pathlib
    import lp_blokovi
    drvo = ast.parse(pathlib.Path("api.py").read_text(encoding="utf-8"))
    for jazol in ast.walk(drvo):
        if not isinstance(jazol, ast.Call):
            continue
        f = jazol.func
        if not (isinstance(f, ast.Attribute)
                and isinstance(f.value, ast.Name)
                and f.value.id == "lp_blokovi"):
            continue
        fn = getattr(lp_blokovi, f.attr, None)
        assert fn is not None, f"lp_blokovi.{f.attr} не постои (api.py ред {jazol.lineno})"
        potpis = inspect.signature(fn)
        try:
            potpis.bind(*[None] * len(jazol.args),
                        **{k.arg: None for k in jazol.keywords})
        except TypeError as e:
            raise AssertionError(
                f"api.py ред {jazol.lineno}: lp_blokovi.{f.attr}(...) — {e}")


print("\n8 · API")


@test("нема недефинирани имиња во api.py")
def _():
    import ast, builtins, pathlib
    src = pathlib.Path("api.py").read_text()
    t = ast.parse(src)
    dek = set()
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            dek.add(n.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            dek.add(n.id)
        elif isinstance(n, ast.Import):
            for a in n.names:
                dek.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                dek.add(a.asname or a.name)
        elif isinstance(n, ast.arg):
            dek.add(n.arg)
    koristeni = {n.id for n in ast.walk(t)
                 if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    fali = sorted(koristeni - dek - set(dir(builtins)) - {"__file__"})
    assert not fali, fali


@test("сите рути што страницата ги вика постојат со точен метод")
def _():
    import re, pathlib
    api = pathlib.Path("api.py").read_text()
    html = pathlib.Path("index.html").read_text()
    ruti = dict()
    for pat, met in re.findall(r'@app\.route\("([^"]+)"(?:,\s*methods=\[([^\]]+)\])?\)', api):
        ruti[pat] = (met or "GET").replace('"', "").replace("'", "")
    for kraj in ("/api/sizing", "/api/paket", "/api/optimum",
                 "/api/profil", "/api/opis", "/api/ceni"):
        assert kraj in ruti, f"фали рута {kraj}"
    # страницата ги вика сите преку POST освен /api/ceni
    for kraj in ("/api/sizing", "/api/paket", "/api/optimum",
                 "/api/profil", "/api/opis"):
        assert "POST" in ruti[kraj], f"{kraj} не е POST"
    for kraj in ("/api/optimum", "/api/opis"):
        assert kraj in html, f"страницата не го вика {kraj}"


print("\n" + "=" * 56)
print(f"ПОМИНАА {len(OK)} · ПАДНАА {len(PAD)}")
if PAD:
    print("\nШто падна:")
    for ime, e in PAD:
        print(f"  · {ime}: {type(e).__name__}: {e}")
    sys.exit(1)
print("Сè е во ред.")
