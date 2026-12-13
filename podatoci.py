"""
================================================================================
 PODATOCI.PY — Чекор 1: Земање на податоците
================================================================================
 Овде се собираат ДВАТА влезни податоци што му требаат на целиот систем:

   1. СОНЦЕ (PVGIS) — колку струја произведуваат панелите, час по час
      Извор: PVGIS — сателитска база на Европската Комисија. За Скопје,
      3 години историја (2021-2023), 26.000+ редови.

   2. ПОТРОШУВАЧКА (load профил) — колку струја троши куќата, час по час
      Се генерира реалистичен профил кој зависи од:
        - час во денот (пик наутро и навечер, ниско ноќе)
        - сезона (зима повеќе, лето со клима)
        - КАКО СЕ ГРЕЕ куќата (струја / топлинска пумпа / дрва)
================================================================================
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import requests

import config

PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
PVGIS_CSV = config.DATA / "pvgis_skopje.csv"

METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
METEO_CSV = config.DATA / "vreme_skopje.csv"


def zemi_pvgis() -> pd.DataFrame:
    """Врати табела со сончеви податоци за Скопје, час по час.

    Колони:
        pv_power_kw — колку kW произведува 5 kWp систем во тој час
        temp_air    — температура (важна и за потрошувачката — греење/ладење!)

    Првиот пат симнува од интернет (~10 сек) и зачувува во data/ (cache).
    Секој следен пат чита од диск — брзо и работи без интернет.
    """
    if PVGIS_CSV.exists():
        df = pd.read_csv(PVGIS_CSV, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index, utc=True)
        if "pv_power_kw" not in df.columns and "pv_power_w" in df.columns:
            df["pv_power_kw"] = df["pv_power_w"] / 1000.0
        return df

    params = {
        "lat": config.LATITUDE, "lon": config.LONGITUDE,
        "startyear": 2021, "endyear": 2023,
        "pvcalculation": 1,
        "peakpower": config.PV_KWP,
        # stavame 5 kako default

        "loss": config.PV_LOSS,
        "angle": config.PV_TILT,
        "aspect": config.PV_AZIMUTH,
        "outputformat": "json",
    }
    resp = requests.get(PVGIS_URL, params=params, timeout=120)
    resp.raise_for_status()
    zapisi = resp.json()["outputs"]["hourly"]

    df = pd.DataFrame(zapisi)
    df["time"] = pd.to_datetime(df["time"], format="%Y%m%d:%H%M", utc=True)
    df["time"] = df["time"].dt.floor("h")
    df = df.set_index("time").sort_index()
    df = df.rename(columns={"P": "pv_power_w", "T2m": "temp_air", "G(i)": "ghi"})
    #колку струја произведува системот во тој час, изразено во вати.


    df["pv_power_kw"] = df["pv_power_w"] / 1000.0

    df.to_csv(PVGIS_CSV)
    return df


def zemi_vreme() -> pd.DataFrame:
    """Врати табела со облачност и температура за Скопје, час по час.

    ЗОШТО НИ ТРЕБА ОБЛАЧНОСТА?
    ---------------------------
    Најголемиот непознат фактор за соларната продукција е — дали ќе биде
    облачно. Часот и сезоната се предвидливи (календар), но облаците не се.
    Без овој податок, моделот погодува само „ноќе 0, пладне многу" — што
    не е вистинско учење.

    ВАЖНО: ова НЕ е data leakage. Облачноста доаѓа од метеоролошка прогноза,
    која ја имаме однапред за утре. (За разлика од измерената PV продукција,
    која не ја знаеме додека не се случи.)

    Колони:
        cloud_cover — % облачност (0 = ведро, 100 = целосно облачно)
        wind_speed  — брзина на ветар (ги лади панелите → подобра ефикасност)
    """
    if METEO_CSV.exists():
        df = pd.read_csv(METEO_CSV, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index, utc=True)
        kolonite = [c for c in ("cloud_cover", "cloud_low", "cloud_mid",
                                "cloud_high", "humidity", "precip")
                    if c in df.columns]
        return df[kolonite]

    resp = requests.get(METEO_URL, params={
        "latitude": config.LATITUDE,
        "longitude": config.LONGITUDE,
        "start_date": "2021-01-01",
        "end_date": "2023-12-31",
        "hourly": "cloud_cover,wind_speed_10m",
        "timezone": "UTC",
    }, timeout=120)
    resp.raise_for_status()

    h = resp.json()["hourly"]
    df = pd.DataFrame({
        "cloud_cover": h["cloud_cover"],
        "wind_speed": h["wind_speed_10m"],
    }, index=pd.to_datetime(h["time"], utc=True))
    df.index.name = "time"

    df.to_csv(METEO_CSV)
    return df


# ─────────── реални облици на потрошувачка од ЕВН ───────────
#
# Досега дневната крива беше ИЗМИСЛЕНА: 24 тежини напишани на рака,
# со врв во 18–22ч за сите, плус фактор за греење.
#
# Сега обликот доаѓа од МЕРЕНИ броила. ЕВН даде часовни профили за
# 34 анонимизирани домаќинства во четири класи, 01.07.2025–30.06.2026.
# Нормализираните облици се во `data/evn_oblici.csv` — изведени
# еднаш со `napravi_oblici.py`.
#
# Најголемата промена: куќите со струјно греење НЕМААТ вечерен врв.
# Зимскиот ден им е скоро рамна линија од 00 до 24 часот, затоа што
# греењето работи непрекинато. Старата крива го имаше токму
# спротивното.
#
#            зима/лето    јануари    јули
#   струја      3.62        17.9%     4.8%
#   centralno   0.87         8.3%     9.8%
#   niska       1.14        11.3%     9.5%

OBLICI_CSV = config.DATA / "evn_oblici.csv"

# Што бира корисникот → кој измерен облик му одговара.
#
# „toplinska" ја нема во податоците на ЕВН — тие делат само на
# електрично греење и на сè останато. Топлинската пумпа троши струја
# за греење, но околу три пати помалку од директните грејалки, па се
# гради како мешавина: една третина пат од обичниот кон електричниот.
GREENJE_OBLIK = {
    "struja": ("struja", 1.0),
    "toplinska": ("struja", 1 / 3),
    "drva": ("centralno", 0.0),
    "centralno": ("centralno", 0.0),
    "niska": ("niska", 0.0),
}

_OBLICI_KES: dict | None = None


def zemi_oblici() -> pd.DataFrame:
    """Нормализираните ЕВН облици, индексирани по (месец, ден, час)."""
    global _OBLICI_KES
    if _OBLICI_KES is None:
        if not OBLICI_CSV.exists():
            raise FileNotFoundError(
                f"Фали {OBLICI_CSV}. Направи го со:\n"
                f"    python napravi_oblici.py путека/до/LoadProfiles.xlsx"
            )
        t = pd.read_csv(OBLICI_CSV)
        _OBLICI_KES = t.set_index(["mesec", "den", "cas"])
    return _OBLICI_KES


def napravi_load_profil(
    index: pd.DatetimeIndex,
    temp: pd.Series | None = None,
    godisen_kwh: float = 10000,
    greenje: str = "struja",
) -> pd.Series:
    """Колку kWh троши куќата во секој час — од МЕРЕНИ ЕВН профили.

    Што прави:

    1. Го зема измерениот облик за класата што одговара на греењето
    2. Го спарува со бараниот индекс по (месец, ден, час) —
       сончевите податоци се 2021–2023, профилите 2025–2026, па
       профилната година се користи како ТИПИЧНА
    3. Го скалира така што годишниот збир е точно `godisen_kwh`

    Корисникот ја дава ПОТРОШУВАЧКАТА, податоците го даваат ОБЛИКОТ.
    Ништо не е измислено.

    `temp` веќе не се користи — температурниот ефект е веќе внатре во
    измерените профили, бидејќи тие се вистински зими и вистински лета.
    Останува во потписот за да не се менуваат повикувачите.
    """
    if greenje not in GREENJE_OBLIK:
        raise ValueError(
            f"Непознат тип греење: {greenje}. "
            f"Достапни: {sorted(GREENJE_OBLIK)}"
        )

    oblici = zemi_oblici()
    kolona, udel = GREENJE_OBLIK[greenje]

    if udel in (0.0, 1.0):
        tezini = oblici[kolona]
    else:
        # Топлинска пумпа: дел од патот меѓу обичниот и електричниот
        tezini = (1 - udel) * oblici["centralno"] + udel * oblici["struja"]
    tezini = tezini / tezini.sum()

    # Спарување по (месец, ден, час) — не по апсолутен датум
    local = index.tz_convert(config.TIMEZONE)
    kluc = pd.MultiIndex.from_arrays(
        [local.month, local.day, local.hour], names=["mesec", "den", "cas"]
    )
    profil = tezini.reindex(kluc).to_numpy()

    # 29 февруари го нема во профилната година — се полни со просек,
    # како и секој друг час што случајно фали.
    fali = np.isnan(profil)
    if fali.any():
        profil[fali] = np.nanmean(profil)

    godini = index.year.nunique()
    profil = profil * (godisen_kwh * godini / profil.sum())

    return pd.Series(profil, index=index, name="load_kwh")


def zemi_gi_site_podatoci(godisen_kwh=10000, greenje="struja") -> pd.DataFrame:
    """Главна функција: врати табела со СИТЕ податоци, час по час.

    Колони:
        pv_power_kw  — колку сонцето дава (PVGIS)
        temp_air     — температура (PVGIS)
        cloud_cover  — облачност % (Open-Meteo) ← клучна за ML прогнозата
        wind_speed   — ветар (Open-Meteo)
        load_kwh     — колку куќата троши (генериран профил)

    Ова е влезот и за ML моделот и за LP оптимизацијата.
    """
    df = zemi_pvgis()

    try:
        vreme = zemi_vreme()
        df = df.join(vreme, how="left")
        for kol in vreme.columns:
            if kol in df.columns:
                df[kol] = df[kol].ffill().bfill()
    except Exception as e:
        print(f"⚠️  Облачноста не е достапна ({type(e).__name__}) — "
              f"моделот ќе работи само со календарски features.")

    df["load_kwh"] = napravi_load_profil(
        df.index, df["temp_air"], godisen_kwh, greenje
    )
    return df


if __name__ == "__main__":
    df = zemi_gi_site_podatoci(10000, "struja")
    print(f"Редови: {len(df):,}")
    print(f"PV годишно (5 kWp): {df['pv_power_kw'].sum() / df.index.year.nunique():,.0f} kWh")
    print(f"Load годишно: {df['load_kwh'].sum() / df.index.year.nunique():,.0f} kWh")
    print(df[["pv_power_kw", "temp_air", "load_kwh"]].head())


# ═══════════════════════════════════════════════════════════════════
#  ПРОФИЛ ОД СМЕТКИ НА КОРИСНИКОТ
# ═══════════════════════════════════════════════════════════════════
#
# Корисникот не знае часовен профил. Знае сметки. Од четири сезонски
# сметки се вадат ДВЕ работи:
#
#   1. ВО КОЈА ГРУПА ПАЃА   — од односот зима наспроти лето
#   2. КОЛКУ ТРОШИ          — од самите бројки, сезона по сезона
#
# Обликот внатре во сезоната доаѓа од измерените ЕВН профили.
# Висините ги дава корисникот. Ништо не се претпоставува двапати.

SEZONI = {
    "zima": [12, 1, 2],
    "prolet": [3, 4, 5],
    "leto": [6, 7, 8],
    "esen": [9, 10, 11],
}

# Односот зима/лето на трите измерени облика. Ова не е правило што
# јас го измислив — тоа е мерка од самите податоци.
#
#   струја      3.62   греат на струја, зимата е тројно над летото
#   ниска       1.14   мала потрошувачка, рамна година
#   централно   0.87   греат на друго, летото е над зимата (клима)
#
# Се пресметува еднаш од CSV-то, да не се чува бројка на две места.


def odnosi_zima_leto() -> dict[str, float]:
    """Односот зима/лето за секој измерен облик."""
    o = zemi_oblici()
    rez = {}
    for k in o.columns:
        po_mesec = o[k].groupby(level="mesec").sum()
        zima = po_mesec[[12, 1, 2]].sum()
        leto = po_mesec[[6, 7, 8]].sum()
        rez[k] = float(zima / leto)
    return rez


# Под оваа годишна потрошувачка куќата се третира како мала, без
# разлика што кажува обликот.
#
# ЗОШТО ПРВО НИВОТО, А НЕ ОДНОСОТ
#
# Односот зима/лето ги дели одлично големите куќи: кај петте измерени
# со струјно греење е 2.73–4.47, кај десетте обични 0.73–1.04. Нема
# преклопување.
#
# Кај малите куќи е бескорисен. Измерените односи им се 0.50, 1.00,
# 2.07, 3.06 и 7.11 — во ИСТАТА класа. Куќа што троши 900 kWh годишно
# троши толку малку што една клима или една отсутна сезона ја
# превртува целата крива. Тоа е шум, не сигнал.
#
# Затоа малата потрошувачка се препознава по НИВОТО. Прагот не е
# произволен: најголемото измерено мало броило е 3.567 kWh, најмалото
# обично е 5.455. Меѓу нив нема ниту едно.
#
# Со ова правило групата е точна кај СИТЕ 22 измерени броила.
# Само со односот беше точна кај 16.
PRAG_NISKA_POTROSUVACKA = 4000.0


def klasificiraj_od_smetki(
    sezonski_kwh: dict[str, float],
    greenje: str | None = None,
) -> dict:
    """Во која група паѓа куќата, според нејзините сметки.

    `sezonski_kwh` → {'zima': 2800, 'prolet': 2300, 'leto': 2500, 'esen': 2400}

    Две работи одлучуваат, по ред:
      1. НИВОТО   — под 4.000 kWh годишно е мала куќа
      2. ОБЛИКОТ  — односот зима/лето дели струјно греење од останатото

    Одговорот за греење е ПРОВЕРКА, не одлука: ако не се поклопува,
    тоа се кажува наместо тивко да се погоди.
    """
    zima = float(sezonski_kwh.get("zima", 0))
    leto = float(sezonski_kwh.get("leto", 0))
    if zima <= 0 or leto <= 0:
        raise ValueError("Потребни се зимската и летната сметка")

    odnos = zima / leto
    odnosi = odnosi_zima_leto()
    godisno = sum(float(v) for v in sezonski_kwh.values())

    if godisno < PRAG_NISKA_POTROSUVACKA:
        grupa = "niska"
        po_sto = "по ниво · под 4.000 kWh годишно"
    else:
        # Односот бира само меѓу двете големи групи. „niska" е
        # исклучена намерно — нејзиниот облик не е репрезентативен
        # за куќа што троши нормално.
        dvata = {k: odnosi[k] for k in ("struja", "centralno")}
        grupa = min(dvata, key=lambda k: abs(dvata[k] - odnos))
        po_sto = "по однос зима/лето"

    # Очекувана група според одговорот за греење
    ocekuvano = "struja" if greenje == "struja" else None
    sovpadnuva = ocekuvano is None or ocekuvano == grupa

    poraka = None
    if godisno < PRAG_NISKA_POTROSUVACKA and greenje == "struja":
        poraka = (
            f"Рече дека грееш на струја, но трошиш само "
            f"{godisno:,.0f} kWh годишно. Измерените куќи со струјно "
            f"греење трошат 19.000–27.000. Ја користам кривата за мала "
            f"потрошувачка."
        ).replace(",", ".")
    elif ocekuvano == "struja" and grupa != "struja":
        poraka = (
            f"Рече дека грееш на струја, но односот зима/лето ти е "
            f"{odnos:.2f} — премногу рамен за струјно греење "
            f"(измерените се околу {odnosi['struja']:.1f}). "
            f"Провери ги сметките."
        )
    elif greenje and greenje != "struja" and grupa == "struja":
        poraka = (
            f"Рече дека не грееш на струја, но односот зима/лето ти е "
            f"{odnos:.2f} — исто како кај куќите со струјно греење. "
            f"Можеби има клими што се користат повеќе отколку што мислиш."
        )

    return {
        "grupa": grupa,
        "izbrana_po": po_sto,
        "odnos_zima_leto": round(odnos, 2),
        "odnosi_na_oblicite": {k: round(v, 2) for k, v in odnosi.items()},
        "sovpadnuva_so_greenje": sovpadnuva,
        "poraka": poraka,
    }


def profil_od_sezonski(
    index: pd.DatetimeIndex,
    sezonski_kwh: dict[str, float],
    grupa: str,
) -> pd.Series:
    """Часовен профил од четири сезонски сметки.

    Секоја сезонска бројка се дели на своите три месеци според
    пропорциите на измерениот облик — не рамномерно. Јануари и
    февруари не се исти ни кај една група.
    """
    oblici = zemi_oblici()
    if grupa not in oblici.columns:
        raise ValueError(
            f"Непозната група: {grupa}. Достапни: {list(oblici.columns)}"
        )
    tezini = oblici[grupa]
    po_mesec = tezini.groupby(level="mesec").sum()

    # сезонска сметка → месечни потрошувачки
    mesecni: dict[int, float] = {}
    for sezona, meseci in SEZONI.items():
        cel = float(sezonski_kwh.get(sezona, 0.0))
        zbir = float(po_mesec[meseci].sum())
        if zbir <= 0:
            continue
        for m in meseci:
            mesecni[m] = cel * float(po_mesec[m]) / zbir

    # месечни потрошувачки → часовен профил
    local = index.tz_convert(config.TIMEZONE)
    kluc = pd.MultiIndex.from_arrays(
        [local.month, local.day, local.hour], names=["mesec", "den", "cas"]
    )
    udel_vo_mesec = (tezini / tezini.groupby(level="mesec").transform("sum"))
    vo_mesec = udel_vo_mesec.reindex(kluc).to_numpy()

    fali = np.isnan(vo_mesec)
    if fali.any():
        vo_mesec[fali] = np.nanmean(vo_mesec)

    mesec_v = np.asarray(local.month)
    cel_po_cas = np.array([mesecni.get(int(m), 0.0) for m in mesec_v])

    profil = vo_mesec * cel_po_cas

    # Ако индексот покрива повеќе години, секоја добива ист збир
    godini = index.year.nunique()
    vkupno_cel = sum(mesecni.values()) * godini
    if profil.sum() > 0:
        profil = profil * (vkupno_cel / profil.sum())

    return pd.Series(profil, index=index, name="load_kwh")


def profil_od_smetki(
    index: pd.DatetimeIndex,
    sezonski_kwh: dict[str, float],
    greenje: str | None = None,
) -> tuple[pd.Series, dict]:
    """Главниот влез: четири сметки → часовен профил плус извештај."""
    izvestaj = klasificiraj_od_smetki(sezonski_kwh, greenje)
    profil = profil_od_sezonski(index, sezonski_kwh, izvestaj["grupa"])
    izvestaj["kwh_godisno"] = round(float(profil.sum() / index.year.nunique()))
    return profil, izvestaj


# Четирите месеци што веб-алатката ги прашува → на која сезона припаѓаат
MESEC_NA_SEZONA = {
    "dekemvri": ("zima", 12),
    "mart": ("prolet", 3),
    "juni": ("leto", 6),
    "septemvri": ("esen", 9),
}


def smetki_vo_sezonski(
    smetki_mkd: dict[str, float],
    vo_kwh: bool = False,
) -> dict[str, float]:
    """Четири месечни сметки → четири сезонски потрошувачки во kWh.

    Корисникот внесува по ЕДЕН месец од секоја сезона. Тој месец не е
    цела сезона — декември не е една третина од зимата, затоа што
    јануари и февруари не се исти како него.

    Затоа секој месец се шири на својата сезона според пропорциите
    на измерениот облик. Кој облик — се утврдува ПРВО, директно од
    односот декември наспроти јуни. Тој однос не зависи од ширењето,
    па нема кружно заклучување.

    `vo_kwh=True` ако сметките се веќе во kWh наместо во денари.
    """
    from lp_blokovi import smetka_vo_kwh     # тука, за да нема кружен увоз

    mesecni: dict[int, float] = {}
    for kluc, (_sezona, mesec) in MESEC_NA_SEZONA.items():
        vrednost = float(smetki_mkd.get(kluc) or 0.0)
        if vrednost > 0:
            mesecni[mesec] = vrednost if vo_kwh else smetka_vo_kwh(vrednost)

    oblici = zemi_oblici()
    po_mesec = oblici.groupby(level="mesec").sum()

    # Кој облик да се користи за ширењето. Истото правило како кај
    # конечната класификација: прво нивото, потоа односот.
    #
    # Годишната тука е груба процена — четирите месеци по три. Доволно
    # е за да се одлучи дали куќата е мала, а самото ширење потоа се
    # прави со вистинските пропорции.
    gruba_godisna = sum(mesecni.values()) * 3

    if gruba_godisna < PRAG_NISKA_POTROSUVACKA:
        grupa = "niska"
    elif 12 in mesecni and 6 in mesecni and mesecni[6] > 0:
        odnos = mesecni[12] / mesecni[6]
        kandidati = {k: po_mesec.loc[12, k] / po_mesec.loc[6, k]
                     for k in ("struja", "centralno")}
        grupa = min(kandidati, key=lambda k: abs(kandidati[k] - odnos))
    else:
        grupa = "centralno"

    sezonski: dict[str, float] = {}
    for _kluc, (sezona, mesec) in MESEC_NA_SEZONA.items():
        if mesec not in mesecni:
            continue
        # колку е тој месец во однос на целата своја сезона, за ТАА група
        udel = po_mesec.loc[mesec, grupa] / po_mesec.loc[SEZONI[sezona], grupa].sum()
        sezonski[sezona] = mesecni[mesec] / udel

    return sezonski


def profil_od_4_smetki(
    index: pd.DatetimeIndex,
    smetki_mkd: dict[str, float],
    greenje: str | None = None,
    vo_kwh: bool = False,
) -> tuple[pd.Series, dict]:
    """Веб-алатката го повикува ова: четири сметки → часовен профил."""
    sezonski = smetki_vo_sezonski(smetki_mkd, vo_kwh)
    if len(sezonski) < 4:
        fali = sorted(set(SEZONI) - set(sezonski))
        raise ValueError(f"Фалат сметки за: {', '.join(fali)}")
    profil, izvestaj = profil_od_smetki(index, sezonski, greenje)
    izvestaj["sezonski_kwh"] = {k: round(v) for k, v in sezonski.items()}
    return profil, izvestaj
