"""Еднократна скрипта: од ЕВН профилите прави мал CSV со облици.

    python napravi_oblici.py путека/до/LoadProfiles.xlsx

Зошто постои:
    Суровата ЕВН датотека е 9 MB и бара openpyxl и две минути читање.
    Алатката не треба ништо од тоа — ѝ требаат само нормализираните
    облици. Оваа скрипта ги вади еднаш и ги зачувува во
    `data/evn_oblici.csv` (неколку стотини килобајти, обичен CSV).

    Излезот е АГРЕГИРАН — просек од повеќе броила, без поединечни
    податоци. Тоа е и побезбедно од приватносна страна.

Што прави:
    1. Чита (Categories, RegisterDate, Value, Customer)
    2. Отфрла броила без цела година
    3. Отфрла броила со долги низи нули (празни станови, викендици)
    4. Секое броило го дели со СВОЈАТА годишна потрошувачка пред
       просечување — инаку едно големо броило го надгласува остатокот
    5. Зачувува тежини по (месец, ден, час), собрани во 1.0 по класа
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
IZLEZ = ROOT / "data" / "evn_oblici.csv"

# ЕВН ги именува класите вака. Нас ни требаат три.
KLASI = {
    "struja": "Electric heating household",      # клими, подно, печки
    "centralno": "Average urban household",      # топлификација, дрва, гас
    "niska": "Low-income household",             # мала потрошувачка
}
# Prosumer намерно НЕ е тука: тие броила мерат само земено од мрежа,
# не вистинска потрошувачка. Како облик на трошење се бескорисни.

MIN_CASOVI = 8700          # под ова нема цела година
MAKS_NULI_PCT = 40.0       # над ова е празен стан, не домаќинство


def procitaj(pat: Path) -> pd.DataFrame:
    """ЕВН датотеката има 8 реда метаподатоци над заглавието."""
    s = pd.read_excel(pat, sheet_name=0, skiprows=8)
    s.columns = [str(c).strip() for c in s.columns]

    fali = {"Categories", "RegisterDate", "Value", "Customer"} - set(s.columns)
    if fali:
        raise SystemExit(f"Не е во ЕВН формат — фалат колони: {sorted(fali)}")

    df = pd.DataFrame({
        "klasa": s["Categories"].astype(str).str.strip(),
        "broilo": s["Customer"].astype(str).str.strip(),
        "ts": pd.to_datetime(s["RegisterDate"]),
        "kwh": pd.to_numeric(s["Value"], errors="coerce"),
    })
    return df.dropna().sort_values(["klasa", "broilo", "ts"])


def oblik(df: pd.DataFrame, klasa: str) -> pd.Series:
    """Нормализиран годишен облик за една класа."""
    sub = df[df["klasa"] == klasa]
    delovi, fprleni = [], []

    for broilo, g in sub.groupby("broilo"):
        vkupno = g["kwh"].sum()
        if len(g) < MIN_CASOVI:
            # ako nema cela godina otfrli

            fprleni.append(f"{broilo} (само {len(g)} часа)")
            continue
        nuli = (g["kwh"] == 0).mean() * 100
        if nuli > MAKS_NULI_PCT:
            fprleni.append(f"{broilo} ({nuli:.0f}% нули)")
            continue
            # ako ima premnogu nuli otfrli

        if vkupno <= 0:
            continue

        s = g.set_index("ts")["kwh"] / vkupno
        #секој час се дели со годишната потрошувачка на таа иста куќа

        s.index = pd.MultiIndex.from_arrays(
            [s.index.month, s.index.day, s.index.hour],
            names=["mesec", "den", "cas"],
            #Наместо 2025-07-01 01:00 сега етикетата е (7, 1, 1) — месец 7, ден 1, час 1

        )
        delovi.append(s[~s.index.duplicated()])

    if not delovi:
        raise SystemExit(f"Ниту едно употребливо броило за {klasa}")

    print(f"  {klasa:30} {len(delovi)} броила"
          + (f" · отфрлени: {', '.join(fprleni)}" if fprleni else ""))

    o = pd.concat(delovi, axis=1).mean(axis=1)
    #Петте куќи станаа една крива.

    return (o / o.sum()).sort_index()


def main() -> None:
    pat = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if pat is None or not pat.exists():
        raise SystemExit(
            "Употреба:  python napravi_oblici.py путека/до/LoadProfiles.xlsx"
        )

    print(f"Читам {pat.name} …")
    df = procitaj(pat)
    print(f"  {len(df):,} реда · {df['ts'].min().date()} → {df['ts'].max().date()}\n")

    oblici = {ime: oblik(df, klasa) for ime, klasa in KLASI.items()}

    t = pd.DataFrame(oblici).fillna(0.0)
    for k in t.columns:            # по отфрлањето може да не се збира точно
        t[k] = t[k] / t[k].sum()
    t = t.reset_index()

    IZLEZ.parent.mkdir(exist_ok=True)
    t.to_csv(IZLEZ, index=False, float_format="%.8f")

    print(f"\nЗачувано: {IZLEZ.relative_to(ROOT)}  "
          f"({IZLEZ.stat().st_size / 1024:.0f} KB · {len(t):,} реда)")

    print("\nУдел по месец, %:")
    MES = ["Јан", "Фев", "Мар", "Апр", "Мај", "Јун",
           "Јул", "Авг", "Сеп", "Окт", "Ное", "Дек"]
    print(f"{'':11}" + "".join(f"{m:>6}" for m in MES) + "   зима/лето")
    for k in oblici:
        u = t.groupby("mesec")[k].sum() * 100
        zl = (u[12] + u[1] + u[2]) / (u[6] + u[7] + u[8])
        print(f"{k:11}" + "".join(f"{u[m]:6.1f}" for m in range(1, 13))
              + f"{zl:11.2f}")


if __name__ == "__main__":
    main()
