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

Households in North Macedonia are advised on photovoltaic and battery
sizing by rules of thumb, because no metered load data is published.
Electricity is sold on a four-step progressive block tariff — 5.0502, 6.3348, 8.4573 and 20.83
MKD/kWh above 210, 630 and 1050 kWh of monthly peak-rate use — and
surplus generation has no buy-back price. Storage earns nothing by
exporting; its value is purchase avoided, from the most expensive block
downward. This work measures what that is worth, hour by hour, for real
households.

Three measured sources are combined hourly. The utility EVN supplied 34
anonymised meter records for July 2025 to June 2026; 22 survive quality
screening and yield three normalised reference profiles. Generation comes
from PVGIS, 35.064 hours for Skopje over 2020–2023, with cloud cover by
altitude from Open-Meteo. No synthetic profile is used.

Day-ahead generation is forecast by gradient boosting over 22 features,
all known in advance: cyclic calendar position, forecast weather and
lagged production. An earlier model reaching 96 per cent improvement was
discarded for using measured in-plane irradiance, from which PVGIS
derives production directly. Without it the model gives 0.178 kW mean
absolute error and R² of 0.873 on a held-out year, 37 per cent better
than persistence, confirmed by five-fold time-series cross-validation at
R² 0.875 ± 0.019.

Household class follows from annual level and the winter-to-summer ratio,
measured at 3.62, 1.14 and 0.87 with no overlap; the rule classifies all
22 meters correctly. Dispatch is a linear program in which the tariff
blocks are decision variables bounded by their widths. Rising block
prices make the cost convex and piecewise linear, so the exact bill needs
no binary variables; each month is solved separately at 2.977 variables.

Two findings follow. The block a household reaches depends on when it
consumes, not how much: two households at 10.000 kWh a year separate, the
electrically heated one entering block three for 589 kWh while the other
stays in block two. Effective cost spans 5.97 to 8.16 MKD/kWh.
And without export payment the economic array size falls far below the
rule of matching annual output to demand — 5.3 kWp rather than 11 kWp for
a 12.000 kWh electrically heated house, covering 59 per cent of demand,
with larger arrays cutting net present value by up to 75 per cent. Where
no feed-in exists, the progressive tariff is itself the storage
incentive.

---

**2.462 characters** — within the required 1.500–2.500.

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
