# Сверка компонентной базы основной платы R3

Проверена связь позиционных обозначений [ведомости](../../../К%20изготовлению/Браслет/Монтаж/BOM.csv) с корпусами и номиналами в [источнике схемы](../../../PCB/Браслет/source/circuit.json). Из 216 обозначений 198 относятся к покупным компонентам. Ещё 18 — площадки J1–J5, TP301–TP310 и три репера. Каталожные ссылки служат для идентификации. Склад, минимальную партию, доступность доставки и цены у конкретного поставщика нужно проверить на дату заказа.

## Перед заказом

1. **Y1.** В [паспорте SiTime](https://www.sitime.com/datasheet/SiT8008#page=13) вариант I соответствует промышленному диапазону температур, код 11 — точности ±20 ppm и корпусу 2,5 × 2,0 мм, 28E — питанию 2,8 В и разрешению выхода по OE. Заказной код для 2,048 МГц требуется подтвердить в конфигураторе. Не использовать вариант без управления выводом 1. Внутреннее сопротивление подтяжки OE к питанию составляет 50–150 кОм. При R625 = 10 кОм на землю верхняя оценка уровня на входе при сбросе без учёта утечек равна 0,167 DVDD. Допустимо до 0,30 DVDD. При включённом выходе ток через R625 составит примерно 280 мкА.
2. **L1.** Для [VLS3015ET-100M](https://product.tdk.com/en/search/inductor/inductor/smd/info?part_no=VLS3015ET-100M) TDK указывает NRND. Рекомендуемая замена [VLS3015CX-100M-1](https://product.tdk.com/en/search/inductor/inductor/smd/info?part_no=VLS3015CX-100M-1) имеет тот же номинал 10 мкГн ±20% и ту же геометрию A/B/C 1/1/3 мм. Габарит достигает 3,2 × 3,2 × 1,5 мм. Проверить зазоры, нагрев и пульсации при замене.
3. **Входные конденсаторы 220 пФ.** В перечень включены 32 конденсатора [KEMET C0402C221F5GACTU](https://www.digikey.com/en/products/detail/kemet/C0402C221F5GACTU/2196447), ±1 %, C0G, 50 В, 0402. На обеих ветвях дифференциального входа использовать одно исполнение.
4. **C150, C250, C509.** Для X5R номинальная ёмкость указана при малом измерительном сигнале. С учётом постоянного смещения, температуры, старения и допуска обеспечить не менее 10 мкФ на опоре каждого [ADS1299](https://www.ti.com/lit/ds/symlink/ads1299.pdf#page=7). На выходе [LT3042](https://www.analog.com/media/en/technical-documentation/data-sheets/lt3042.pdf#page=13) необходимо не менее 4,7 мкФ при ESR менее 50 мОм и ESL менее 2 нГн. Номинала 22 мкФ на этикетке недостаточно для подтверждения. Уточнить кривые производителя или измерить ёмкость под смещением.
5. **U9.** Устанавливать [BT40](https://www.digikey.com/en/products/detail/fanstel-corp/BT40/13174283) с печатной антенной. Варианты BT40E и BT40F отличаются подключением антенны либо габаритами. Проверить нижние площадки и возможности сборщика. [Радиочасть и рекомендации для проверки](../../Браслет/BT40_design.md).

6. **C514, C515.** На входах контроля используются [KEMET C0402C102J5GACTU](https://search.kemet.com/component-documentation/download/specsheet/C0402C102J5GACTU#page=1), 1 нФ, ±5 %, C0G, 50 В, 0402. Оба делителя 120 кОм / 4,7 кОм. Постоянная времени без входной ёмкости SAADC около 4,52 мкс. После ступени до остатка менее 0,1 % нужно около 31,3 мкс. На стенде проверить установление при переключении каналов с учётом внутренних цепей АЦП и утечек.
7. **C152 и C252.** Штатно остаются CL31A107MQHNNNE, 100 мкФ X5R. Продольная деформация или изгиб платы могут внести микрофонную помеху в VCAP1. По [TI, раздел 11](https://www.ti.com/lit/ds/symlink/ads1299.pdf#page=70) при вибрации предпочтителен неферроэлектрический конденсатор. Для сравнения на стенде рассмотреть [KEMET T490A107M006ATE500](https://search.kemet.com/component-documentation/download/specsheet/T490A107M006ATE500#page=1), тантал 100 мкФ ±20 %, 3216, габарит до 3,4 × 1,8 × 1,8 мм, ESR 0,5 Ом при 100 кГц, утечка по спецификации 6 мкА через 5 минут при 25 °С. Сверить допустимое напряжение с температурой и фактическим смещением. До установки проверить посадку, допустимый пусковой ток, отсутствие обратного напряжения на всех переходах, время заряда VCAP1 и запас по шуму. Плюс к площадке 1 (VCAP1, X = 23,135 мм), минус к 2 (GND, X = 26,085 мм). В R3 площадки рассчитаны на неполярный MLCC, знака полярности нет. Испытательный образец собирать с отдельной маркировкой и проверкой. Изменять перечень и трафарет только после подтверждения посадки, высоты и результатов сравнения на двух АЦП. Этот вариант в закупку R3 не включён.

## Карточки для сверки

Приведён номинал из KiCad. В обозначениях R, k, M у резисторов используются омы, килоомы и мегаомы. У конденсаторов p, n и u означают пикофарады, нанофарады и микрофарады.

| Пример позиции | Количество | Значение | Артикул и ссылка |
|---|---:|---|---|
| U1 | 2 | ADS1299IPAGR | [ADS1299IPAGR](https://www.digikey.com/en/products/detail/texas-instruments/ADS1299IPAGR/3536905) |
| R130 | 32 | 4.99k | [RC0402FR-074K99L](https://www.digikey.com/en/products/detail/yageo/RC0402FR-074K99L/2827886) |
| C130 | 32 | 220p | [C0402C221F5GACTU](https://www.digikey.com/en/products/detail/kemet/C0402C221F5GACTU/2196447) |
| C131 | 16 | 2.2n | [GRM1555C1H222JA01D](https://www.digikey.com/en/products/detail/murata-electronics/GRM1555C1H222JA01D/10695488) |
| D104 | 8 | TPD4E05U06 | [TPD4E05U06DQAR](https://www.digikey.com/en/products/detail/texas-instruments/TPD4E05U06DQAR/3996774) |
| C141 | 15 | 100n | [CL05B104KO5NNNC](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL05B104KO5NNNC/3889087) |
| C142 | 20 | 1u | [CL05A105KP5NNNC](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL05A105KP5NNNC/3886734) |
| C145 | 5 | 10u | [CL10A106KP8NNNC](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL10A106KP8NNNC/3886850) |
| C150 | 5 | 22u | [CL21A226MAYNNNE](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/339/CL21A226MAYNNNE_Spec.pdf#page=1) |
| C152 | 2 | 100u | [CL31A107MQHNNNE](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL31A107MQHNNNE/3889868) |
| R166 | 20 | 10k | [RC0402FR-0710KL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-0710KL/726523) |
| R181 | 8 | 33R | [RC0402FR-0733RL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-0733RL/726593) |
| C180 | 1 | 10n | [GRM1885C1H103JA01D](https://www.digikey.com/en/products/detail/murata-electronics/GRM1885C1H103JA01D/4421555) |
| R180 | 1 | 392k | [RC0402FR-07392KL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-07392KL/5281004) |
| R163 | 2 | 100k | [RC0402FR-07100KL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-07100KL/729473) |
| Y1 | 1 | 2.048MHz | [SiT8008BI-11-28E-2.048000 OE (подтвердить)](https://www.sitime.com/datasheet/SiT8008#page=13) |
| R615 | 5 | 4.7k | [RC0402FR-074K7L](https://www.digikey.com/en/products/detail/yageo/RC0402FR-074K7L/2828199) |
| U9 | 1 | BT40 | [Fanstel BT40](https://www.fanstel.com/s/BT40F_BT40N-Product-Specifications.pdf#page=10) |
| C603 | 2 | 4.7u | [CL10A475KO8NNNC](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL10A475KO8NNNC/3889870) |
| U8 | 1 | LSM6DSOTR | [LSM6DSOTR](https://www.digikey.com/en/products/detail/stmicroelectronics/LSM6DSOTR/9586579) |
| R508 | 2 | 120k | [RC0402FR-07120KL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-07120KL/726534) |
| C514 | 2 | 1n | [C0402C102J5GACTU](https://search.kemet.com/component-documentation/download/specsheet/C0402C102J5GACTU#page=1) |
| D105 | 1 | PESD5V0S1UL | [PESD5V0S1UL,315](https://www.digikey.com/en/products/detail/nexperia-usa-inc/PESD5V0S1UL-315/1157467) |
| U6 | 1 | LT3042EMSE | [LT3042EMSE#PBF](https://www.digikey.com/en/products/detail/analog-devices-inc/LT3042EMSE-PBF/5231262) |
| C507 | 3 | 10u | [CL21A106KAYNNNE](https://www.digikey.com/en/products/detail/samsung-electro-mechanics/CL21A106KAYNNNE/3888549) |
| R504 | 1 | 49.9k | [RT0603BRD0749K9L](https://www.digikey.com/en/products/detail/yageo/RT0603BRD0749K9L/1072550) |
| R503 | 1 | 1R | [RC0603FR-071RL](https://www.digikey.com/en/products/detail/yageo/RC0603FR-071RL/726842) |
| U7 | 1 | TPS7A2028PDBVR | [TPS7A2028PDBVR](https://www.digikey.com/en/products/detail/texas-instruments/TPS7A2028PDBVR/13566913) |
| Q1 | 1 | AO3401A | [AO3401A](https://www.digikey.com/en/products/detail/alpha-omega-semiconductor-inc/AO3401A/1855943) |
| U5 | 1 | TPS61041DBVR | [TPS61041DBVR](https://www.digikey.com/en/products/detail/texas-instruments/TPS61041DBVR/454265) |
| L1 | 1 | 10uH | [VLS3015ET-100M](https://product.tdk.com/en/search/inductor/inductor/smd/info?part_no=VLS3015ET-100M) |
| D1 | 1 | B5819W | [B5819W-TP](https://www.digikey.com/en/products/detail/mcc-micro-commercial-components/B5819W-TP/3774959) |
| C504 | 1 | 470p | [GRM1555C1H471JA01D](https://www.digikey.com/en/products/detail/murata-electronics/GRM1555C1H471JA01D/587210) |
| R502 | 1 | 24k | [RC0402FR-0724KL](https://www.digikey.com/en/products/detail/yageo/RC0402FR-0724KL/2827899) |
| FB1 | 1 | 220R@100MHz | [BLM21PG221SN1D](https://www.digikey.com/en/products/detail/murata-electronics/BLM21PG221SN1D/364909) |
