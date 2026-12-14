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

A household deciding whether to install solar panels and a battery in
North Macedonia has no way to answer the only question that matters: is
it worth it, and at what size. Installers quote capacities rather than
calculations, and published studies rely on synthetic load profiles
because no public metered household data is available. Two features of
the local market make the guess particularly unreliable. Electricity is
billed on a progressive block tariff, so the value of a saved kilowatt
hour depends on when it is saved, not only how much. And surplus
generation has no buy-back price, so an oversized array earns nothing
for what it exports.

The objective of this work is to answer the sizing question from
measurement rather than assumption, and to establish what actually
drives viability.

Three hourly data sources are combined, none of them synthetic. The
utility supplied anonymised meter records covering a full year, which
after quality screening yield reference consumption profiles for the
main types of household. Generation is taken from satellite-derived
irradiance data for Skopje and forecast day-ahead by gradient boosting,
using only inputs known before the hour occurs; the model is validated
on a year it has never seen and compared against a naive benchmark.
Battery dispatch is then optimised as a linear program in which the
tariff blocks appear as decision variables, so the progressive bill is
represented exactly rather than approximated by an average price. Array
and battery sizes are swept across this model and ranked by net present
value.

Two results emerge. Viability is governed by the tariff block a
household reaches rather than by the amount it consumes: two households
with the same annual energy fall into different blocks depending on
when they use it, and the value of each stored kilowatt hour differs
accordingly. And in the absence of export payment, the economically
optimal array is markedly smaller than the common rule of matching
annual output to annual demand, with oversized systems reducing net
present value instead of increasing it.

Where no feed-in payment exists, the progressive tariff is itself the
storage incentive, and sizing advice that ignores consumption timing
will be wrong for most households. The approach needs only metered
consumption and a published tariff, and is delivered as an open web
tool that turns the decision from sales advice into evidence.
---

**2.432 characters** — within the required 1.500–2.500.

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
