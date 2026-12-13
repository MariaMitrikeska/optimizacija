"""
================================================================================
 API.PY — Чекор 5: Веб сервер (мостот меѓу браузерот и пресметките)
================================================================================
 Кога корисникот ќе кликне „Пресметај" во веб-страницата:

   Browser → JSON (сметки, греење, PV...) → ОВОЈ ФАЈЛ → presmetka.py
                                                              ↓
   Browser ← JSON (заштеди, отплата, препорака) ← ────────────┘

 Endpoints:
   GET  /            → ја сервира веб-страницата (index.html)
   POST /api/sizing  → главната пресметка
   GET  /api/health  → проверка дека серверот е жив

 Стартување:  python api.py  →  отвори http://127.0.0.1:5002/
================================================================================
"""
from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

import numpy as np
import pandas as pd

import config
import korisnicki_profil
import lp_blokovi
import podatoci
from podatoci import zemi_gi_site_podatoci
from lp_blokovi import smetka_vo_kwh

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("api")

ROOT = Path(__file__).parent
app = Flask(__name__, static_folder=str(ROOT), static_url_path="")
CORS(app)

log.info("Вчитувам PVGIS и ЕВН облици...")
_SITE = zemi_gi_site_podatoci(10000, "struja")

# Се користи ЕДНА сончева година, не сите четири.
#
# Две причини. Прво, тарифните блокови се месечни прагови — LP-то
# решава по еден проблем за секој пресметковен месец, па четири
# години значат 48 проблеми по капацитет наместо 12. Второ, резултатот
# и онака се изразува по година, па втората и третата ништо не додаваат.
#
# Се зема годината со најмногу часови: поместувањето од UTC во локално
# време фрла по еден час во соседните години.
_lok = _SITE.index.tz_convert(config.TIMEZONE)
_najpolna = int(pd.Series(_lok.year).value_counts().idxmax())
BAZA = _SITE[_lok.year == _najpolna]
INDEX = BAZA.index
GODINI = 1
log.info("Готово: сончева година %d · %d часа", _najpolna, len(BAZA))

# Привремени качени фајлови живеат само колку трае барањето
import tempfile


def _bool(x) -> bool:
    """Вредност од формулар или JSON → True/False."""
    if isinstance(x, bool):
        return x
    return str(x).strip().lower() in ("1", "true", "да", "yes", "on")


def _broj(x):
    """Вредност → float, или None ако не е број."""
    if x in (None, "", "null"):
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# Без ова Flask во debug режим враќа HTML страница со traceback, а
# страницата очекува JSON — и прелистувачот фрла нејасно
# „Серверот не врати JSON". Со ова секоја грешка е читлива.
@app.errorhandler(Exception)
def site_greski(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return jsonify({"greska": f"{e.code} {e.name}", "detali": e.description}), e.code
    log.exception("Нефатена грешка")
    return jsonify({"greska": f"{type(e).__name__}: {e}"[:400]}), 500


@app.route("/")
def index():
    """Отвори ја веб-страницата."""
    return send_from_directory(str(ROOT), "index.html")


@app.route("/api/health")
def health():
    """Брза проверка дека серверот работи."""
    return jsonify({"status": "ok"})


@app.route("/api/ceni")
def ceni():
    """Ги враќа СИТЕ цени и тарифи од config.py на фронтендот.

    Зошто? За да има само ЕДЕН извор на вистина — ако смениш цена во
    config.py, автоматски се менува и во веб страницата. Без дуплирање.
    """
    return jsonify({
        "baterii": config.BATERII,
        "baterii_modeli": config.BATERII_MODELI,
        "pv_ceni_eur": config.PV_CENI_EUR,
        "pv_prinos": config.PV_PRINOS_KWH_PO_KWP,
        "pv_max_kwp": config.PV_MAX_KWP_DOMAKINSTVO,
        "invertor_max_kw": config.INVERTOR_MAX_KW,
        "mkd_per_eur": config.MKD_PER_EUR,
        "tarifi": {
            "vt_blokovi": [[g if g else None, c] for g, c in config.VT_BLOKOVI],
            "nt": config.NT_CENA,
            "mrezarina": config.MREZARINA,
            "feed_in": config.FEED_IN,
            "vt_udel": config.VT_UDEL,
        },
    })


@app.route("/api/opis", methods=["POST"])
def opis():
    """Брз опис на потрошувачката, без никаква оптимизација.

    Страницата го вика ова штом корисникот ќе ги внесе сметките, за
    веднаш да види колку троши годишно и во која група паѓа. Нема LP
    тука — само претворање на сметките во kWh и избор на облик, што
    трае милисекунди.
    """
    p = request.get_json(force=True) or {}
    try:
        profil, izv = _profil_za_baranje(p)
    except ValueError as e:
        return jsonify({"greska": str(e)}), 400

    lok = profil.index.tz_convert(config.TIMEZONE)
    po_mesec = profil.groupby(np.asarray(lok.month)).sum().round(0)

    izv["po_mesec"] = {int(k): int(v) for k, v in po_mesec.items()}
    izv["kwh_godisno"] = round(float(profil.sum()))
    return jsonify(izv)


@app.route("/api/paket", methods=["POST"])
def paket():
    """Разложена цена на цел систем, плус отплата ако се бара.

    Ова е ОДВОЕНО од препораката за батеријата. Таа важи каква и да е
    одлуката за панелите — тука само се пресметува што би чинело и
    за колку би се вратило ако корисникот земе и панели.

    Тело (JSON): истите влезови за потрошувачка како /api/sizing, плус
        kwp            моќност на панелите (0 = само батерија)
        kapacitet      батерија во kWh
        krov           'kjeramida' | 'lim'
        ima_invertor   веќе има хибриден инвертер
        otplata        True → се решава LP и се враќа отплата и NPV
    """
    import ceni

    p = request.get_json(force=True) or {}
    try:
        kwp = float(p.get("kwp") or 0)
        kap = float(p.get("kapacitet") or 0)
    except (TypeError, ValueError):
        return jsonify({"greska": "kwp и kapacitet мора да се броеви"}), 400

    krov = p.get("krov") or config.KONSTRUKCIJA_PODRAZBIRANA
    ima_inv = _bool(p.get("ima_invertor"))

    try:
        r = ceni.presmetaj_cena(kwp, kap, krov, ima_inv)
    except ValueError as e:
        return jsonify({"greska": str(e)}), 400

    r["moduli"] = ceni.moduli_za_kapacitet(kap) if kap > 0 else []
    r["krov"] = krov

    pv = BAZA["pv_power_kw"] * (r["kwp"] / config.PV_KWP)
    r["godisno_proizvodstvo_kwh"] = round(float(pv.sum()))

    if not _bool(p.get("otplata")):
        return jsonify(r)

    # ── отплата на ЦЕЛИОТ систем ──
    #
    # Основата е куќа БЕЗ ништо — ни панели, ни батерија. Заштедата е
    # разликата до куќа со двете. Така отплатата го покрива целиот
    # пакет, не само батеријата.
    try:
        profil, izv = _profil_za_baranje(p)
    except ValueError as e:
        return jsonify({"greska": str(e)}), 400

    prazno = BAZA["pv_power_kw"] * 0.0
    gol = lp_blokovi.bez_baterija(profil, prazno, 0.0)["trosok_mkd"]

    if kap > 0:
        so = lp_blokovi.optimiziraj_po_meseci(profil, pv, kap, 0.0)["trosok_mkd"]
    else:
        so = lp_blokovi.bez_baterija(profil, pv, 0.0)["trosok_mkd"]

    # Само панели, за да се види што носи секој дел одделно
    samo_pv = lp_blokovi.bez_baterija(profil, pv, 0.0)["trosok_mkd"]

    zasteda = gol - so
    inv_mkd = r["vkupno_mkd"]

    r["ekonomija"] = {
        "trosok_bez_nisto_mkd": round(gol),
        "trosok_so_paket_mkd": round(so),
        "godisna_zasteda_mkd": round(zasteda),
        "zasteda_od_paneli_mkd": round(gol - samo_pv),
        "zasteda_od_baterija_mkd": round(samo_pv - so),
        "investicija_mkd": inv_mkd,
        "otplata_godini": _otplata(inv_mkd, zasteda),
        "npv_mkd": round(_npv(inv_mkd, zasteda)),
        "kwh_godisno": izv.get("kwh_godisno"),
    }
    return jsonify(r)


@app.route("/api/optimum", methods=["POST"])
def optimum():
    """Најди ја НАЈДОБРАТА комбинација панели + батерија.

    Истата логика како за батеријата, само на две оски. За секоја
    комбинација се решава целата година и се пресметува NPV; се враќа
    онаа со највисок. Инверторот не е одделна одлука — тој следи од
    моќноста на панелите (`config.INVERTOR_PO_PANELI`).

    ЗОШТО ДВЕ ФАЗИ

    Секоја комбинација со батерија бара 12 месечни LP-а. Седум големини
    панели × пет батерии = 420 LP-а, што е предолго за веб.

    Затоа прво се бираат панелите БЕЗ батерија — тоа не бара LP воопшто,
    зашто без батерија нема ниту една одлука да се донесе. Потоа, со
    избраните панели, се бара батеријата со LP.

    Приближувањето е мало: панелите го определуваат колку вишок има,
    а батеријата колку од тој вишок се зачувува. Првото скоро не зависи
    од второто.
    """
    import ceni

    p = request.get_json(force=True) or {}
    krov = p.get("krov") or config.KONSTRUKCIJA_PODRAZBIRANA
    ima_inv = _bool(p.get("ima_invertor"))

    try:
        profil, izv = _profil_za_baranje(p)
    except ValueError as e:
        return jsonify({"greska": str(e)}), 400

    prazno = BAZA["pv_power_kw"] * 0.0
    osnova = lp_blokovi.bez_baterija(profil, prazno, 0.0)["trosok_mkd"]

    # ── ФАЗА 1 · панели, без батерија, без LP ──
    pv_redovi = []
    for kwp in config.PV_KANDIDATI:
        c = ceni.presmetaj_cena(kwp, 0, krov, ima_inv)
        pv = BAZA["pv_power_kw"] * (c["kwp"] / config.PV_KWP)
        trosok = lp_blokovi.bez_baterija(profil, pv, 0.0)["trosok_mkd"]
        zasteda = osnova - trosok
        pv_redovi.append({
            "kwp_baran": kwp,
            "kwp": c["kwp"],
            "broj_paneli": c["broj_paneli"],
            "invertor_kw": c["invertor_kw"],
            "investicija_mkd": c["vkupno_mkd"],
            "proizvodstvo_kwh": round(float(pv.sum())),
            "godisna_zasteda_mkd": round(zasteda),
            "npv_mkd": round(_npv(c["vkupno_mkd"], zasteda)),
            "otplata_godini": _otplata(c["vkupno_mkd"], zasteda),
        })

    najdobar_pv = max(pv_redovi, key=lambda r: r["npv_mkd"])
    kwp = najdobar_pv["kwp"]
    pv = BAZA["pv_power_kw"] * (kwp / config.PV_KWP)
    trosok_pv = osnova - najdobar_pv["godisna_zasteda_mkd"]

    # ── ФАЗА 2 · батерија, со избраните панели ──
    bat_redovi = []
    for kap in [0] + list(config.BATERII_VEB):
        if kap == 0:
            trosok = trosok_pv
            dopolnitelno = 0.0
        else:
            trosok = lp_blokovi.optimiziraj_po_meseci(profil, pv, kap, 0.0)["trosok_mkd"]
            dopolnitelno = ceni.cena_baterija_eur(kap) * config.MKD_PER_EUR

        vkupna_inv = najdobar_pv["investicija_mkd"] + dopolnitelno
        zasteda = osnova - trosok
        bat_redovi.append({
            "kapacitet_kwh": kap,
            "dopolnitelna_investicija_mkd": round(dopolnitelno),
            "vkupna_investicija_mkd": round(vkupna_inv),
            "godisna_zasteda_mkd": round(zasteda),
            "npv_mkd": round(_npv(vkupna_inv, zasteda)),
            "otplata_godini": _otplata(vkupna_inv, zasteda),
        })

    najdobar = max(bat_redovi, key=lambda r: r["npv_mkd"])

    # Разложена цена на победничката комбинација
    cena = ceni.presmetaj_cena(kwp, najdobar["kapacitet_kwh"], krov, ima_inv)

    return jsonify({
        "profil": izv,
        "trosok_bez_nisto_mkd": round(osnova),
        "pv_kandidati": pv_redovi,
        "baterii": bat_redovi,
        "preporaka": {
            "kwp": kwp,
            "broj_paneli": najdobar_pv["broj_paneli"],
            "invertor_kw": najdobar_pv["invertor_kw"],
            "kapacitet_kwh": najdobar["kapacitet_kwh"],
            "investicija_mkd": najdobar["vkupna_investicija_mkd"],
            "godisna_zasteda_mkd": najdobar["godisna_zasteda_mkd"],
            "otplata_godini": najdobar["otplata_godini"],
            "npv_mkd": najdobar["npv_mkd"],
            "stavki_eur": cena["stavki_eur"],
            "stavki_mkd": cena["stavki_mkd"],
            "vkupno_eur": cena["vkupno_eur"],
            "se_isplati": najdobar["npv_mkd"] > 0,
        },
    })


def _otplata(investicija: float, zasteda: float, max_godini: int = 40):
    """За колку години се враќа. None ако не се враќа.

    Заштедата расте со цената на струјата, па реалната отплата е
    пократка од простото делење.
    """
    if zasteda <= 1:
        return None
    r, g = config.DISKONT, config.RAST_NA_STRUJA
    zbir = 0.0
    for t in range(1, max_godini + 1):
        cekor = zasteda * (1 + g) ** t / (1 + r) ** t
        if zbir + cekor >= investicija:
            return round(t - 1 + (investicija - zbir) / cekor, 1)
        zbir += cekor
    return None


@app.route("/api/profil", methods=["POST"])
def profil():
    """Качи часовен профил од ЕВН и добиј опис.

    Корисникот прво гледа што препознала алатката — колку kWh, во која
    група паѓа, дали веќе има панели. Дури потоа пресметува.
    """
    if "fajl" not in request.files:
        return jsonify({"greska": "Нема качена датотека"}), 400

    f = request.files["fajl"]
    nastavka = Path(f.filename or "profil.xlsx").suffix or ".xlsx"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=nastavka)
    f.save(tmp.name)

    try:
        red = korisnicki_profil.procitaj(tmp.name)
        izvestaj = korisnicki_profil.opisi(red)
        PROFILI[_kluc(f)] = red
    except Exception as e:  # noqa: BLE001
        log.exception("Неуспешно читање на качениот профил")
        return jsonify({
            "greska": "Датотеката не е во очекуваниот ЕВН формат",
            "detali": str(e)[:300],
        }), 400
    finally:
        Path(tmp.name).unlink(missing_ok=True)

    po_mesec = red.groupby(red.index.month).sum().round(0)
    izvestaj["po_mesec"] = {int(k): int(v) for k, v in po_mesec.items()}
    izvestaj["kluc"] = _kluc(f)
    return jsonify(izvestaj)


def _kluc(f) -> str:
    """Клуч под кој се памети качениот профил меѓу двете барања."""
    return f"{f.filename}"


# Качените профили се држат во меморија меѓу /api/profil и /api/sizing.
# Нема база — алатката работи локално, за едно лице.
PROFILI: dict[str, object] = {}


def _profil_za_baranje(p: dict) -> tuple[object, dict]:
    """Направи го часовниот профил според тоа што внел корисникот."""
    kluc = p.get("profil_kluc")
    if kluc and kluc in PROFILI:
        red = PROFILI[kluc]
        izvestaj = korisnicki_profil.opisi(red)
        izvestaj["izvor"] = "качен профил од ЕВН"
        return korisnicki_profil.poramni(red, INDEX), izvestaj

    smetki = p.get("smetki") or {}
    greenje = p.get("greenje", "struja")

    if sum(1 for v in smetki.values() if v) >= 4:
        profil, izvestaj = podatoci.profil_od_4_smetki(INDEX, smetki, greenje)
        izvestaj["izvor"] = "четири сезонски сметки"
        return profil, izvestaj

    # Нема ни профил ни четири сметки: само годишна потрошувачка.
    # Обликот доаѓа од групата што одговара на греењето.
    godisen = float(p.get("load") or 10000)
    if sum(1 for v in smetki.values() if v):
        # делумни сметки: собери ги и прошири ги на година
        poznati = {k: v for k, v in smetki.items() if v}
        mesecni = sum(smetka_vo_kwh(float(v)) for v in poznati.values())
        godisen = mesecni / len(poznati) * 12

    profil = podatoci.napravi_load_profil(INDEX, None, godisen, greenje)
    return profil, {
        "izvor": "годишна потрошувачка",
        "grupa": podatoci.GREENJE_OBLIK[greenje][0],
        "kwh_godisno": round(godisen),
        "sigurnost": "груба · нема сезонски сметки",
    }


@app.route("/api/sizing", methods=["POST"])
def sizing():
    """Главната пресметка.

    Три можни влеза за потрошувачката, по ред на точност:
      1. качен часовен профил од ЕВН
      2. четири сезонски сметки + тип греење
      3. само годишна потрошувачка

    Батеријата се оценува со ТОЧНО моделирана прогресивна тарифа:
    блоковите се променливи во LP-то, вишокот вреди нула, и заштедата
    доаѓа од избегнато влегување во поскап блок.
    """
    p = request.get_json(force=True) or {}

    pv_kwp = float(p.get("pv") or 0.0)
    caps = [c for c in (p.get("caps") or list(config.BATERII)) if c and c > 0]
    cena_izvoz = float(p.get("feed_in") or 0.0)

    try:
        profil, izv = _profil_za_baranje(p)
    except ValueError as e:
        return jsonify({"greska": str(e)}), 400

    # Панелите: PVGIS за Скопје, скалирани на внесената моќност.
    # Ако качениот профил е НЕТО (куќа што веќе има панели),
    # производството е веќе одземено — не се моделира повторно.
    if izv.get("ima_paneli"):
        pv = BAZA["pv_power_kw"] * 0.0
        izv["napomena"] = (
            "Качениот профил е нето — производството на твоите панели е "
            "веќе одземено од мерењето. Не го моделирам повторно."
        )
    else:
        pv = BAZA["pv_power_kw"] * (pv_kwp / config.PV_KWP)

    log.info("Барање: %s · %s kWh/год · %s kWp · батерии %s",
             izv.get("izvor"), izv.get("kwh_godisno"), pv_kwp, caps)

    osnova = lp_blokovi.bez_baterija(profil, pv, cena_izvoz)
    trosok_bez = osnova["trosok_mkd"] / GODINI

    rows = [{
        "capacity_kwh": 0.0,
        "annual_savings_mkd": 0.0,
        "annual_cost_no_battery_mkd": trosok_bez,
        "annual_cost_with_battery_mkd": trosok_bez,
        "investment_mkd": 0.0,
        "payback_years": None,
        "npv_10yr_mkd": 0.0,
        "self_consumption_pct": osnova["samopotrosuvacka_pct"],
    }]

    for kap in sorted(caps):
        r = lp_blokovi.optimiziraj_po_meseci(profil, pv, kap, cena_izvoz)
        trosok_so = r["trosok_mkd"] / GODINI
        zasteda = trosok_bez - trosok_so
        investicija = float(config.BATERII.get(kap, 0))
        rows.append({
            "capacity_kwh": float(kap),
            "annual_savings_mkd": zasteda,
            "annual_cost_no_battery_mkd": trosok_bez,
            "annual_cost_with_battery_mkd": trosok_so,
            "investment_mkd": investicija,
            "payback_years": (investicija / zasteda) if zasteda > 1 else None,
            "npv_10yr_mkd": _npv(investicija, zasteda),
            "self_consumption_pct": r["samopotrosuvacka_pct"],
            "po_blokovi": r["po_blokovi"],
        })

    validni = [r for r in rows if r["capacity_kwh"] > 0]
    so_otplata = [r for r in validni if r["payback_years"] is not None]
    naj_npv = max(validni, key=lambda r: r["npv_10yr_mkd"])
    naj_zasteda = max(validni, key=lambda r: r["annual_savings_mkd"])
    naj_self = max(validni, key=lambda r: r["self_consumption_pct"])

    return jsonify({
        "inputs": {
            "load": izv.get("kwh_godisno"),
            "pv": pv_kwp,
            "tariff_high": config.VT_BLOKOVI[1][1],
            "tariff_low": config.NT_CENA,
            "feed_in": cena_izvoz,
            "caps": [0] + sorted(caps),
            "greenje": p.get("greenje", "struja"),
            "blok": _najvisok_blok(osnova["po_blokovi"]),
        },
        "profil": izv,
        "blokovi_bez_baterija": osnova["po_blokovi"],
        "rows": rows,
        "recommendations": {
            "fastest_payback_kwh": (min(so_otplata, key=lambda r: r["payback_years"])["capacity_kwh"]
                                    if so_otplata else None),
            "fastest_payback_years": (min(so_otplata, key=lambda r: r["payback_years"])["payback_years"]
                                      if so_otplata else None),
            "max_savings_kwh": naj_zasteda["capacity_kwh"],
            "max_savings_mkd": naj_zasteda["annual_savings_mkd"],
            "max_npv_kwh": naj_npv["capacity_kwh"],
            "max_npv_mkd": naj_npv["npv_10yr_mkd"],
            "max_self_consumption_kwh": naj_self["capacity_kwh"],
            "max_self_consumption_pct": naj_self["self_consumption_pct"],
        },
        "preporaka": naj_npv if naj_npv["npv_10yr_mkd"] > 0 else None,
    })


def _npv(investicija: float, zasteda: float) -> float:
    """Нето сегашна вредност за животниот век на батеријата."""
    r, g, n = config.DISKONT, config.RAST_NA_STRUJA, config.ZIVOTEN_VEK
    return sum(zasteda * (1 + g) ** t / (1 + r) ** t
               for t in range(1, n + 1)) - investicija


def _najvisok_blok(po_blokovi: dict) -> int:
    """Најдлабокиот тарифен блок во кој влегува куќата низ годината."""
    naj = 1
    for q in po_blokovi.values():
        for i, x in enumerate(q):
            if x > 1:
                naj = max(naj, i + 1)
    return naj


def _port_zafaten(port: int) -> bool:
    import socket
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    import os

    PORT = 5002

    # Со вклучен reloader, Flask пушта ДЕТЕ процес што го врти серверот.
    # Детето повторно би поминало низ оваа проверка и би го нашло
    # портот зафатен — од сопствениот родител. Затоа проверката важи
    # само за првото пуштање.
    #
    # WERKZEUG_RUN_MAIN е поставена само во детето.
    prvo_pustanje = os.environ.get("WERKZEUG_RUN_MAIN") != "true"

    if prvo_pustanje and _port_zafaten(PORT):
        print(f"Port {PORT} е зафатен. Ослободи го со:  "
              f"lsof -ti:{PORT} | xargs kill -9")
        raise SystemExit(1)

    if prvo_pustanje:
        log.info("Стартувам на http://127.0.0.1:%d", PORT)

    # use_reloader=True: серверот сам се подига штом ќе се смени .py фајл
    app.run(host="127.0.0.1", port=PORT, debug=True, use_reloader=True)
