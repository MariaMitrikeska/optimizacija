"""Цена на ПВ + батериски систем, компонента по компонента.

Досега цената беше една бројка по капацитет. Сега се гради од
вистински ставки, па инвестицијата може да се разложи и објасни —
а и може да се смени една ставка без да се менуваат сите.

Ценовникот е во `config.py`, секција ЦЕНОВНИК.
Извор: понуда од инсталатер, декември 2026.
"""

from __future__ import annotations

import math

import config


# ───────────────────────────── инвертер ────────────────────────────


def izberi_invertor_po_paneli(kwp: float) -> tuple[int, float]:
    """Инвертер според моќноста на панелите.

        под 8 kWp   →   6 kW
        8 – 15 kWp  →  10 kW
        15 – 20 kWp →  15 kW

    Границите се од `config.INVERTOR_PO_PANELI`.
    """
    for granica, invertor in config.INVERTOR_PO_PANELI:
        if kwp <= granica:
            return invertor, float(config.CENA_INVERTOR_EUR[invertor])
    naj = max(config.CENA_INVERTOR_EUR)
    return naj, float(config.CENA_INVERTOR_EUR[naj])


def izberi_invertor_po_baterija(kapacitet_kwh: float) -> tuple[int, float]:
    """Инвертер кога нема панели — се гледа само полнењето.

    При C-rate 0.5, батерија од 10 kWh полни 5 kW на час.
    """
    kw = float(kapacitet_kwh) * float(config.BATERIJA_C_RATE)
    for g in sorted(config.CENA_INVERTOR_EUR):
        if g >= kw:
            return g, float(config.CENA_INVERTOR_EUR[g])
    naj = max(config.CENA_INVERTOR_EUR)
    return naj, float(config.CENA_INVERTOR_EUR[naj])


def izberi_invertor(kwp: float = 0.0, kapacitet_kwh: float = 0.0) -> tuple[int, float]:
    """Кој инвертер треба за овој систем.

    Ако има панели, тие одлучуваат — така е зададено правилото.
    Ако нема, се гледа колку моќност бара полнењето на батеријата.
    """
    if kwp > 0:
        return izberi_invertor_po_paneli(kwp)
    return izberi_invertor_po_baterija(kapacitet_kwh)


# ───────────────────────────── батерија ─────────────────────────────


def moduli_za_kapacitet(kapacitet_kwh: float) -> list[int]:
    """Од кои модули се составува бараниот капацитет."""
    kap = int(round(kapacitet_kwh))
    if kap in config.BATERII_MODULI:
        return list(config.BATERII_MODULI[kap])
    raise ValueError(
        f"Нема состав за {kap} kWh. Достапни: {sorted(config.BATERII_MODULI)}"
    )


def cena_baterija_eur(kapacitet_kwh: float) -> float:
    """Цена само на батериските модули."""
    return float(sum(config.CENA_BATERIJA_EUR[m]
                     for m in moduli_za_kapacitet(kapacitet_kwh)))


# ───────────────────────────── панели ───────────────────────────────


def broj_paneli(kwp: float) -> int:
    """Колку панели требаат. Се заокружува НАГОРЕ — нема пола панел."""
    return math.ceil(kwp * 1000 / config.PANEL_W) if kwp > 0 else 0


def vistinska_kwp(kwp: float) -> float:
    """Моќноста што навистина се добива по заокружувањето.

    Ако побараш 5 kWp со панели од 590 W, добиваш 9 панели = 5.31 kWp.
    """
    return broj_paneli(kwp) * config.PANEL_W / 1000


# ──────────────────────── целосна пресметка ─────────────────────────


def presmetaj_cena(
    kwp: float = 0.0,
    kapacitet_kwh: float = 0.0,
    krov: str | None = None,
    ima_invertor: bool = False,
) -> dict:
    """Разложена цена на системот, во EUR и во МКД.

    kwp            — барана моќност на панелите (се заокружува нагоре)
    kapacitet_kwh  — батерија, 0 ако нема
    krov           — 'kjeramida' или 'lim'
    ima_invertor   — True ако веќе има хибриден инвертер
    """
    krov = krov or config.KONSTRUKCIJA_PODRAZBIRANA
    if krov not in config.CENA_KONSTRUKCIJA_EUR:
        raise ValueError(f"Непознат тип кров: {krov}")

    n = broj_paneli(kwp)
    kwp_real = vistinska_kwp(kwp)
    stavki: dict[str, float] = {}

    if n > 0:
        stavki[f"Панели · {n} × {config.PANEL_W} W"] = n * config.CENA_PANEL_EUR
        stavki["Конструкција"] = config.CENA_KONSTRUKCIJA_EUR[krov]
        stavki["Монтажни материјали"] = config.CENA_MONTAZNI_MATERIJALI_EUR
        stavki[f"Работна рака · {kwp_real:.2f} kW"] = (
            kwp_real * config.CENA_RABOTA_EUR_PO_KW
        )

    golemina = None
    if not ima_invertor and (n > 0 or kapacitet_kwh > 0):
        golemina, cena = izberi_invertor(kwp_real, kapacitet_kwh)
        stavki[f"Хибриден инвертер {golemina} kW"] = cena

    if kapacitet_kwh > 0:
        moduli = moduli_za_kapacitet(kapacitet_kwh)
        opis = " + ".join(f"{m} kWh" for m in moduli)
        stavki[f"Батерија · {opis}"] = cena_baterija_eur(kapacitet_kwh)

    vkupno = sum(stavki.values())
    kurs = config.MKD_PER_EUR

    return {
        "stavki_eur": {k: round(v, 2) for k, v in stavki.items()},
        "stavki_mkd": {k: round(v * kurs) for k, v in stavki.items()},
        "vkupno_eur": round(vkupno, 2),
        "vkupno_mkd": round(vkupno * kurs),
        "broj_paneli": n,
        "kwp": round(kwp_real, 2),
        "kapacitet_kwh": kapacitet_kwh,
        "invertor_kw": golemina,
    }


def cena_samo_baterija_mkd(
    kapacitet_kwh: float, ima_invertor: bool = True
) -> float:
    """Колку чини да се ДОДАДЕ батерија на постоечки систем.

    Ова е бројката што оди во NPV-то кога корисникот веќе има панели.
    Ако нема хибриден инвертер, мора да се смета и тој — и тоа оној
    што ја покрива моќноста на полнење.
    """
    if kapacitet_kwh <= 0:
        return 0.0
    cena = cena_baterija_eur(kapacitet_kwh)
    if not ima_invertor:
        cena += izberi_invertor(0, kapacitet_kwh)[1]
    return cena * config.MKD_PER_EUR


if __name__ == "__main__":
    print("ИНВЕРТЕРИ")
    for kw, eur in sorted(config.CENA_INVERTOR_EUR.items()):
        print(f"  {kw:>2} kW · {eur:>6,} €")

    print("\nИНВЕРТЕР СПОРЕД ПАНЕЛИТЕ")
    for kwp in (3, 5, 7.9, 8, 10, 12, 15, 16, 20):
        g, c = izberi_invertor_po_paneli(kwp)
        print(f"  {kwp:>4} kWp → {g:>2} kW · {c:,.0f} €")

    print("\nБЕЗ ПАНЕЛИ · според полнењето на батеријата")
    for kap in (5, 10, 16, 20, 32):
        g, c = izberi_invertor_po_baterija(kap)
        print(f"  {kap:>2} kWh ({kap*0.5:>4.1f} kW) → {g:>2} kW · {c:,.0f} €")

    print("\nБАТЕРИИ")
    for kap in sorted(config.BATERII_MODULI):
        if kap == 0:
            continue
        eur = cena_baterija_eur(kap)
        sostav = " + ".join(map(str, moduli_za_kapacitet(kap)))
        print(f"  {kap:>2} kWh · {sostav:>9} · {eur:>6,.0f} € "
              f"({eur / kap:>5.0f} €/kWh)")

    print("\nПРИМЕР · 5 kWp + 10 kWh, керамиден кров")
    r = presmetaj_cena(5, 10, "kjeramida")
    for k, v in r["stavki_eur"].items():
        print(f"  {k:<34} {v:>8,.0f} €")
    print(f"  {'ВКУПНО':<34} {r['vkupno_eur']:>8,.0f} €"
          f"  =  {r['vkupno_mkd']:,.0f} ден")
