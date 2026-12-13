"""Колку трае една пресметка. Пушти го ПРЕД да чекаш на алатката.

    python merka.py
"""
from __future__ import annotations

import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

import config
import lp_blokovi
import podatoci

try:
    import pulp  # noqa: F401
except ImportError:
    raise SystemExit("PuLP не е инсталиран:  pip install pulp")

SITE = podatoci.zemi_gi_site_podatoci(10000, "struja")
_lok = SITE.index.tz_convert(config.TIMEZONE)
GODINA = int(pd.Series(_lok.year).value_counts().idxmax())
BAZA = SITE[_lok.year == GODINA]
I = BAZA.index

# Најтежок случај: струјно греење, влегува во четвртиот блок
p = podatoci.napravi_load_profil(I, None, 22000, "struja")
pv = BAZA["pv_power_kw"] * (5.0 / config.PV_KWP)

jan = np.asarray(I.tz_convert(config.TIMEZONE).month) == 1
print(f"Најтежок случај · 22.000 kWh, струјно греење, 5 kWp")
print(f"Еден месец · {jan.sum()} часа · {len(config.BATERII_VEB)} батерии\n")

vremina = []
for kap in config.BATERII_VEB:
    t0 = time.perf_counter()
    r = lp_blokovi.optimiziraj_godina(p[jan], pv[jan], kap)
    t = time.perf_counter() - t0
    vremina.append(t)
    print(f"  {kap:>2} kWh → {t:5.2f} сек · трошок {r['trosok_mkd']:>9,.0f} ден")

vkupno = sum(vremina) * 12
print(f"\nЦелото барање: околу {vkupno:.0f} сек ({vkupno/60:.1f} мин)")
print("Во ред е." if vkupno <= 90 else "ПРЕБАВНО — кажи ми ја бројката.")
