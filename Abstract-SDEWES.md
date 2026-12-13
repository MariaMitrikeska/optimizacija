# Abstract · 2nd AF SDEWES Conference 2027

Submit at **registration.sdewes.org/af2027** · classify as **archival**

---

## Title

Tariff block position, not consumption volume, determines residential
photovoltaic and battery sizing: hourly evidence from metered North
Macedonian households

## Authors

Maria Mitrikeska¹ · [co-authors to be confirmed]

¹ [affiliation]

---

## Abstract

Residential photovoltaic and battery systems in North Macedonia are
sized by rules of thumb, because no metered household load data is
published. This work replaces the guess with measurement and
optimisation.

Three hourly sources are combined, none of them synthetic. The utility
EVN supplied 34 anonymised meter records for July 2025 to June 2026;
22 survive quality screening and yield three normalised reference
profiles for low-consumption, average urban and electrically heated
households. Generation comes from PVGIS, 35.064 hours for Skopje over
2020–2023, with cloud cover by altitude from Open-Meteo.

A household is assigned to a profile from its annual consumption and
its winter-to-summer ratio, measured at 3.62, 1.14 and 0.87 with no
overlap between classes; the rule classifies all 22 meters correctly.
Day-ahead generation is forecast by gradient boosting over 22 features,
every one of them known in advance. An earlier model reaching 96 per
cent improvement was discarded for using measured in-plane irradiance,
from which PVGIS derives production directly; without it the model gives
0.178 kW mean absolute error and R² of 0.873 on a held-out year, 37 per
cent better than persistence, confirmed by five-fold time-series
cross-validation at R² 0.875 ± 0.019.

Dispatch is a linear program solved for every hour of the year. The
progressive tariff blocks enter as decision variables bounded by their
widths; because block prices rise monotonically the cost is convex and
piecewise linear, so the exact bill needs no binary variables. Each
month is solved separately at 2.977 variables. Array and battery sizes
are then swept and ranked by net present value.

Two findings follow. The tariff block a household reaches depends on
when it consumes rather than how much: two households at 10.000 kWh a
year separate, the electrically heated one entering the third block for
589 kWh while the other stays in the second, giving effective costs of
5.97 to 8.16 MKD/kWh. And because surplus generation has no buy-back
price, the economic array is far smaller than the usual rule of matching
annual output to annual demand — 5.3 kWp rather than 11 kWp for a
12.000 kWh electrically heated house, covering 59 per cent of demand,
with larger arrays cutting net present value by up to 75 per cent. Where
no feed-in payment exists, the progressive tariff is itself the storage
incentive.

---

**2.394 characters** — within the required 1.500–2.500.

Copy only the text between the two rules above. Do not include the
title, the authors or these notes.

---

## Before submitting

**1 · Co-authors and affiliation.** Agree these with акад. Коцарев and
г. Дединец first — they cannot be changed easily afterwards.

**2 · No battery payback figures yet.** Every number above is verified
against the code: the tariff, the classification, the forecasting
accuracy and the array optimisation. Payback and net present value for
the battery itself are not reported, because the sweep across all 22
meters has not been run. The text stands without them; one sentence can
be added once it has.

**3 · Permission from EVN** to publish the data, and the criteria by
which the consumer classes were defined. A reviewer will ask the second
question first.

**4 · Peak/off-peak schedule.** The model assumes Monday to Saturday,
07:00–22:00. Confirm against the current EVN tariff system.

---

## What the conference asks for

```
1.500 – 2.500 characters, in English

  Motivation for the paper
  Objectives
  What was done
  How it was done and validated
  Major results
  Conclusions

Be quantitative. Write clearly and in good English.
```

Source: tanzania2027.sdewes.org/call-for-papers
