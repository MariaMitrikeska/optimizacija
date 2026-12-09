"""
================================================================================
 PRESMETKA.PY — Чекор 4: Која батерија е НАЈИСПЛАТЛИВА?
================================================================================
 Овој фајл го спојува сè:

   1. Од 4-те СМЕТКИ на корисникот (март/јуни/септ/дек) → колку kWh троши
      и во КОЈ EVN БЛОК спаѓа (важно: батеријата ги заменува најскапите kWh!)

   2. За СЕКОЈА батерија од понудата (5/10/20/30 kWh, реални цени):
      пушти LP оптимизација на 4 сезонски недели → годишна заштеда

   3. ЕКОНОМИКА: инвестиција → отплата → NPV → препорака

 Зошто 4 сезонски недели а не цела година?
   LP за цела година трае 5+ мин. Затоа: по 1 типична недела од секоја
   сезона × 52/4. Грешка < 5%, а трае < 60 сек. (валидирано)
================================================================================
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config
from lp_optimizacija import optimalen_dispech, bez_baterija

SEZONSKI_NEDELI = {
    "zima":    "2023-01-16",
    "prolet":  "2023-04-10",
    "leto":    "2023-07-10",
    "esen":    "2023-10-09",
}


def ceni_po_cas(index: pd.DatetimeIndex, vt_cena: float,
                rezim: str = "domakinstvo") -> pd.Series:
    """За секој час: колку чини 1 kWh од EVN (тарифа + мрежарина).

    ДВА СОСЕМА РАЗЛИЧНИ РЕЖИМИ:

    1) ДОМАЌИНСТВО — ДВЕ тарифи:
         ВТ (скапо): 07-13 и 15-22, понеделник-сабота
         НТ (ефтино): ноќе 22-07, попладне 13-15, цела недела
       → батеријата заработува и преку арбитража (полни ефтино, празни скапо)

    2) ФИРМА („мали потрошувачи") — ЕДНА рамна тарифа:
         иста цена 24 часа, секој ден, без блокови
       → нема арбитража; батеријата заработува само преку само-потрошувачка
         на сопственото сонце (но цената е ~18 ден/kWh — доволно вредно)
    """
    if rezim == "biznis":
        cena = np.full(len(index), config.BIZNIS_CENA + config.BIZNIS_MREZARINA)
        return pd.Series(cena, index=index)

    local = index.tz_convert(config.TIMEZONE)
    vt = np.isin(local.hour, config.VT_CASOVI) & (local.dayofweek < 6)
    cena = np.where(vt, vt_cena, config.NT_CENA) + config.MREZARINA
    return pd.Series(cena, index=index)


def smetka_vo_kwh(mesecna_smetka: float) -> float:
    """Инверзна пресметка: од месечна сметка (МКД) → месечни kWh.

    Сметката се состои од: ВТ блокови (за ~50% од kWh) + НТ (50%) + мрежарина.
    Бараме kWh со бисекција (пробуваме сè додека не се совпадне).
    """
    def kolku_cini(m_kwh):
        vt_del = m_kwh * config.VT_UDEL
        nt_del = m_kwh * (1 - config.VT_UDEL)
        cost, prev, ostatok = 0.0, 0, vt_del
        for granica, cena in config.VT_BLOKOVI:
            g = granica if granica else float("inf")
            del_ = min(ostatok, g - prev)
            if del_ <= 0:
                break
            cost += del_ * cena
            ostatok -= del_
            prev = g
        return cost + nt_del * config.NT_CENA + m_kwh * config.MREZARINA

    lo, hi = 10.0, 10000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if kolku_cini(mid) < mesecna_smetka:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def marginalen_blok(mesecen_vt_kwh: float) -> tuple[int, float]:
    """Во кој блок ЗАВРШУВА потрошувачката → тоа е цената што батеријата ја штеди.

    Пример: 800 kWh месечно во ВТ → последните kWh се во Блок 3 (8.4573).
    Батеријата ГИ ЗАМЕНУВА токму тие најскапи kWh!
    """
    granici = [(210, 1), (630, 2), (1050, 3), (float("inf"), 4)]
    ceni = {1: 5.0502, 2: 6.3348, 3: 8.4573, 4: 20.83}
    for granica, blok in granici:
        if mesecen_vt_kwh <= granica:
            return blok, ceni[blok]
    return 4, ceni[4]


def od_4_smetki(smetki: dict) -> tuple[float, dict, int, float]:
    """Од 4-те сезонски сметки → (годишен kWh, сезонски тежини, блок, ВТ цена).

    Зошто 4 сметки? Една сметка не кажува КОГА трошиш. Куќа што се грее
    на струја има декемвриска сметка 2-3× поголема од јунската — тоа
    драматично влијае колку батерија ѝ треба зиме vs лете.

    smetki = {"mart": 5000, "juni": 3000, "septemvri": 3500, "dekemvri": 9000}
    """
    sezona_mapa = {"mart": "prolet", "juni": "leto",
                   "septemvri": "esen", "dekemvri": "zima"}

    mesecni_kwh = {}
    for mesec, iznos in smetki.items():
        if iznos and iznos > 0:
            mesecni_kwh[sezona_mapa[mesec]] = smetka_vo_kwh(float(iznos))

    if not mesecni_kwh:
        raise ValueError("Барем една сметка мора да е внесена")

    prosek = np.mean(list(mesecni_kwh.values()))
    godisen_kwh = prosek * 12

    tezini = {s: kwh / prosek for s, kwh in mesecni_kwh.items()}
    for s in SEZONSKI_NEDELI:
        tezini.setdefault(s, 1.0)

    najgolem = max(mesecni_kwh.values())
    blok, vt_cena = marginalen_blok(najgolem * config.VT_UDEL)

    return godisen_kwh, tezini, blok, vt_cena


def testiraj_site_baterii(
    df: pd.DataFrame,
    godisen_kwh: float,
    pv_kwp: float,
    vt_cena: float,
    tezini: dict | None = None,
    kapaciteti: list | None = None,
    rezim: str = "domakinstvo",
) -> list[dict]:
    """За секоја батерија: LP на 4 сезонски недели → годишна заштеда → економија.

    Враќа листа од редови: капацитет, цена, заштеда, отплата, NPV,
    само-потрошувачка (% од PV енергијата искористена дома).
    """
    katalog = config.BATERII_BIZNIS if rezim == "biznis" else config.BATERII
    kapaciteti = kapaciteti or list(katalog.keys())

    godini = df.index.year.nunique()
    load_skala = godisen_kwh / (df["load_kwh"].sum() / godini)
    pv_skala = pv_kwp / config.PV_KWP
    # на пр. 8 / 5 = 1.6
    # pv_kwp е тоа што корисникот го внел во формата.




    profil_tezini = {}
    for sezona, start in SEZONSKI_NEDELI.items():
        s = pd.Timestamp(start, tz="UTC")
        profil_tezini[sezona] = float(df.loc[s: s + pd.Timedelta(hours=167), "load_kwh"].sum())
    prosek_profil = np.mean(list(profil_tezini.values()))
    profil_tezini = {k: v / prosek_profil for k, v in profil_tezini.items()}

    if tezini:
        korekcija = {s: tezini.get(s, 1.0) / profil_tezini[s] for s in SEZONSKI_NEDELI}
    else:
        korekcija = {s: 1.0 for s in SEZONSKI_NEDELI}

    def nedelna_presmetka(kapacitet):
        """Врати (годишен трошок, self-consumption %) за даден капацитет."""
        vkupno, izvoz, pv_suma = 0.0, 0.0, 0.0
        for sezona, start in SEZONSKI_NEDELI.items():
            s = pd.Timestamp(start, tz="UTC")
            w = df.loc[s: s + pd.Timedelta(hours=167)]
            load = w["load_kwh"] * load_skala * korekcija[sezona]
            pv = w["pv_power_kw"] * pv_skala
            #w е една сезонска недела. Целата колона се множи одеднаш.


            ceni = ceni_po_cas(w.index, vt_cena, rezim)
            if kapacitet == 0:
                r = bez_baterija(load, pv, ceni, config.FEED_IN)
            else:
                r = optimalen_dispech(load, pv, ceni, config.FEED_IN, kapacitet)
            vkupno += r["trosok"]
            izvoz += r["izvoz_kwh"]
            pv_suma += float(pv.sum())
        self_pct = 100 * (1 - izvoz / pv_suma) if pv_suma > 0 else 0.0
        return vkupno / 4 * 52, self_pct

    baza, baza_self = nedelna_presmetka(0)

    def cena_za(kapacitet):
        """Реална цена од понудата, или проценка 17.526 МКД/kWh за меѓу-големини."""
        return katalog.get(kapacitet, round(kapacitet * 17526))

    rezultati = [{
        "kapacitet_kwh": 0, "cena_mkd": 0, "zasteda_godisno": 0,
        "otplata_godini": None, "npv_mkd": 0,
        "trosok_bez": round(baza), "trosok_so": round(baza),
        "self_pct": round(baza_self, 1),
    }]
    for kapacitet in kapaciteti:
        if kapacitet == 0:
            continue
        cena = cena_za(kapacitet)
        godisen_trosok, self_pct = nedelna_presmetka(kapacitet)
        zasteda = baza - godisen_trosok

        otplata = _otplata_so_rast(cena, zasteda)

        npv = sum(
            zasteda * (1 + config.RAST_NA_STRUJA) ** t / (1 + config.DISKONT) ** t
            for t in range(1, config.ZIVOTEN_VEK + 1)
        ) - cena

        rezultati.append({
            "kapacitet_kwh": kapacitet,
            "cena_mkd": cena,
            "zasteda_godisno": round(zasteda),
            "otplata_godini": round(otplata, 1) if otplata != float("inf") else None,
            "npv_mkd": round(npv),
            "trosok_bez": round(baza),
            "trosok_so": round(godisen_trosok),
            "self_pct": round(self_pct, 1),
        })
    return rezultati


def _otplata_so_rast(investicija: float, zasteda: float) -> float:
    """За колку години кумулативната заштеда ја стигнува инвестицијата
    (заштедата расте 2.5% годишно бидејќи струјата поскапува)."""
    if zasteda <= 1:
        return float("inf")
    kumulativno = 0.0
    for t in range(1, 41):
        godisna = zasteda * (1 + config.RAST_NA_STRUJA) ** (t - 1)
        if kumulativno + godisna >= investicija:
            return t - 1 + (investicija - kumulativno) / godisna
        kumulativno += godisna
    return float("inf")


def preporaka(rezultati: list[dict]) -> dict:
    """Избери ја најдобрата батерија: онаа со НАЈВИСОК NPV.

    (NPV ги комбинира и заштедата и цената — најчесен критериум во пракса)
    Редот со 0 kWh (без батерија) се прескокнува — тој е само референца.
    """
    kandidati = [r for r in rezultati if r["kapacitet_kwh"] > 0]
    return max(kandidati, key=lambda r: r["npv_mkd"])


# ══════════════════════════════════════════════════════════════════════
#  АНАЛИЗА НА ЧУВСТВИТЕЛНОСТ — само за истражување, НЕ се прикажува
#  во веб апликацијата. Се повикува рачно: python presmetka.py
# ══════════════════════════════════════════════════════════════════════

SCENARIJA = {
    "пад −2%/год":      -0.020,
    "пад −1%/год":      -0.010,
    "стагнација 0%":     0.000,
    "основно +2.5%/год": 0.025,
    "раст +5%/год":      0.050,
    "раст +8%/год":      0.080,
}


def npv_so_rast(investicija: float, zasteda: float, rast: float,
                diskont: float | None = None, godini: int | None = None) -> float:
    """NPV за произволна стапка на раст на цената на струјата.

    Истата формула како во testiraj_site_baterii, но `rast` е параметар
    наместо да се чита од config. Дозволува и НЕГАТИВЕН раст (поевтинување).
    """
    r = config.DISKONT if diskont is None else diskont
    n = config.ZIVOTEN_VEK if godini is None else godini
    return sum(zasteda * (1 + rast) ** t / (1 + r) ** t
               for t in range(1, n + 1)) - investicija


def otplata_so_rast(investicija: float, zasteda: float, rast: float,
                    max_godini: int = 40) -> float:
    """Отплата за произволна стапка на раст (може и негативна).

    Ако струјата поевтинува, заштедата секоја година е помала — можно е
    инвестицијата никогаш да не се врати. Тогаш се враќа inf.
    """
    if zasteda <= 1:
        return float("inf")
    kumulativno = 0.0
    for t in range(1, max_godini + 1):
        godisna = zasteda * (1 + rast) ** (t - 1)
        if kumulativno + godisna >= investicija:
            return t - 1 + (investicija - kumulativno) / godisna
        kumulativno += godisna
    return float("inf")


def analiza_scenarija(rezultati: list[dict],
                      scenarija: dict | None = None) -> pd.DataFrame:
    """Како се менува препораката ако струјата поскапува ПОИНАКУ?

    ЗОШТО ОВА ПОСТОИ
    -----------------
    Основната пресметка претпоставува +2.5% годишно поскапување. Тоа е
    претпоставка, не факт. Реалноста во Македонија беше нерамномерна —
    околу +20% во 2022, +7.4% во 2023, а потоа речиси рамно.

    Но цената може и да ПАДНЕ: поевтини обновливи извори, регулаторна
    одлука, промена на пазарот. Затоа тука се тестираат и негативни стапки.

    ШТО Е ВАЖНО ДА СЕ ВИДИ
    -----------------------
    Не колку се менува NPV — тоа е очекувано. Туку дали се менува
    ПРЕПОРАКАТА, односно кој капацитет победува. Ако истиот капацитет
    победува во сите сценарија, заклучокот е робустен и не зависи од
    претпоставката. Тоа е најсилното нешто што може да се тврди.

    Влез: `rezultati` од testiraj_site_baterii()
    Излез: DataFrame — по еден ред за секое сценарио
    """
    scen = SCENARIJA if scenarija is None else scenarija
    validni = [r for r in rezultati if r["kapacitet_kwh"] > 0]
    if not validni:
        raise ValueError("Нема валидни резултати за анализа")

    redovi = []
    for ime, rast in scen.items():
        po_baterija = []
        for r in validni:
            npv = npv_so_rast(r["cena_mkd"], r["zasteda_godisno"], rast)
            otp = otplata_so_rast(r["cena_mkd"], r["zasteda_godisno"], rast)
            po_baterija.append({"kap": r["kapacitet_kwh"], "npv": npv, "otp": otp})

        najdobra = max(po_baterija, key=lambda x: x["npv"])
        pozitivni = [x for x in po_baterija if x["npv"] > 0]

        redovi.append({
            "сценарио": ime,
            "раст %": round(rast * 100, 1),
            "препорака kWh": najdobra["kap"],
            "NPV (МКД)": round(najdobra["npv"]),
            "отплата (год)": (round(najdobra["otp"], 1)
                              if najdobra["otp"] != float("inf") else None),
            "колку се исплатат": f"{len(pozitivni)}/{len(po_baterija)}",
        })

    return pd.DataFrame(redovi)


def analiza_diskont(rezultati: list[dict],
                    stapki: tuple = (0.03, 0.05, 0.08, 0.10)) -> pd.DataFrame:
    """Истото, но за дисконтната стапка наместо за растот на струјата.

    Повисок дисконт значи дека идните заштеди вредат помалку денес —
    инвестицијата изгледа помалку привлечна.
    """
    validni = [r for r in rezultati if r["kapacitet_kwh"] > 0]
    redovi = []
    for d in stapki:
        po_baterija = [
            {"kap": r["kapacitet_kwh"],
             "npv": npv_so_rast(r["cena_mkd"], r["zasteda_godisno"],
                                config.RAST_NA_STRUJA, diskont=d)}
            for r in validni
        ]
        najdobra = max(po_baterija, key=lambda x: x["npv"])
        redovi.append({
            "дисконт %": round(d * 100, 1),
            "препорака kWh": najdobra["kap"],
            "NPV (МКД)": round(najdobra["npv"]),
            "колку се исплатат": f"{sum(1 for x in po_baterija if x['npv'] > 0)}"
                                 f"/{len(po_baterija)}",
        })
    return pd.DataFrame(redovi)


if __name__ == "__main__":
    # ══════════════════════════════════════════════════════════════════
    #  Анализа на чувствителност — се пушта со:  python presmetka.py
    #  Ова НЕ влијае на веб апликацијата, само печати во терминал.
    # ══════════════════════════════════════════════════════════════════
    from podatoci import zemi_gi_site_podatoci

    GODISEN_KWH = 17793      # домаќинство со сметка ~10.000 ден/месец
    PV_KWP = 5.0

    print("Вчитувам податоци и пресметувам...\n")
    df = zemi_gi_site_podatoci(GODISEN_KWH, "struja")
    blok, vt_cena = marginalen_blok(GODISEN_KWH / 12 * config.VT_UDEL)
    rez = testiraj_site_baterii(df, GODISEN_KWH, PV_KWP, vt_cena)

    print(f"Домаќинство: {GODISEN_KWH:,} kWh/год · PV {PV_KWP} kWp · "
          f"маргинален блок ВТ{blok} ({vt_cena} ден)\n")

    print("═" * 70)
    print("ОСНОВНА ПРЕСМЕТКА")
    print("═" * 70)
    osnovni = pd.DataFrame([
        {"kWh": r["kapacitet_kwh"], "цена": r["cena_mkd"],
         "заштеда/год": r["zasteda_godisno"], "отплата": r["otplata_godini"],
         "NPV": r["npv_mkd"]}
        for r in rez if r["kapacitet_kwh"] > 0
    ])
    print(osnovni.to_string(index=False))
    print(f"\nПрепорака: {preporaka(rez)['kapacitet_kwh']} kWh")

    print("\n" + "═" * 70)
    print("СЦЕНАРИЈА — што ако струјата НЕ поскапува како што претпоставуваме")
    print("═" * 70)
    print(analiza_scenarija(rez).to_string(index=False))

    print("\n" + "═" * 70)
    print("ЧУВСТВИТЕЛНОСТ НА ДИСКОНТНАТА СТАПКА")
    print("═" * 70)
    print(analiza_diskont(rez).to_string(index=False))

    preporaki = set(analiza_scenarija(rez)["препорака kWh"])
    print("\n" + "─" * 70)
    if len(preporaki) == 1:
        print(f"✓ РОБУСНО: истата препорака ({preporaki.pop()} kWh) во СИТЕ сценарија.")
        print("  Заклучокот не зависи од претпоставката за раст на цената.")
    else:
        print(f"⚠ Препораката се менува низ сценаријата: {sorted(preporaki)} kWh")
        print("  Значи изборот зависи од претпоставката — вреди да се спомене.")
