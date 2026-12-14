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

Across South-East Europe, households are told what size solar and
battery system to buy by people selling it to them. The advice rests on
synthetic load profiles, because metered household data is hard to
obtain at scale, and on a single average electricity price, because the
real tariff is awkward to model. Both shortcuts fail in North Macedonia,
where electricity is billed on a progressive block tariff and surplus
generation has no buy-back price. The result is systematic
mis-recommendation of an investment worth several thousand euros per
household.

This work replaces both shortcuts. The utility EVN released 22
anonymised hourly meter records covering a full year, from which three
measured consumption profiles are derived; a household is matched to one
of them from its own bills. Generation for Skopje comes from PVGIS, and
a gradient boosting model forecasts how much each hour of the following
day will produce, reaching 0.178 kW mean absolute error and R² of 0.873
on a held-out year, 37 per cent better than persistence. An earlier
model scoring 96 per cent improvement was discarded on inspection: it
had been given measured irradiance, from which production is derived
directly.

The progressive tariff is then represented exactly rather than
approximated. Its blocks enter the optimisation as decision variables
bounded by their widths; because block prices rise monotonically the
cost function is convex and piecewise linear, so the true bill is
recovered without a single binary variable, and the whole year solves in
seconds. Array and battery sizes are swept against it and ranked by net
present value.

Two findings overturn standard practice. Viability is set by the tariff
block a household reaches, not by how much it consumes: two households
with identical annual energy land in different blocks according to when
they use it. And with no export payment, the economically optimal array
is roughly half the size the conventional match-annual-output rule
prescribes, with larger systems destroying net present value rather than
creating it.

The method needs only metered consumption and a published tariff, so it
carries directly to any market with block pricing and weak export
remuneration — which describes much of the region, and much of Africa.
Delivered as an open web tool, it moves a multi-thousand-euro household
decision from sales advice onto evidence.
---

**2.393 characters** — within the required 1.500–2.500.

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
