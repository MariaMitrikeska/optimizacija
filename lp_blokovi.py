


"""Оптимизација на батерија со ТОЧНО моделирана прогресивна тарифа.

Разликата од `lp_optimizacija.py`:

    СТАРО  ·  една маргинална цена за сите ВТ часови
              пресметка на 4 сезонски недели × 13
              вишокот се продава по feed-in цена

    НОВО   ·  блоковите се ПРОМЕНЛИВИ во LP-то
              цела календарска година, еден проблем
              вишокот вреди 0 ако нема откуп

══════════════════════════════════════════════════════════════════════

ЗОШТО БЛОКОВИТЕ МОРА ДА СЕ ВО LP-ТО

ЕВН ја наплаќа високата тарифа прогресивно, по месец:

    првите  210 kWh  ×  5.0502
    следните 420     ×  6.3348
    следните 420     ×  8.4573
    сè над 1050      ×  20.8300

Батеријата не продава струја. Таа СПРЕЧУВА КУПУВАЊЕ — и тоа секогаш
од најскапиот блок надолу. Куќа во четвртиот блок штеди по 20.83 за
првите изземени kWh. Куќа што никогаш не го минува првиот блок штеди
по 5.05 и батеријата не ѝ се исплати.

Една просечна цена не може да го изрази тоа.

ЗОШТО НЕ ТРЕБААТ БИНАРНИ ПРОМЕНЛИВИ

Цените растат: 5.05 < 6.33 < 8.46 < 20.83. Значи функцијата на
трошокот е конвексна. LP-то минимизира, па само по себе ќе го полни
најевтиниот блок прво — секое друго решение би било поскапо.

Ако некој блок беше ПОЕВТИН од претходниот, функцијата би била
неконвексна и ќе требаа бинарни променливи. Тука не.

ЗОШТО ЦЕЛА ГОДИНА, А НЕ СЕЗОНСКИ НЕДЕЛИ

Блоковите се МЕСЕЧНИ прагови. Ако сметаш 4 недели и множиш со 13,
не знаеш каде месецот ја минува границата од 630 kWh. Блок-сметката
бара вистински календарски месец.

Големина: 8.760 часа × 6 променливи + 12 месеци × 4 блока
≈ 53.000 променливи. Чист LP без цели броеви — CBC го решава брзо.
"""

from __future__ import annotations

import gc
import time

import numpy as np
import pandas as pd

import config


# ───────────────────── помошни: тарифни блокови ─────────────────────


def granici_na_blokovi() -> list[tuple[float, float]]:
    """Шириná и цена на секој блок, изведени од `config.VT_BLOKOVI`.

    `config.VT_BLOKOVI` ги чува КУМУЛАТИВНИТЕ прагови:
        [(210, 5.05), (630, 6.33), (1050, 8.46), (None, 20.83)]

    Тука ги претвораме во ШИРИНИ, затоа што LP-то бара горна граница
    за секоја променлива одделно:
        [(210, 5.05), (420, 6.33), (420, 8.46), (inf, 20.83)]
    """
    sirini = []
    prethoden = 0.0
    for granica, cena in config.VT_BLOKOVI:
        if granica is None:
            sirini.append((float("inf"), float(cena)))
        else:
            sirini.append((float(granica) - prethoden, float(cena)))
            prethoden = float(granica)
    return sirini


def smetka_po_blokovi(mesecen_vt_kwh: float) -> float:
    """Колку чини дадена месечна ВТ потрошувачка, блок по блок.

    Ова е истото што LP-то го прави автоматски. Тука е напишано
    директно, за да може резултатот од LP-то да се провери.
    """
    ostatok = float(mesecen_vt_kwh)
    cena = 0.0
    for sirina, c in granici_na_blokovi():
        if ostatok <= 0:
            break
        vo_blok = min(ostatok, sirina)
        cena += vo_blok * c
        ostatok -= vo_blok
    return cena


def kluc_na_mesec(index: pd.DatetimeIndex) -> np.ndarray:
    """Кој пресметковен месец е секој час: година × 100 + месец.

    ВАЖНО ЗОШТО НЕ Е САМО МЕСЕЦОТ

    Блоковите на ЕВН се МЕСЕЧНИ прагови — 210 kWh важи за еден
    јануари, не за сите јануари заедно. Ако индексот покрива четири
    години и групирањето е само по месец, четирите јануари влегуваат
    во ИСТА група и добиваат еден заеднички праг од 210 kWh.

    Резултатот би бил сметка четири пати преценета во скапите блокови.
    """
    lok = index.tz_convert(config.TIMEZONE)
    return np.asarray(lok.year) * 100 + np.asarray(lok.month)


def smetka_vo_kwh(mesecna_smetka: float) -> float:
    """Од месечна сметка во денари → месечни kWh.

    Во една насока е лесно: од kWh се пресметува сметката по блокови.
    Наназад НЕМА формула — не знаеш во кој блок си додека не знаеш
    колку kWh се, а не знаеш колку kWh се додека не знаеш блокот.

    Затоа се бара со БИСЕКЦИЈА: се проба вредност, се пресметува што
    би чинела, и се полови растојанието. По шеесет чекори разликата
    е занемарлива.

    Поделбата ВТ/НТ е `config.VT_UDEL`. Тоа е претпоставка — кај
    измерените броила вистинскиот удел е 43–79%, а кај куќите со
    струјно греење систематски под просекот, затоа што греат ноќе.
    """
    def kolku_cini(m_kwh: float) -> float:
        vt_del = m_kwh * config.VT_UDEL
        nt_del = m_kwh * (1 - config.VT_UDEL)
        cena, ostatok = 0.0, vt_del
        for sirina, c in granici_na_blokovi():
            if ostatok <= 0:
                break
            vo = min(ostatok, sirina)
            cena += vo * c
            ostatok -= vo
        return cena + nt_del * config.NT_CENA + m_kwh * config.MREZARINA

    lo, hi = 10.0, 10000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if kolku_cini(mid) < mesecna_smetka:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def e_visoka_tarifa(index: pd.DatetimeIndex) -> np.ndarray:
    """Кои часови се висока тарифа.

    ПРЕТПОСТАВКА: ВТ = понеделник–сабота, 07:00–22:00 локално време.
    Сè останато е ниска тарифа.

    Ова мора да се потврди наспроти важечкиот тарифен систем на ЕВН
    пред да влезе во труд.
    """
    lok = index.tz_convert(config.TIMEZONE)
    den = np.asarray(lok.dayofweek)
    cas = np.asarray(lok.hour)
    return (
        np.isin(den, config.VT_DENOVI)
        & (cas >= config.VT_OD_CAS)
        & (cas < config.VT_DO_CAS)
    )


# ───────────────────────────── LP моделот ───────────────────────────


def optimiziraj_godina(
    load: pd.Series,
    pv: pd.Series,
    kapacitet_kwh: float,
    cena_izvoz: float | None = None,
    dozvoli_polnenje_od_mreza: bool | None = None,
    verbose: bool = False,
) -> dict:
    """Најевтин распоред на батеријата за цела година.

    load, pv   — часовни серии со ист tz-aware индекс (kWh по час)
    kapacitet  — капацитет на батеријата во kWh (0 = без батерија)
    cena_izvoz — колку вреди испорачаната струја. Ако нема откуп → 0.

    Враќа речник со вкупниот трошок, разложен по компоненти.
    """
    import pulp  # внатре, за да се вчита модулот и без PuLP

    if cena_izvoz is None:
        cena_izvoz = float(getattr(config, "FEED_IN", 0.0))
    if dozvoli_polnenje_od_mreza is None:
        dozvoli_polnenje_od_mreza = bool(config.DOZVOLI_POLNENJE_OD_MREZA)

    idx = load.index
    if not idx.equals(pv.index):
        raise ValueError("load и pv мора да имаат идентичен индекс")

    T = len(idx)
    vt = e_visoka_tarifa(idx)
    mesec = kluc_na_mesec(idx)
    meseci = sorted(set(mesec.tolist()))
    blokovi = granici_na_blokovi()

    load_v = load.to_numpy(dtype=float)
    pv_v = pv.to_numpy(dtype=float)

    # ── параметри на батеријата ──
    C = float(kapacitet_kwh)
    eta = float(config.BATERIJA_EFIKASNOST)       # кружна ефикасност
    eta_pat = np.sqrt(eta)                         # по насока
    soc_min = C * float(config.BATERIJA_MIN_SOC)
    max_moc = C * float(config.BATERIJA_C_RATE)    # kWh по час

    prob = pulp.LpProblem("baterija_blokovi", pulp.LpMinimize)

    # ── променливи ──
    # Увозот е поделен на ВТ и НТ, затоа што само ВТ оди низ блокови.
    gv = [pulp.LpVariable(f"gv{t}", lowBound=0) if vt[t] else 0 for t in range(T)]
    gn = [pulp.LpVariable(f"gn{t}", lowBound=0) if not vt[t] else 0 for t in range(T)]

    # Извозот е променлива САМО ако вреди нешто. Кога вишокот е безвреден
    # (што е случајот), LP-то нема причина да увезе повеќе отколку што
    # треба, па билансот може да биде неравенство и s[t] целосно отпаѓа.
    # Тоа се 8.760 променливи помалку годишно — една третина од моделот.
    izvoz_vredi = float(cena_izvoz) > 0
    s = (
        [pulp.LpVariable(f"s{t}", lowBound=0) for t in range(T)]
        if izvoz_vredi else None
    )

    if C > 0:
        ch = [pulp.LpVariable(f"ch{t}", lowBound=0, upBound=max_moc) for t in range(T)]
        dis = [pulp.LpVariable(f"di{t}", lowBound=0, upBound=max_moc) for t in range(T)]
        soc = [pulp.LpVariable(f"so{t}", lowBound=soc_min, upBound=C) for t in range(T + 1)]
    else:
        ch = dis = [0] * T
        soc = [0] * (T + 1)

    # q[m][b] — колку ВТ kWh на месецот m паѓаат во блокот b
    q = {
        (m, b): pulp.LpVariable(
            f"q{m}_{b}", lowBound=0,
            upBound=(None if np.isinf(sirina) else sirina),
        )
        for m in meseci
        for b, (sirina, _) in enumerate(blokovi)
    }

    # ── ограничување 1: енергетски биланс, секој час ──
    # Што влегува мора да го покрие тоа што излегува.
    #
    # Со извоз: равенство, вишокот оди во s[t].
    # Без извоз: неравенство — вишокот едноставно исчезнува, а LP-то
    # нема да увезе ниту еден kWh повеќе од потребното затоа што
    # секој увезен kWh чини пари.
    #
    # Имињата на ограничувањата се изоставени намерно: при 8.760 часа
    # градењето на имињата троши повеќе од самото решавање.
    if izvoz_vredi:
        for t in range(T):
            prob += (pv_v[t] + dis[t] + gv[t] + gn[t]
                     == load_v[t] + ch[t] + s[t])
    else:
        for t in range(T):
            prob += (pv_v[t] + dis[t] + gv[t] + gn[t]
                     >= load_v[t] + ch[t])

    # ── ограничување 2: динамика на батеријата ──
    if C > 0:
        # Почнуваме полупразни и завршуваме исто. Инаку LP-то би ја
        # испразнило целата батерија на крајот и би прикажало лажна заштеда.
        pocetok = max(soc_min, 0.5 * C)
        prob += soc[0] == pocetok
        prob += soc[T] == pocetok

        for t in range(T):
            # Влегува помалку отколку што се троши, излегува помалку
            # отколку што има внатре — загубите се делат на двете страни.
            prob += (soc[t + 1]
                     == soc[t] + eta_pat * ch[t] - dis[t] / eta_pat)

        # Полнење од мрежа бара хибриден инвертер. Ако го нема,
        # батеријата смее да се полни само од панелите.
        if not dozvoli_polnenje_od_mreza:
            for t in range(T):
                prob += ch[t] <= pv_v[t]

    # ── ограничување 3: разложување на ВТ по блокови ──
    for m in meseci:
        casovi = [t for t in range(T) if vt[t] and mesec[t] == m]
        prob += (
            pulp.lpSum(gv[t] for t in casovi)
            == pulp.lpSum(q[(m, b)] for b in range(len(blokovi)))
        )

    # ── целта ──
    vt_trosok = pulp.lpSum(
        q[(m, b)] * cena for m in meseci for b, (_, cena) in enumerate(blokovi)
    )
    nt_trosok = pulp.lpSum(gn[t] for t in range(T) if not vt[t]) * config.NT_CENA
    # Мрежарината се плаќа на СЕКОЈ преземен kWh, во двете тарифи.
    mrezarina = pulp.lpSum(
        (gv[t] if vt[t] else gn[t]) for t in range(T)
    ) * config.MREZARINA
    prihod = pulp.lpSum(s) * float(cena_izvoz) if izvoz_vredi else 0

    prob += vt_trosok + nt_trosok + mrezarina - prihod

    # threads=1 намерно: CBC со повеќе нишки отвора процеси и семафори
    # што остануваат зад себе кога решаваме стотина мали проблеми по ред.
    pocna = time.perf_counter()
    prob.solve(pulp.PULP_CBC_CMD(msg=1 if verbose else 0, threads=1))
    trael = time.perf_counter() - pocna

    if pulp.LpStatus[prob.status] != "Optimal":
        raise RuntimeError(f"LP не најде решение: {pulp.LpStatus[prob.status]}")

    V = pulp.value

    def val(x):
        return 0.0 if x == 0 else float(V(x) or 0.0)

    gv_v = np.array([val(gv[t]) for t in range(T)])
    gn_v = np.array([val(gn[t]) for t in range(T)])

    if izvoz_vredi:
        s_v = np.array([val(s[t]) for t in range(T)])
    else:
        # Извозот не беше променлива — го сметаме од билансот.
        ch_v = np.array([val(ch[t]) for t in range(T)])
        dis_v = np.array([val(dis[t]) for t in range(T)])
        s_v = np.maximum(
            pv_v + dis_v + gv_v + gn_v - load_v - ch_v, 0.0
        )

    po_blokovi = {
        m: [round(val(q[(m, b)]), 4) for b in range(len(blokovi))] for m in meseci
    }

    pv_vkupno = float(pv_v.sum())
    samoisk = (pv_vkupno - s_v.sum()) / pv_vkupno * 100 if pv_vkupno > 0 else 0.0

    rezultat = {
        "trosok_mkd": round(float(V(prob.objective)), 2),
        "vt_mkd": round(float(V(vt_trosok)), 2),
        "nt_mkd": round(float(V(nt_trosok)), 2),
        "mrezarina_mkd": round(float(V(mrezarina)), 2),
        "prihod_mkd": round(float(V(prihod)) if izvoz_vredi else 0.0, 2),
        "uvoz_vt_kwh": round(gv_v.sum(), 1),
        "uvoz_nt_kwh": round(gn_v.sum(), 1),
        "izvoz_kwh": round(s_v.sum(), 1),
        "samopotrosuvacka_pct": round(samoisk, 1),
        "po_blokovi": po_blokovi,
        "kapacitet_kwh": C,
        "sekundi": round(trael, 2),
    }

    # Без ова меморијата расте со секој решен проблем. Кога алатката
    # решава стотина проблеми по ред, тоа е разликата меѓу да работи
    # и серверот да биде убиен.
    del prob, gv, gn, s, ch, dis, soc, q
    gc.collect()

    return rezultat


# ─────────────────────── проверка на резултатот ─────────────────────


def proveri(
    rezultat: dict,
    tol_kwh: float = 1.0,
    tol_mkd: float = 50.0,
) -> list[str]:
    """Провери дали LP-то го направи тоа што мислиме дека го направило.

    Два теста:
      1. LP-то навистина ги полни поевтините блокови прво
      2. ВТ трошокот се поклопува со рачна пресметка по блокови

    Двете толеранции се различни намерно. Распределбата по блокови се
    враќа заокружена, па преку дванаесет месеци заокружувањето се собира.
    При 20.83 ден/kWh во четвртиот блок, половина киловат-час е веќе
    десет денари — затоа паричната толеранција мора да биде поголема.
    """
    greski = []
    blokovi = granici_na_blokovi()

    rachno = 0.0
    for m, q in rezultat["po_blokovi"].items():
        rachno += smetka_po_blokovi(sum(q))

        # поевтиниот блок мора да е полн пред да почне поскапиот
        for b in range(len(q) - 1):
            sirina = blokovi[b][0]
            if q[b + 1] > tol_kwh and q[b] < sirina - tol_kwh:
                greski.append(
                    f"месец {m}: блок {b + 2} се користи ({q[b + 1]:.0f} kWh) "
                    f"а блок {b + 1} не е полн ({q[b]:.0f} од {sirina:.0f})"
                )

    razlika = abs(rachno - rezultat["vt_mkd"])
    if razlika > tol_mkd:
        greski.append(
            f"ВТ трошокот не се поклопува: LP {rezultat['vt_mkd']:.2f} "
            f"наспроти рачно {rachno:.2f} · разлика {razlika:.2f} ден"
        )

    return greski


if __name__ == "__main__":
    print("Блокови (ширина, цена):")
    for i, (sirina, cena) in enumerate(granici_na_blokovi(), 1):
        s = "∞" if np.isinf(sirina) else f"{sirina:.0f}"
        print(f"  блок {i}: {s:>5} kWh × {cena:.4f} ден")

    print("\nМесечна ВТ сметка по блокови:")
    for kwh in (150, 210, 400, 630, 800, 1050, 1300):
        print(f"  {kwh:>5} kWh → {smetka_po_blokovi(kwh):>10,.0f} ден "
              f"(просечно {smetka_po_blokovi(kwh)/kwh:.2f}/kWh)")


# ═════════════ решавање месец по месец (брзо, за алатката) ═════════


def optimiziraj_po_meseci(
    load: pd.Series,
    pv: pd.Series,
    kapacitet_kwh: float,
    cena_izvoz: float | None = None,
    dozvoli_polnenje_od_mreza: bool | None = None,
) -> dict:
    """Истиот модел, решен како 12 месечни проблеми наместо еден годишен.

    ЗОШТО СМЕЕ ДА СЕ РАЗДЕЛИ

    Блоковите се МЕСЕЧНИ. Тарифата на јануари не зависи од februari.
    Единственото што ги врзува месеците е состојбата на батеријата
    на преминот — а батеријата се циклира ДНЕВНО, не сезонски.

    Затоа ѝ фиксираме 50% полнота на почетокот и крајот на секој месец.
    Тоа е приближување, но го погодува само еден час од 730.

    ЗОШТО ВРЕДИ

    Еден годишен LP има ~53.000 променливи. Дванаесет месечни имаат
    по ~4.400 — се решаваат неспоредливо побрзо, што ја прави алатката
    употреблива во веб.

    За труд, користи ја `optimiziraj_godina` — таму приближувањето
    не е потребно.
    """
    meseci_lok = kluc_na_mesec(load.index)
    vkupno: dict[str, float] = {}
    po_blokovi: dict[int, list[float]] = {}

    for m in sorted(set(meseci_lok.tolist())):
        maska = meseci_lok == m
        r = optimiziraj_godina(
            load[maska], pv[maska], kapacitet_kwh,
            cena_izvoz, dozvoli_polnenje_od_mreza,
        )
        po_blokovi.update(r["po_blokovi"])
        for k, v in r.items():
            if isinstance(v, (int, float)) and k != "kapacitet_kwh":
                vkupno[k] = vkupno.get(k, 0.0) + float(v)
        gc.collect()

    pv_vkupno = float(pv.sum())
    izvoz = vkupno.get("izvoz_kwh", 0.0)

    vkupno = {k: round(v, 2) for k, v in vkupno.items()}
    vkupno["samopotrosuvacka_pct"] = (
        round((pv_vkupno - izvoz) / pv_vkupno * 100, 1) if pv_vkupno > 0 else 0.0
    )
    vkupno["po_blokovi"] = po_blokovi
    vkupno["kapacitet_kwh"] = float(kapacitet_kwh)
    return vkupno


def bez_baterija(
    load: pd.Series,
    pv: pd.Series,
    cena_izvoz: float | None = None,
) -> dict:
    """Трошок без батерија — пресметан директно, без LP.

    Без батерија нема ниту една одлука да се донесе: вишокот оди во
    мрежа, недостигот се купува. Затоа LP не е потребен, и резултатот
    е точен, не приближен.

    Ова е основата со која се споредува секоја батерија.
    """
    if cena_izvoz is None:
        cena_izvoz = float(getattr(config, "FEED_IN", 0.0))

    idx = load.index
    vt = e_visoka_tarifa(idx)
    mesec = kluc_na_mesec(idx)

    neto = load.to_numpy(dtype=float) - pv.to_numpy(dtype=float)
    uvoz = np.maximum(neto, 0.0)
    izvoz = np.maximum(-neto, 0.0)

    vt_mkd = 0.0
    po_blokovi: dict[int, list[float]] = {}
    blokovi = granici_na_blokovi()

    for m in sorted(set(mesec.tolist())):
        vt_kwh = float(uvoz[(mesec == m) & vt].sum())
        vt_mkd += smetka_po_blokovi(vt_kwh)

        ostatok, delovi = vt_kwh, []
        for sirina, _ in blokovi:
            vo = min(ostatok, sirina)
            delovi.append(round(vo, 2))
            ostatok -= vo
        po_blokovi[m] = delovi

    nt_kwh = float(uvoz[~vt].sum())
    nt_mkd = nt_kwh * config.NT_CENA
    mrezarina = float(uvoz.sum()) * config.MREZARINA
    prihod = float(izvoz.sum()) * float(cena_izvoz)

    pv_vkupno = float(pv.sum())
    return {
        "trosok_mkd": round(vt_mkd + nt_mkd + mrezarina - prihod, 2),
        "vt_mkd": round(vt_mkd, 2),
        "nt_mkd": round(nt_mkd, 2),
        "mrezarina_mkd": round(mrezarina, 2),
        "prihod_mkd": round(prihod, 2),
        "uvoz_vt_kwh": round(float(uvoz[vt].sum()), 1),
        "uvoz_nt_kwh": round(nt_kwh, 1),
        "izvoz_kwh": round(float(izvoz.sum()), 1),
        "samopotrosuvacka_pct": (
            round((pv_vkupno - izvoz.sum()) / pv_vkupno * 100, 1)
            if pv_vkupno > 0 else 0.0
        ),
        "po_blokovi": po_blokovi,
        "kapacitet_kwh": 0.0,
    }
