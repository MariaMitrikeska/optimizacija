# Мејл до г. Дединец

**Предмет:** Апстракт за SDEWES 2027 — поднесен, и што е променето во проектот

---

Почитувани,

Се извинувам што не Ви го испратив апстрактот пред да го поднесам —
рокот за archival беше 15 декември и не сакав да го пропуштам. Го
поднесувам со мое име, а списокот автори е сè уште изменлив, па ако
сакате да бидете коавтори, тоа може да се додаде. Апстрактот го
прикачувам подолу.

Во меѓувреме ги направив работите за кои зборувавме.

**Профилот на потрошувачка повеќе не е генериран.** Го вчитав фајлот
со часовните профили од ЕВН и од него изведов три референтни облика —
домаќинства со струјно греење, домаќинства без струјно греење, и
домаќинства со ниска потрошувачка. Корисникот внесува четири сезонски
сметки, а алатката од нив го одредува и нивото на потрошувачка и
групата во која паѓа куќата. Групата се бира по односот зима наспроти
лето: кај струјното греење тој е околу 3.6, кај останатите под 1. Врз
измерените броила правилото дава точна класификација кај сите.

**Класата „prosumer" ја исклучив.** Тие броила мерат само преземена
енергија од мрежа — сопственото производство е веќе одземено, па
летните пладневни часови им паѓаат на нула. Како профил на
потрошувачка не се употребливи, зашто не ја покажуваат вистинската
потрошувачка на куќата, туку само остатокот по панелите. Задржани се
како посебен случај: ако корисникот качи таков профил, алатката го
препознава и не моделира панели врз него, за да не се одземе двапати.

**Формулата за исплатливост е сменета.** Претходно се претпоставуваше
откуп на вишокот по 1.50 денари, што не одговара на состојбата кај
нас. Сега вишокот вреди нула, а батеријата заштедува само преку
избегнато купување — и тоа секогаш од најскапиот тарифен блок надолу.
Тоа го направив така што четирите блока влегуваат во линеарната
програма како променливи, ограничени со своите ширини, па сметката се
пресметува точно наместо преку просечна или маргинална цена. Бидејќи
цените по блок растат, функцијата е конвексна и не бараат бинарни
променливи.

Истото го применив и на димензионирањето на панелите — наместо
правилото производството да се изедначи со потрошувачката, сега секоја
големина се проба и се бира онаа со највисока нето сегашна вредност.
Резултатот е значително помал систем отколку што се препорачува
вообичаено, токму затоа што вишокот нема вредност.

**Веб-алатката е усогласена со сето ова.** Корисникот сега или ја
качува својата датотека со часовни мерења од ЕВН, или одговара на
неколку прашања — четири сезонски сметки и тип на греење — и профилот
се гради од измерените облици. Годишната потрошувачка и групата се
пресметуваат веднаш при внесот. Ако веќе има панели, се димензионира
само батерија; ако нема, се бара целиот систем заедно, со разложена
цена по компоненти и отплата за целиот пакет. Тргнати се сите стари
претпоставки од интерфејсот, вклучително и полето за откупна цена,
кое сега стандардно е нула.

Целиот код е на GitHub:
**github.com/MariaMitrikeska/optimizacija**

Ќе ми значи секоја забелешка — и за апстрактот и за моделот.

Со почит,
Мариа Митрикеска

---

## АПСТРАКТ

**Наслов:** Optimal Sizing of a Hybrid Photovoltaic and Battery Energy
Storage System for Households Under a Progressive Electricity Tariff
Using Real-World Metered Data

**Клучни зборови:** photovoltaic and battery sizing, linear
programming, machine learning, metered load profiles, progressive
tariff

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
utility EVN supplied 34 anonymised meter records covering a full year;
22 survive quality screening and yield three reference consumption
profiles. Generation comes from PVGIS for Skopje and is forecast
day-ahead by gradient boosting over 22 inputs, every one of them known
before the hour occurs, giving 0.178 kW mean absolute error and R² of
0.873 on a held-out year, 37 per cent better than persistence. Battery
dispatch is optimised as a linear program in which the tariff blocks
are decision variables, so the progressive bill is represented exactly.
Array and battery sizes are then swept and ranked by net present value.

Two results emerge. Viability is governed by tariff block position
rather than consumption volume: two households using the same annual
energy fall in different blocks depending on when they use it, and the
value of each stored kilowatt hour differs accordingly. And in the
absence of export payment the economic array is far smaller than the
common rule of matching annual output to annual demand, at 5.3 kWp
rather than 11 kWp for a typical electrically heated household, with
larger arrays reducing net present value by up to 75 per cent.

Where no feed-in payment exists, the progressive tariff is itself the
storage incentive, and sizing advice that ignores consumption timing
will be wrong for most households.
