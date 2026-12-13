"""Читање на часовен профил што корисникот го качил од ЕВН.

Втората опција во алатката: наместо да одговара на прашања, корисникот
ја качува својата датотека од ЕВН и профилот се користи ДИРЕКТНО —
без ниту една претпоставка за обликот.

Формат на ЕВН датотеката (ист за сите):
    Categories | RegisterDate | Edis Code | Value | Value Unit | Status | Customer
со осум реда метаподатоци над заглавието.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

import config
import podatoci

MIN_CASOVI = 8000        # под ова не е употреблива цела година
CASOVI_VO_GODINA = 8766  # 365.25 × 24


def _godini(red: pd.Series) -> float:
    """Колку години покрива серијата.

    НЕ се брои бројот на различни календарски години: една година од
    јули 2025 до јуни 2026 допира две календарски години, а е една.
    Се брои по должина.
    """
    return max(len(red) / CASOVI_VO_GODINA, 1e-9)


# ───────────────────────────── читање ───────────────────────────────


def procitaj(pat: str | Path) -> pd.Series:
    """Прочитај ја датотеката и врати часовна серија во локално време.

    Ако има повеќе броила, се зема првото.
    """
    s = pd.read_excel(pat, sheet_name=0, skiprows=8)
    s.columns = [str(c).strip() for c in s.columns]

    fali = {"RegisterDate", "Value"} - set(s.columns)
    if fali:
        raise ValueError(
            "Датотеката не е во ЕВН формат — фалат колони: "
            f"{sorted(fali)}. Очекувам Categories, RegisterDate, Value, Customer."
        )

    df = pd.DataFrame({
        "ts": pd.to_datetime(s["RegisterDate"], errors="coerce"),
        "kwh": pd.to_numeric(s["Value"], errors="coerce"),
        "broilo": (s["Customer"].astype(str).str.strip()
                   if "Customer" in s.columns else "—"),
        "klasa": (s["Categories"].astype(str).str.strip()
                  if "Categories" in s.columns else "—"),
    }).dropna(subset=["ts", "kwh"])

    if df.empty:
        raise ValueError("Датотеката нема ниту еден употреблив ред")

    # Се зема ЕДНО броило. Бројот на корисникот сам по себе не е
    # единствен — во референтната датотека „Customer-1" се појавува
    # во сите четири класи и се различни луѓе. Затоа парот
    # (класа, броило) е тоа што идентификува едно мерно место.
    prvo = (df["klasa"].iloc[0], df["broilo"].iloc[0])
    df = df[(df["klasa"] == prvo[0]) & (df["broilo"] == prvo[1])]
    df = df.sort_values("ts")

    red = df.set_index("ts")["kwh"]
    if red.index.tz is None:
        red.index = red.index.tz_localize(
            config.TIMEZONE, ambiguous="NaT", nonexistent="NaT"
        )
    else:
        red.index = red.index.tz_convert(config.TIMEZONE)

    red = red[red.index.notna()]
    red.name = "load_kwh"
    return red


# ─────────────────────── што кажува профилот ────────────────────────
#
# Два показатели ги делат групите, изведени од 34-те референтни броила.
# Одвојувањето е целосно — нема преклопување:
#
#   однос зима/лето     струјно греење  2.73 – 4.47
#                       без електрично  0.73 – 1.04
#
#   рамност на зимски   струјно греење  0.46 – 0.85
#   ден                 без електрично  0.05 – 0.37
#
# „Рамност" е најнискиот час од зимскиот ден поделен со највисокиот.
# Кај струјно греење зимскиот ден е скоро рамна линија — греењето
# работи непрекинато. Кај останатите има длабок ноќен пад.

PRAG_ZIMA_LETO = 1.8
PRAG_RAMNOST = 0.42

# Куќа што веќе има панели: летните пладневни часови паѓаат на НУЛА,
# ноќните не. Кај обичните домаќинства тоа не се случува — во 10-те
# референтни урбани броила нулите напладне се 0%.
PRAG_PLADNEVNI_NULI = 15.0


def opisi(red: pd.Series) -> dict:
    """Што се гледа од качениот профил."""
    m = np.asarray(red.index.month)
    h = np.asarray(red.index.hour)
    v = red.to_numpy(dtype=float)
    vkupno = float(v.sum())

    zima = v[np.isin(m, [12, 1, 2])]
    leto = v[np.isin(m, [6, 7, 8])]
    odnos = float(zima.sum() / max(leto.sum(), 1e-9))

    zimski = red[np.isin(m, [12, 1, 2])]
    po_cas = zimski.groupby(zimski.index.hour).mean()
    ramnost = (
        float(po_cas.min() / po_cas.max())
        if len(po_cas) and po_cas.max() > 0 else 0.0
    )

    letni = np.isin(m, [6, 7, 8])
    pladne = letni & (h >= 10) & (h < 16)
    nokje = letni & (h < 6)
    p_nuli = float((v[pladne] == 0).mean() * 100) if pladne.any() else 0.0
    n_nuli = float((v[nokje] == 0).mean() * 100) if nokje.any() else 0.0
    ima_paneli = p_nuli >= PRAG_PLADNEVNI_NULI and p_nuli > n_nuli * 2

    # Која група е — истата логика како кај сметките
    godisno = vkupno / _godini(red)

    if ima_paneli:
        # Панелите го гасат летото, па односот зима/лето е надуен и не
        # кажува ништо за греењето. Останува само рамноста.
        grupa = "struja" if ramnost >= PRAG_RAMNOST else "centralno"
        sigurnost = "ниска · профилот е нето, има панели"
    elif (odnos >= PRAG_ZIMA_LETO) == (ramnost >= PRAG_RAMNOST):
        grupa = "struja" if odnos >= PRAG_ZIMA_LETO else "centralno"
        sigurnost = "висока"
    else:
        grupa = "struja" if odnos >= PRAG_ZIMA_LETO else "centralno"
        sigurnost = "ниска · двата показатели не се согласни"

    # Ниска потрошувачка се распознава по НИВОТО, без разлика што
    # кажале показателите за обликот. Измерените куќи со струјно
    # греење трошат 19.000–27.000 kWh — куќа со 3.000 не е таква,
    # колку и да ѝ е рамен зимскиот ден.
    if godisno < 4000:
        grupa = "niska"

    return {
        "broilo": "качен профил",
        "casovi": int(len(red)),
        "celosna_godina": bool(len(red) >= MIN_CASOVI),
        "kwh_godisno": round(godisno),
        "odnos_zima_leto": round(odnos, 2),
        "ramnost": round(ramnost, 2),
        "grupa": grupa,
        "sigurnost": sigurnost,
        "ima_paneli": bool(ima_paneli),
        "pladnevni_nuli_pct": round(p_nuli, 1),
        "nokni_nuli_pct": round(n_nuli, 1),
    }


# ──────────────── порамнување со сончевите податоци ─────────────────


def poramni(red: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Пресели го качениот профил врз индексот на сончевите податоци.

    Годините не се исти — PVGIS е 2021–2023, профилите од ЕВН се
    2025–2026 — па спарувањето е по (месец, ден, час). Профилната
    година се користи како ТИПИЧНА.
    """
    kluc_red = pd.MultiIndex.from_arrays(
        [red.index.month, red.index.day, red.index.hour]
    )
    po_kluc = pd.Series(red.to_numpy(), index=kluc_red)
    po_kluc = po_kluc[~po_kluc.index.duplicated()]

    lok = index.tz_convert(config.TIMEZONE)
    kluc = pd.MultiIndex.from_arrays([lok.month, lok.day, lok.hour])

    nov = po_kluc.reindex(kluc).to_numpy(dtype=float)
    fali = np.isnan(nov)
    if fali.any():
        nov[fali] = np.nanmean(nov)

    rez = pd.Series(nov, index=index, name="load_kwh")

    # Збирот по година останува ист како во качениот профил
    cel = float(red.sum()) / _godini(red) * index.year.nunique()
    if rez.sum() > 0:
        rez = rez * (cel / rez.sum())
    return rez


def profil_od_datoteka(
    pat: str | Path, index: pd.DatetimeIndex
) -> tuple[pd.Series, dict]:
    """Главниот влез: качена датотека → часовен профил плус извештај."""
    red = procitaj(pat)
    izvestaj = opisi(red)
    izvestaj["izvor"] = "качен профил од ЕВН"
    return poramni(red, index), izvestaj
