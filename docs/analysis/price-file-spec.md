# Спецификация генерируемого файла цен (Этап 0, п.4)

| Поле | Значение |
|---|---|
| Документ | Спецификация демонстрационного Excel-файла цен на оборудование (IN-02, IN-03 — D-03) |
| Версия | 0.1 |
| Дата | 2026-11-28 |
| Ограничения | Все диапазоны цен — из открытых источников (ссылки в таблице); значения для демо **генерируются детерминированно** по правилу раздела 3; никакие цены не выдуманы сверх диапазонов |
| Статус | **Файл сгенерирован 2026-11-28**: `data/prices_demo.xlsx` (генератор `tools/generate_prices.py`); IN-02 v1 — локальный, IN-02 v2 — копия на Яндекс Диске |

---

## 1. Назначение и принцип

Файл цен — отдельный Excel-файл (`.xlsx`), из которого калькулятор берёт цены дополнительных опций (F-04 реестра формул). Базовая стоимость котельной считается по НЦС (F-01/F-02 — «под ключ», типовая комплектация); опции добавляются сверх базы. Файл не обновляется (R-05) — при необходимости перегенерируется генератором.

**Пометка ДЕМО (BR-05):** лист «О файле» содержит надпись «Демонстрационные данные. Цены ориентировочные, не являются коммерческим предложением»; та же пометка выводится в результатах расчёта (OUT-04).

## 2. Структура файла

| Лист | Содержание |
|---|---|
| **«Оборудование»** | Перечень позиций (таблица раздела 4): ID, категория, наименование, привязка (шт. / на 1 МВт), диапазон цены (мин/макс), **базовая цена (демо-значение)**, источник (URL), тип позиции (проверено / производная) |
| **«Опции»** | Привязка 11 опций UI (перечень S3 из `competitor-parameters.md`) к позициям листа «Оборудование»: ID опции, формулировка, позиции состава, правило тарификации |
| **«Калибровка»** | Итоговые цены котельных целиком по мощностям (таблица раздела 5) — справочно, для сверки графика «стоимость от мощности» с рынком |
| **«О файле»** | Пометка ДЕМО, дата генерации, версия, источники |

Формат: кодировка UTF-8, валюта — рубли РФ, цены указаны **без НДС** (база НЦС тоже без НДС; итог с НДС 20% — F-05). Статус НДС в источниках смешанный — принято «без НДС» как демо-упрощение 🔮.

## 3. Правила генерации (детерминированные)

1. **Базовая цена позиции** = середина проверенного диапазона: `Ц = round((Ц_мин + Ц_макс) / 2)` (округление до тысячи). Одинаковый вход → одинаковый файл (воспроизводимость приёмки, R-14).
2. **Масштабирование по мощности** (позиции с привязкой «на 1 МВт»): `Цена(P) = Ц_базовая × P / 1000`, где P — мощность, кВт. Штучные позиции не масштабируются.
3. **Производные позиции** (для которых готовый товар в прайсах не найден) выводятся по явному правилу из базовых позиций — правило указано в строке позиции.
4. Горелки > 1 МВт — медиана сегмента 400–900 тыс. ₽ с масштабированием по мощности (диапазон сегмента 128 тыс. – 4,4 млн экстремален; крайние значения не используются).
5. Генератор реализован: `tools/generate_prices.py` (запуск: `.venv/Scripts/python.exe tools/generate_prices.py`); файл создан 2026-11-28 — `data/prices_demo.xlsx`; для v2 копируется на Яндекс Диск через rclone-скилл (R-07).

## 4. Перечень позиций листа «Оборудование» (с проверенными диапазонами)

Тип: ✅ — цена найдена в источнике; 🔗 — позиция производная (правило в примечании). Даты источников: на страницах не указаны, страницы активны, проверены 2026-11-28.

| ID | Категория | Привязка | Диапазон, ₽ | Источник | Тип |
|---|---|---|---|---|---|
| E-01 | Котёл водогрейный газовый, 100 кВт | на котёл | 135 000 – 355 000 | [termo-nn.ru](https://www.termo-nn.ru/catalog/k-2283738-napolnyye_gazovyye_kotly/ph:508646_100-kvt&591472_rossiia), [mircli.ru](https://mircli.ru/napolnye-gazovye-kotly/100-kvt/) | ✅ |
| E-02 | Котёл водогрейный газовый, 500 кВт | на котёл | 365 000 – 620 000 | [kvzr.ru](https://www.kvzr.ru/hot-water-gas-boiler.html) (КВа-0,5 = 454 000, с НДС завода) | ✅ |
| E-03 | Котёл водогрейный газовый, 1 МВт | на котёл | 679 000 – 1 450 000 | [kvzr.ru](https://www.kvzr.ru/hot-water-gas-boiler.html) (КВа-1,0 = 730 000), [energomir.su](https://tyumen.energomir.su/kotli-otopleniya/promishlennie-vodogrejnie/1-mvt) | ✅ |
| E-04 | Котёл водогрейный газовый, 2 МВт | на котёл | 700 000 – 2 151 575 | [kvtc.ru](https://kvtc.ru/category/boiler-20.html), [kvzr.ru](https://www.kvzr.ru/boiler-2-mvt-gas.html) | ✅ |
| E-05 | Котёл дизельный (газ/жидкое топливо), ~1 МВт | на котёл | 514 500 – 546 000 (без горелки) | [borgasoapparat.ru](https://borgasoapparat.ru) | ✅ |
| E-06 | Котёл электрический, 500 кВт | на котёл | 454 300 – 1 500 300 | [pulscen.ru](https://www.pulscen.ru/price/140305-yelektricheskie-kotly/f:30579_500-kvt), [master-water.ru](https://master-water.ru/katalog/kotly-otopitelnye/nevskiy/elektricheskie/klass-promyshlennyy-nevskiy/elektricheskiy-kotyol-nevskiy-promyshlennyy-500-kvt) | ✅ |
| E-07 | Горелка газовая, 300–1000 кВт | на котёл | 130 000 – 1 250 000 (медиана сегмента ≈ 400–900 тыс.; крайние значения не используются) | [hydroset.ru](https://hydroset.ru/catalog-brands/75537), [mircli.ru](https://mircli.ru/Weishaupt-WG20N-1-C-ZM-LN-1-mb-512/) | ✅ |
| E-08 | Горелка дизельная, 300–1500 кВт | на котёл | 128 000 – 891 859 (Oilon KP-90 H = 414 269; KP-130 M = 891 859) | [oilon-pro.ru](https://oilon-pro.ru/catalog/dizelnye_gorelki/dizelnye_gorelki_oilon_kp/dizelnaya_gorelka_oilon_kp_90_h_kp90h_3) | ✅ |
| E-09 | Насос сетевой котельной (inline, ~50 м³/ч) | на контур, шт. | 145 890 – 284 470 (Wilo-CronoLine-IL 50/160) | [teplomax.ru](https://teplomax.ru/product/nasosy/wilo/tsirkulyatsionnye-nasosy/wilo-cronoline-il/IL_50_160_0_75_4_R), [wl-russia.ru](https://wl-russia.ru/cirkulyacionnyj-nasos-s-suhim-rotorom-v-ispolnenii-inline-s-flancevym-soedineniem-wilo-cronoline-il-50-160-5-5-2) | ✅ |
| E-10 | Насос подпиточный | шт. | 31 684 – 106 683 (Grundfos CR/CM) | [tssib.ru](https://tssib.ru/nasosnoe-oborudovanie/nasosy-grundfos/mnogostupenchatye-nasosy-grundfos-cr), [gf-shop.ru](https://gf-shop.ru/cr) | ✅ |
| E-11 | Повысительная насосная станция | комплект | 14 251 (насос Grundfos UPA 15-90) – 800 000 (блочная ПНС по смете); демо: производная «насос + обвязка + ЩУ» | [climbo.ru](https://climbo.ru/catalog/nasosy-dlya-vody/povysitelnye_nasosy), [teploprofi.com](https://www.teploprofi.com/nasosnye-stancii-povysheniya-davleniya/) | 🔗 |
| E-12 | Теплообменник пластинчатый сетевой, 1 МВт | на 1 МВт | 190 000 – 286 000 (2 МВт ≈ 400 тыс.) | [rusinzh.ru](https://www.rusinzh.ru/category/plastinchatye-teploobmenniki/1-mvt), [teploprofi.com](https://www.teploprofi.com/catalogue/cat/teploobmenniki-plastinchatie-na-1-20-mvt/) | ✅ |
| E-13 | Теплообменник ГВС (0,3–0,5 МВт) | шт. | 65 000 – 200 000 | [dupad.ru](https://dupad.ru/teploobmeniki/1-mvt), [rusinzh.ru](https://www.rusinzh.ru/category/plastinchatye-teploobmenniki/1-mvt) | ✅ |
| E-14 | Установка умягчения (ХВП), 2–10 м³/ч | шт. | 106 605 – 239 743 | [ekodar.ru](http://www.ekodar.ru/prom/oborudovanie/himvodopodgotovka-dlya-kotelnyh/), [profwater.ru](https://www.profwater.ru/ochistka-vody-na-predpriyatiyah/sistema-vodopodgotovki-dlya-kotelnoj) | ✅ |
| E-15 | Узел учёта тепла | комплект | 75 000 – 550 000 | [Амот](https://www.xn--80akpdbckecbbgsuah7o.xn--p1ai/goods/194034016-uzly_ucheta_teplovoy_energii), [pkbito.ru](https://pkbito.ru/catalog/uzly-ucheta-i-regulirovaniya-tepla) | ✅ |
| E-16 | Узел учёта газа (СГ-ЭК с корректором) | комплект | 287 000 – 712 680 | [capwall.ru](https://capwall.ru), [simsnabgaz.ru](https://simsnabgaz.ru) | ✅ |
| E-17 | ГРУ/ГСГО (шкафной газорегуляторный пункт) | комплект | 112 000 – 402 498 (ГСГО-100/1 от 112 тыс.; с узлом учёта от 390 тыс.) | [gazkomsar.ru](https://gazkomsar.ru/katalog/gazoregulyatornye-punkty-shkafnye/gsgo), [teplocomplect.ru](https://teplocomplect.ru/products.html?page=shop.product_details&flypage=flypage.tpl&product_id=127&category_id=12) | ✅ |
| E-18 | Шкаф управления котельной (автоматика, погодное регулирование) | на котёл/котельную | 104 700 – 106 020 (пром. ЩУК от ~100 тыс.) | [rgk72.ru](https://rgk72.ru/catalog/avtomatika-2/k-kotlam-vyatich/shchit-upravleniya-shchuk-dlya-kotla) | ✅ |
| E-19 | Блок-контейнер котельной (~20–30 м²) | на модуль | 158 000 – 500 000 (крупные модули от 1,16 млн) | [aganar.ru](https://aganar.ru/purpose/blok-konteyner-pod-kotelnuyu), [vagonchik.ru](https://www.vagonchik.ru/metallicheskie-blok-konteynery) | ✅ |
| E-20 | Дымовая труба нерж., ~10 м | на котёл | 117 480 – 247 500 (крупные от 1,2 млн) | [borgasoapparat.ru](https://borgasoapparat.ru), [dymogar.ru](https://dymogar.ru) | ✅ |
| E-21 | Арматура и КИП (комплект на котловой контур) | на контур | Готовый комплект не продаётся отдельно → **производная: 10–20% от стоимости котлового контура** (доля из заводских комплектаций); отдельные позиции: затворы от 1,3 тыс., гидрострелка 29 188, насосные группы от 63 660 | [kotel-kvr.su](https://kotel-kvr.su/boilers-2-mvt.html), [electrotherm.ru](https://electrotherm.ru) | 🔗 |
| E-22 | Система снабжения дизтопливом (бак + станция перекачки) | комплект | Блочные станции — только по запросу → **производная: бак 2–10 м³ (32 300–131 000) + подпиточный насос (56 100–106 683) + обвязка** | [rodlex.ru](https://www.rodlex.ru/products/emkosti/emkosti-dlja-topliva), [zavod.gostmetal.ru](https://zavod.gostmetal.ru/rezervuari-dlya-dizelnogo-topliva), [chzto.ru](https://chzto.ru/services/blochno-modulnaya-toplivnaya-sistema/439) | 🔗 |
| E-23 | Обезжелезивание воды | шт. | 12 615 – 40 640 | [vodoochistkin.ru](https://vodoochistkin.ru/catalog/obezzhelezivanie-vody/filtry-obezzhelezivaniya-i-umyagcheniya-wffs), [vseinstrumenti.ru](https://www.vseinstrumenti.ru/category/sistemy-dlya-obezzhelezivaniya-vody-12507/gejzer-13377) | ✅ |
| E-24 | Коррекция pH (дозирующая станция) | шт. | 30 631 – 122 500 | [clinvo.ru](https://clinvo.ru), [moredoma.ru](https://moredoma.ru) | ✅ |
| E-25 | Диспетчеризация котельной | комплект | 23 990 – 25 000 (мониторинг/монтаж; SCADA от 2 000 ₽/мес — не используется в демо) | [novatek-electro.ru](https://novatek-electro.ru/catalog/monitoring-i-avtomatizatsiya/dispetcherizatsiya-kotelnoy), [котельные.рф](https://котельные.рф/services/dispetcherizatsiia) | ✅ |

## 5. Калибровка: итоговые цены котельных целиком (рыночные «якоря»)

| Мощность | «Только оборудование», ₽ | «Под ключ», ₽ | Источники |
|---|---|---|---|
| 100 кВт | от 600 000 ([rsenergo.com](https://rsenergo.com/kupit-kotelnuyu)); от 1,5 млн ([kotlom.ru](https://kotlom.ru)) | 1,8–3,0 млн ([pelltech.store](https://pelltech.store/modulnye-kotelnye), [metalfachrus.ru](https://metalfachrus.ru/catalog/modulnye_kotelnye)) | проверены 2026-11-28 |
| 500 кВт | 1 850 000 газ/дизель ([kotlom.ru](https://kotlom.ru/blochno-modulnaya-kotelnaya-bmk-500-kvt.html)); от 2,5 млн ([rsenergo.com](https://rsenergo.com/kupit-kotelnuyu)) | от 5,47 млн ([gaztr.ru](https://gaztr.ru/pdet-stoimost-blochno-modulnoy-kotelnoy-piter)); 9,5 млн с полной сдачей ([migplus.ru](https://migplus.ru/stroitelstvo-kotelnih/modulnaya-500kvt)) | |
| 1 МВт | 2,3 млн дизель ([kotlom.ru](https://kotlom.ru)); ~4–5,1 млн ([enggp.ru](https://enggp.ru/kotelnaya-tsena/modulnaya-kotelnaya-1-1-mvt)); от 4 млн ([rsenergo.com](https://rsenergo.com/kupit-kotelnuyu)) | от 4,5 млн с монтажом ([nordcompany.ru](https://www.nordcompany.ru/press-centr/vse-o-kotelnyh/stoimost-blochno-modulnyh-kotelnyh)); 12 млн под ключ импортные котлы ([enmsk.ru](https://enmsk.ru/produkcziya/kotelnye/kotelnaya-1000-kvt)); 12,78 млн ([migplus.ru](http://migplus.ru/modulniye/)) | |
| 2 МВт | 6,5–9,3 млн ([rsenergo.com](https://rsenergo.com/kupit-kotelnuyu), [kotlom.ru](https://kotlom.ru/kotelnaya-2-0-mvt-na-gaze.html)) | 13–16,85 млн ([sargaz.ru](https://www.sargaz.ru/catalog/blochno-modulnye-kotelnye-ustanovki/blochno-modulnaya-gazovaya-kotelnaya-2-mvt), [migplus.ru](http://migplus.ru/modulniye/)) | |
| 5 МВт | по запросу | 17,6–26,9 млн ([enggp.ru](https://enggp.ru/kotelnaya-tsena/modulnaya-kotelnaya-5-5-mvt), [sargaz.ru](https://www.sargaz.ru/catalog/blochno-modulnye-kotelnye-ustanovki/blochno-modulnaya-gazovaya-kotelnaya-5-mvt), [migplus.ru](http://migplus.ru/modulniye/)) | |

Использование: график «стоимость от мощности» в демо строится по НЦС (F-01/F-02); лист «Калибровка» позволяет сверить кривую НЦС с рыночными «якорями» и убедиться в правдоподобии демо-результатов. Коэффициент «под ключ / оборудование» по рынку ≈ 1,8–2,6× — согласуется с объёмом НЦС.

## 6. Привязка опций UI к позициям файла (лист «Опции»)

| Опция (перечень S3, R-10) | Позиции файла | Правило тарификации |
|---|---|---|
| 1. Узел учёта тепла | E-15 | фикс (комплект) |
| 2. Погодное регулирование | E-18 | фикс (ЩУК с погодозависимым регулированием) |
| 3. Повысительная насосная станция исходной воды | E-11 | производная (E-11) |
| 4. Сетевой контур с теплообменниками (независимый) | E-12 + E-09 + E-10 | по мощности: ТО × М + насосы |
| 5. Контур приготовления горячей воды (ГВС) | E-13 + E-10 | ТО ГВС фикс + насос |
| 6. Установка умягчения непрерывного действия | E-14 | фикс |
| 7. Обезжелезивание | E-23 | фикс |
| 8. Устройство коррекции pH | E-24 | фикс |
| 9. Узел учёта газа | E-16 | фикс (только для топлива «газ») |
| 10. Шкафной газорегуляторный пункт | E-17 | фикс (только для топлива «газ») |
| 11. Система снабжения дизельным топливом | E-22 | производная (только для топлива «дизель») |

Правило видимости: опции 9–10 показываются только при выборе топлива «газ», опция 11 — только при «дизель» (согласуется с логикой Nord: топливохранилище — при дизеле). Для топлива «электричество» технические опции 4, 5, 6, 7, 8 остаются доступны.

## 7. Открытые вопросы спецификации (к решению при генерации)

| # | Вопрос | Предложение по умолчанию |
|---|---|---|
| 1 | Статус НДС в позициях источников смешанный | Все базовые цены считать «без НДС» (согласовано с НЦС-базой), итог × 1,2 (F-05) — 🔮 |
| 2 | Округление базовых цен | До 1 000 ₽, середина диапазона — детерминировано |
| 3 | Доля арматуры/КИП | 15% (середина правила 10–20%) от стоимости котлового контура — 🔮 |
| 4 | Состав опции «повысительная НС» для малых мощностей | Насос + обвязка + ЩУ (без блочной ПНС 800 тыс. — она для крупных объектов) — 🔮 |
| 5 | ~~Имя файла и расположение~~ | **Решено**: `data/prices_demo.xlsx` (генератор `tools/generate_prices.py`) |
