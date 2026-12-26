# CE: проверенный локальный ближний луч — итоговый QA

Статус: принят умеренный локальный световой эффект по умолчанию для подходящего локального удерживаемого фонаря. -RavenLegacyNearBeam или -RavenBaseline возвращает старый свет; исторический -RavenNearBeamSoft совместим. Не менять глобальные CVar, AU tone mapping, 350cd/3200cm, конусы 5/31.5, объёмный свет1.8, тени и Spill 1.8cd/65cm. Light Function MD_LIGHT_FUNCTION, один скаляр .65, radial view fade350cm, disabled brightness1. Actual CDO/material preflight/apply и UBT exit0; материал SHA936849943052b2618303576a195662eda2e0b97fecf29b9a8820bd577749c441. Exact source pins Candidate/SourceManifest.json.

## Первичный opt-in: проверки
NearGate 2 игры, Remaining 12 игр exit0. Полный V3 анализатор двумя независимыми запусками PASS. 7 одинаковых пар actual pose/camera/12 probes (72 real hits, 12 misses), seed314159 kinds13/1/3/10, seed271828 kinds13/1/3. Actual on/off/equip, local/held/registered, параметры и identity материала; обе пары kind13 lifecycle real empty slot6/light slot5, stowed/equipped/working/off=1. При снятии исходная функция None/fade100000/disabled.5, после надевания эксперимент заново, working1.

Просмотр всех 7 On/Off пар: foreground менее выбелен в kind13, особенно 271828, но наиболее яркие отдельные травинки ещё светлые. Дальние стволы и холодная дымка в kind1/3 и в wet kind10 читаются, резкого края/ореола не наблюдается. NPC в 314159 kind1 и 271828 kind3 занимают разные положения; нет покадровой эквивалентности.

Все WorldStatic hits включены, нет исключения неудобных точек. 17×17 pixel 8-bit RGB luma=(299R+587G+114B+500)//1000; это не физическая яркость и не прямое измерение радианса. Луч иногда попадает в землю за декоративной травой без коллизии.

| Рад. расстояние | N | Control→candidate (luma) | Delta | OFF mean abs |
|---|---:|---:|---:|---:|
| ≤280cm | 13 | 198.538→176.696 | -11.00% | 0 |
| 280–350cm | 7 | 123.478→106.255 | -13.95% | 0 |
| 350–450cm | 12 | 73.140→67.985 | -7.05% | .030 |
| ≥450cm | 40 | 63.326→61.382 | -3.07% | .147 |
| ≥1000cm (подмножество) | 19 | 46.186→44.821 | -2.96% | max On abs2.8 |
| ≥2000cm (подмножество) | 7 | 34.633→33.866 | -2.21% | max On abs1.917 |

Far outliers (retained): 314159 kind3 px1120,850 terrain506.835cm 115.644→104.228 (-9.87%); 314159 kind1 px960,680 terrain699.400cm 59.042→49.869 (-15.54%); видны передние растения в обоих местах, глубина земли не доказывает глубину видимого листа. Все 40 far ROI слабее, не утверждать дальнюю световую эквивалентность. Atlas fog/Lumen active; небольшая интегрированная потеря яркости ожидаема. OFF outlier NPC/occlusion 314159 kind1 (800,680) +2.069 и 271828 kind3 (1120,680) -2.813; остальные поверхности выглядят без изменения света.

Реальные PNG/логы остаются в QA и Saved/Logs, CE_ActualVisualProof.json фиксирует все 28 PNG, pose/view; точные ROI воспроизводятся V3 анализатором.

## Повтор и решение
Run_CE_QA_V2.ps1 -Mode Capture -CaptureGroup NearGate -RunId NEW; только после просмотра -CaptureGroup Remaining тот же RunId. Analyze_CE_Capture_V3.py NEW NearGate или NEW полный. Не перезаписывать пруфы. Не выполнять одновременно с пользовательской игрой или другой сборкой.

## Производительность opt-in: фактические paired runs

Все 8 EXIT0, все torch unlit0. Дополнительная обратная пара static314159 EXIT0.

| Seed / mode | Control FPS→candidate | p99 ms | Travel/tiles/resets |
|---|---:|---:|---|
|314159 static|64.65→60.01|16.984→18.066|control over33=1|
|314159 route|59.69→59.14|21.190→25.160|144.28→138.63m, 6→7 tiles, 1→1 resets|
|271828 static|61.06→62.03|17.746→17.530|static|
|271828 route|55.54→55.76|23.320→23.217|146.29→147.89m, 8→10 tiles, 1→1 resets|
|314159 reverse static|65.61→66.16|16.667→16.445|control over33=2, over50=2; candidate both0|

Первоначальная просадка static314159 -7.18% не повторилась в обратном порядке (+.84%); route 314159 схожая дистанция, но тайлы и p99 отличаются, 271828 близкая дистанция, но тайлы различаются. Нет устойчивой потери >3–5% на проведённых измерениях, нет утверждения универсального прироста FPS/эквивалентности/нулевой цены. Оптимизация не проводится этим изменением.

## Финальный default/legacy

DefaultCandidate меняет только Flashlight.cpp против проверенного opt-in; точный финальный SHA fa2406d1b9f05a6011914acd1d975f55c5081e41f216c94fb759125462a388bc; Flashlight.h 0b1cea0a8c4e5d82ac2288b14413ace9c7bfd054f89a18e5d8596700c193150b, ForestGenerator.cpp 210ab775b23d349d772170ff04d79ef1dce53c225d44c7e830dacb6ecc5683c3. Все существующие guard, local held ownership, исходный свет/восстановление неизменны. Материал отсутствует/несовместим — fail closed старый свет. Default UE Editor build Succeeded; targeted 4 games EXIT0, CE_DEFAULT_TARGETED_ANALYSIS_PASS. 314159 kind13 и 271828 kind3 wet matched actual camera/physics, все 1920×1080.
- Реальный ordinary default: requested1 optIn0 legacy0 applied1, held/local/registered/on/visible/working1, M_CE_NearBeamSoft fade350 disabled1.
- Реальный explicit legacy: requested0 optIn0 legacy1 applied0, old None/fade100000/disabled.5, working1.
- Empty slot6, light slot5: обе ветки stowed/equipped/working/off1; default при unequip applied0, старые параметры, при re-equip новый эффект. Все 350/3200/углы5/31.5/vol1.8/shadows/spill прежние.
- В финальных actual кадрах default foreground также менее выбелен. Wet туман, дальний силуэт и естественная темнота остаются визуально различимыми; NPC moving (kind3), нет покадровой эквивалентности. Мягкое улучшение, не photoreal. Дальний свет не точно прежний (opt-in aggregate -3.07%).
- Второй монитор: root наблюдал ChatGPT/work на primary DISPLAY2 x0,y0, настоящий UE PID8992 на secondary DISPLAY1 x1920,y0; окно 1920×1080, Run_CE_Default_QA.ps1 использует -WinX=1920 -WinY=0 и Normal. Не запускать одновременно с пользовательской standalone игрой, не закрывать её.

## Воспроизводимость / handoff DeepSeek

Не запускать исторический importer на уже принятом asset: он предназначен строго для V0 source + отсутствующего target, fail closed. Сначала копировать полный принятый new material как есть (один package, SHA в receipt); в новом чистом V0 вернуть исходную структуру Saved/CE_NearBeamAudit, проверить exact manifests, read-only preflight, отдельное явно разрешённое apply (RAVENWOOD_CE_MATERIAL_APPLY=1) только нового package, затем candidate source, затем default diff. Не менять глобальные CVar, не пересоздавать старые материалы/меши, не ломать AU/CB/CD/BR, wind/contact, fear/gameplay, collision/layout/spawn. Исторический opt-in QA требует именно opt-in build; final QA использует актуальный default.

Run_CE_Default_QA.ps1 -RunId NEW; Analyze_CE_Default_QA.py NEW, strict actual logs/depth/PNG. Legacy/Baseline возвращает старый визуальный эффект; historical flag необязателен. Упаковка: Config/DefaultGame.ini +DirectoriesToAlwaysCook=(Path="/Game/Ravenwood") подтверждён как настройка, не как результат cook. CC standalone CB_754e37f_20261226 остаётся старой неизменной сборкой; CE в нём нет. Следующий standalone необходимо отдельно собрать, проверить package/asset и фактический запуск default/legacy. Не обещать Shipping/все seeds/полную зрительную идентичность.

## Public repository privacy note
The full original runtime logs are preserved locally. Public copies remove machine/account/network identifiers and retain all actual RAVENWOOD proof markers. This does not change compiled source, game assets, captures, or test outcomes. The publication manifest pins the sanitized logs; original local hashes are listed separately for audit.
