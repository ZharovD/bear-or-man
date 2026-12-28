# GAMEPLAY_QA — профилирование и оптимизация игровой части (B-06, 27.12.2026)

Ветка `feature/gameplay`, коммиты серии B-06 (см. `TASKS.md`). Машина: RTX 3060 Ti, Windows 10, UE 5.9.0 Development Editor, окно `-game` 1920×1080 (окно не в фокусе, фоном работал браузер — поэтому абсолютные FPS плавают между прогонами).

## Что изменено

- **`Source/Bear_or_man/EnemyCharacter.h/.cpp`**
  - реестр врагов `AEnemyCharacter::GetAllEnemies()` (weak-ссылки, регистрация в `BeginPlay`, удаление в `EndPlay`, ленивая чистка невалидных) — заменяет `TActorIterator<AEnemyCharacter>` в горячих местах;
  - кэш локального игрока (`GetCachedPlayer()`, weak ptr, повторный поиск не чаще 0.5 с) вместо `UGameplayStatics::GetPlayerPawn` каждый Tick;
  - проверка «нет ли препятствия между врагом и игроком» в ближнем бою — line trace не каждый кадр, а по кэшу с шагом 0.12 с (вне `AttackRange` кэш сбрасывается);
  - дальние (> 28 м) преследователи обновляют обход препятствий (`MoveChase`) раз в 0.30 с вместо 0.18 с; ближние — как раньше (0.18 с);
  - дальние спокойные NPC (> 60 м, `Wander`) обновляют `CharacterMovement` с интервалом 0.05 с (20 Гц); ближние, преследователи и атакующие — каждый кадр. Порог выбран вне радиуса обнаружения (макс. 23 м) и вне видимости в тумане.
- **`Source/Bear_or_man/HostileMan.h/.cpp`**
  - `CanDetectPlayer`: дешёвые проверки (дистанция/направление) каждый кадр, дорогой line-of-sight trace — по кэшу с шагом ~0.1 с и своей фазой у каждого NPC (0…0.075 с), чтобы проверки не совпадали в одном кадре;
  - `AHostileMan` ctor: `GetMesh()->VisibilityBasedAnimTickOption = OnlyTickPoseWhenRendered` — анимация костей невидимых/закадровых людей не тикает; `HandleDeath` по-прежнему возвращает `AlwaysTickPoseAndRefreshBones` (тело падает и остаётся как раньше);
  - `SetPlayRate` вызывается только при смене клипа или изменении скорости (> 0.0005), а не каждый кадр.
- **`Source/Bear_or_man/BearOrManHUD.cpp`** — полоски HP над врагами: обход реестра врагов вместо `TActorIterator` по всему миру каждый кадр. У людей и пассивного медведя полос по-прежнему нет (обычно список пуст).
- **`Source/Bear_or_man/BearOrManCharacter.cpp`** (общая зона)
  - `MaintainHumanEnemies`, проверка скученности в `SpawnHumanEnemy`, счётчик врагов в QA-гейте Escape — по реестру врагов (копия/снимок там, где список меняется во время обхода);
  - QA-гард в `CycleSlot`: при `-RavenPerfCapture` колесо мыши не переключает слоты. Причина: Windows доставляет колесо окну под курсором даже без фокуса, и прокрутка браузера посреди замера выключала фонарь (`RAVENWOOD_FLASHLIGHT on=0`) и меняла картинку. На обычную игру флаг не влияет.
- **`Source/Bear_or_man/Bear_or_man.Build.cs`** — добавлена зависимость `RenderCore` (для QA-пробника).
- **`Source/Bear_or_man/RavenThreadProbe.h/.cpp`** — QA-только (`-RavenThreadStats`, `#if !UE_BUILD_SHIPPING`): независимый тикер на 12 с прогрева + 30 с замера пишет `RAVENWOOD_THREAD_STATS` со средними и перцентилями `GGameThreadTime` / `GRenderThreadTime` / времени кадра.

## Как воспроизвести замер

```powershell
UnrealEditor.exe "<path>\Bear_or_man.uproject" /Game/Ravenwood/Maps/DeepForest -game -windowed `
  -ResX=1920 -ResY=1080 -RavenSeed=314159 `
  -RavenPerfCapture [-RavenPerfRoute] -RavenPerfAutoQuit -RavenPerfTorch -RavenThreadStats `
  -abslog="<log>" -nosplash -unattended
```

- Флаги `-RavenPerfCapture / -RavenPerfRoute / -RavenPerfAutoQuit / -RavenPerfTorch` — штатные из `ForestGenerator.cpp` (12 с прогрев, 30 с замер, маршрут от `TowardMeadow`, фонарь включается принудительно).
- `-WinX=0 -WinY=0` — окно в углу, чтобы колесо/клики в браузере не попадали в игру (в замерах ниже использовано для статичных A/B прогонов).
- `unlit=` в `RAVENWOOD_PERF_TORCH` — сколько отсчётов фонарь был выключен; `activations` — сколько раз его включали (для чистого прогона в окне замера `unlit=0`, `activations=1`, либо лишние `activations` только в прогреве).
- Статичные прогоны — без `-RavenPerfRoute`.

## Результаты

### 1. Статичная сцена, фонарь включён, 1920×1080, seed 314159 (A/B с пробником, окно 0,0)

| Прогон | Сборка | n | GameAvg, мс | GameP50 | GameP95 | GameP99 | RenderAvg, мс | FrameAvg, мс | avgFPS | >33 мс | unlit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| staticX1 | база | 1671 | 3.021 | 2.889 | 4.040 | 4.350 | 17.956 | 17.953 | 55.67 | 0 | 16 |
| staticX2 | база | 1638 | 2.996 | 2.862 | 3.995 | 4.301 | 18.320 | 18.316 | 54.56 | 0 | 0 |
| staticX1 | opt | 1489 | 3.030 | 2.864 | 4.031 | 4.805 | 20.155 | 20.150 | 49.59 | 0 | 0 |
| staticX2 | opt | 1587 | 3.046 | 2.917 | 3.997 | 4.333 | 18.901 | 18.897 | 52.88 | 0 | 0 |

Вывод: GameThread на статике ~3.0 мс и **не изменился** в пределах ±0.05 мс; разница FPS между прогонами объясняется плавающим RenderThread (17.9–20.2 мс, фоновая нагрузка на GPU/браузер).

### 2. Маршрут с фонарём, 1920×1080, seed 314159

#### 2a. `RAVENWOOD_FRAME_CAPTURE` (база и opt, чистое включение фонаря)

| Прогон | n | avgFPS | p50, мс | p95, мс | p99, мс | >33 | >50 | путь | tiles | resets | unlit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base route1 (чистый, гард колеса) | 1779 | 59.29 | 17.001 | 18.742 | 20.433 | 1 | 0 | 145.55 м | 8 | 1 | 0 |
| base route3 (чистый, гард колеса) | 1486 | 49.54 | 20.072 | 22.306 | 23.297 | 1 | 0 | 130.56 м | 5 | 2 | 0 |
| opt route1 | 1684 | 56.13 | 17.987 | 19.822 | 20.492 | 0 | 0 | 146.77 м | 8 | 0 | 0 |
| opt route2 | 1560 | 52.00 | 19.225 | 21.071 | 22.022 | 0 | 0 | 143.44 м | 7 | 1 | 0 |
| opt route3 | 1491 | 49.69 | 20.008 | 22.942 | 24.016 | 4 | 1 | 144.54 м | 7 | 0 | 0 |

База: разброс 49.5–59.3 FPS; opt: 49.7–56.1 FPS. Разница в пределах разброса; **прироста FPS не заявляем**.

#### 2b. `RAVENWOOD_THREAD_STATS` (пробник, 12 с + 30 с)

| Прогон | Сборка | GameAvg | GameP50 | GameP95 | GameP99 | RenderAvg | RenderP99 | FrameAvg | avgFPS | unlit / activations |
|---|---|---|---|---|---|---|---|---|---|---|
| thr_base route1 | база | 4.044 | 3.458 | 8.915 | 13.936 | 18.101 | 22.356 | 18.147 | 55.07 | 0 / 8 (прогрев) |
| thr_base route2 | база | 3.713 | 3.247 | 6.761 | 12.700 | 20.411 | 24.498 | 20.408 | 48.97 | 0 / 1 |
| thr_opt route1 | opt | 4.076 | 3.403 | 9.398 | 14.735 | 19.115 | 25.244 | 19.137 | 52.22 | 21 / 13 (помеха) |
| thr_opt route2 | opt | 3.828 | 3.341 | 6.227 | 13.212 | 22.920 | 31.243 | 22.915 | 43.61 | 0 / 1 |
| thr_opt route3 | opt | 3.718 | 3.179 | 8.783 | 13.013 | 22.931 | 27.220 | 22.922 | 43.59 | 0 / 1 |

- GameThread на маршруте 3.7–4.1 мс (P95 6–9 мс, P99 13–15 мс) — до и после практически одинаково.
- RenderThread 18–23 мс и плавает вслед за фоновой нагрузкой; **кадр упирается в рендер-поток/GPU**, а не в игровой поток.
- Провалы FPS в opt-прогонах (43.6) совпадают с renderAvg 22.9 мс, а не с изменениями кода.

### 3. Регрессионные проверки (сборка с оптимизациями)

Запуск: `UnrealEditor.exe "<uproject>" /Game/Ravenwood/Maps/DeepForest -game -windowed -ResX=1280 -ResY=720 -WinX=0 -WinY=0 -RavenSeed=314159 <флаги> -abslog=... -nosplash -unattended`.

| Тест | Результат |
|---|---|
| `-RavenHumanSmoke` | exit 0, `RAVEN_HUMAN_TEST spawn=3 walk=1 run=1 attack=1 hit=1 hp=1`, `RAVEN_HUMAN_SMOKE PASS` |
| `-RavenHumanLifecycleSmoke` | exit 0, `RAVEN_HUMAN_LIFECYCLE before=3 alive=5 dead=3 stayed=1 fallen=1 headFootZ=6.3`, `RAVEN_HUMAN_SMOKE PASS` |
| `-RavenHumanSmoke -RavenHumanWatchCheck` | PASS ×2 (`WATCH_SMOKE idle=1 hold=2.10 driftCm=0.00 thenRun=1 thenHit=1 pass=1`); самый первый прогон упал из-за внешнего ввода (в логе переключения слотов и смерть тестового NPC), повторные чистые прогоны — PASS |
| `-RavenGameplaySmoke` | exit 0, `RAVENWOOD_GAMEPLAY_SMOKE PASS` |
| Сборка `Bear_or_manEditor Win64 Development` | `Result: Succeeded` |

## Выводы и ограничения

1. На RTX 3060 Ti в 1920×1080 игра **GPU/render-bound**: render thread 18–23 мс против game thread 3.0–4.1 мс. Оптимизации игрового потока (реестр врагов, кэш игрока, throttled trace, отключение анимации невидимых NPC, 20 Гц для дальних) корректны и безопасны, но их вклад **меньше погрешности** на этой машине и сцене: достоверного прироста FPS или времени кадра нет.
2. Оставлены как основа для дальнейшей оптимизации и как QA-инструмент (`-RavenThreadStats`) для будущих замеров CPU. Реальный запас производительности на FHD — в рендере (свет/тени/материалы/Lumen), это зона `feature/forest` и требует согласования.
3. Не проверено: RTX 4060, 1280×720, packaged build, длительные сессии, сцены с большим числом одновременно преследующих NPC (в замере участвовало до 10 человек + пассивный медведь).
4. Значения `RAVENWOOD_ROUTE_CAPTURE: resets` — смерти/возрождения игрока во время маршрута (паника/атаки NPC), а не сбои кода.

---

# B-07 / B-08 / B-09 — телефон, этапы, стартовый набор, домик охотника (28–29.12.2026, DeepSeek)

Ветка `feature/gameplay`. Сборка `Bear_or_manEditor Win64 Development` — `Result: Succeeded`.

## B-07. Телефон и сигарета

- `Source/Bear_or_man/RavenPhone.h/.cpp` (`ARavenPhone : AHoldableActor`, стопка 1) — 3D-модель телефона в руке в закрытом состоянии (`GripRest`) и убранная из кадра в открытом (`GripOpen`), экран со слабым свечением. `RavenPhoneWidget.h/.cpp` (`URavenPhoneWidget`, UMG, дерево строится в `NativeOnInitialized()`, без .uasset): панель 430×820 по центру перед лицом — рамка, экран, `RAVENNET`, часы/дата, заглушка «Приложений пока нет…», подсказка «ПКМ — убрать телефон». ПКМ (`RightMouseButton`) в `SetupPlayerInputComponent` → `TogglePhone`; закрытие при смене слота/броске/смерти.
- `Cigarette.cpp` — размер сигареты 0.7×0.7×4.5 см (масштаб задаётся явно в `Grip`, т.к. `SetActorRelativeTransform` сбрасывает масштаб корня).
- Проверено запуском и скриншотами: закрытый телефон виден в руке, ПКМ открывает/закрывает панель (`RAVEN_PHONE open=1/0`).
- `Bear_or_man.Build.cs` (общая зона): приватные зависимости `UMG`, `Slate`, `SlateCore`.

## B-08. Этапы и стартовый набор

- `Source/Bear_or_man/RavenStages.h/.cpp`: `FRavenStageDef`, `RavenStages::MakeDefaultStages()` — единственное место правки этапов; `MakeLegacyQAStage()`; `URavenStageComponent` (компонент на персонаже): `GetStageIndex/GetStageNumber/GetStageCount/GetStageElapsed`, `SetStageIndex`, `AdvanceStage`, `EnableLegacyQAStage`, `ShouldAttemptSpawn`, `ResetSpawnTimer`; автопереход по `DurationSeconds`; лог `RAVEN_STAGE reason=... index=N/M ...`.
  - Этап 1 «Начальный этап» (180 с): 1 человек на старте, рядом ≤1, всего ≤2, попытка раз в 30–55 с, шанс 0.6, пассивный медведь.
  - Этап 2 «Второй этап» (180 с): 2 / 3 / 5, 15–28 с, шанс 0.8.
  - Этап 3 «Третий этап» (0 с): 3 / 7 / 10, 4–9 с, шанс 1.0.
- `BearOrManCharacter.h/.cpp` (общая зона): `StageComponent` + `GetStages()`; флаги стартовой выдачи `bStartWithWeapons/Cigarettes/Flashlight/Phone` (по умолчанию только телефон, `bStartWithPhone=true`); лог `STARTER_LOADOUT ... qa=...`; `SpawnTestEnemies`/`MaintainHumanEnemies` берут параметры текущего этапа (таймер проверки 1 с). Оружие/сигареты/фонарь из кода не удалены.
- QA-режимы: любой флаг `-Raven*`, кроме `-RavenStage=N`, `-RavenHunterCabinCheck`, `-RavenHunterCabinRelocateCheck`, включает прежний набор (оружие+сигареты+фонарик+телефон) и прежний спавн (`RAVEN_STAGE reason=qa_legacy`), чтобы старые фикстуры работали. `-RavenStage=N` (1-based) в обычной игре переключает этап.

## B-09. Домик охотника

- Планирование (`ForestGenerator.cpp`, `PlanNearLandmarks`): в обычной игре (`!HasQACommandLineFlags()`) сюжетный домик ставится в кольце 56–98 м от спауна (желаемый радиус 70 м) и только в проходимом варианте `SM_Raven_AbandonedCabin_Open` (проверка `ResolveCabinMesh`); до 28 проб на тайл и 4 прохода по строгости рельефа 34/85/85/250 см. QA-прогоны сохраняют прежний план (91–156 м).
- Лут в тайле домика (`AForestGenerator::SpawnHunterCabinLoot`, `RAVEN_HUNTER_CABIN loot=shotgun,cigarettes`): новые акторы `ARavenLootPickup` (`RavenLootPickup.h/.cpp`) — наследник `AHoldableActor` для существующего поиска E/подсказки HUD; при подборе сразу выдают предмет в инвентарь и исчезают (`RAVEN_LOOT collected=...`). Дробовик (`ARavenHunterShotgun` — наследник `AShotgun` с запасом 60 патронов вместо 24, итого 6 в магазине + 60 в запасе; константа `RavenHunterShotgunReserveAmmo` в `RavenLootPickup.h`) лежит на полу избы (канонические (30,−110), z=47), пачка из 3 сигарет — на лавке у дальней стены ((176,166), z=91.5); канонические координаты переводятся в меш через `RavenCabinToMesh` (Y отражается).
- Лампы открытой избы (`AForestGenerator::AddHunterCabinLamps`, вызывается при установке модели избы в `BuildStreamTile`): **фонарь над входом снаружи** (кронштейн, колпак, тёплая колба, `UPointLightComponent` 42 кд, радиус 820 см, тёплый цвет 1.0/0.72/0.40) и **висячая лампа внутри** (шнур, абажур, колба, свет 62 кд, радиус 900 см) — под потолком ближе к центру, выше роста игрока. Только визуал (`BasicShapes` + MID) и свет без теней и объёмного тумана (0.12); коллизии нет; компоненты прикреплены к модели избы и входят в `Tile.Parts` — удаляются/пересоздаются вместе с тайлом (в т.ч. при переезде домика).
- Вход (`AForestGenerator::UpdateHunterCabinQuest`, таймер 0.5 с): игрок внутри интерьера (`|X|<245`, `|Y|<200`, `Z` в пределах избы) → `RAVEN_HUNTER_CABIN entered=1`, весь лут тайла автоматически уходит в инвентарь (если игрок уже подобрал что-то на E — без дублей; страховочная прямая выдача `ARavenHunterShotgun` + сигарет, если тайл ещё без лута), **дополнительно выдаётся фонарик** (`AFlashlight`, если его ещё нет; лог `RAVEN_HUNTER_CABIN reward=flashlight added=1`), `StageComponent->SetStageIndex(1)` — переход на 2-й этап (только вверх, один раз). Лут после входа больше не спавнится (`!bHunterCabinFound` в условии спавна).
- Переезд, если не зашли 60 с (`HunterCabinRelocateSeconds`): `RelocateHunterCabinNear` — тайлы в окне стриминга (≤4 тайла от игрока), кроме старого тайла домика, тайла вышки и legacy-тайлов вокруг спауна (тайлы, целиком лежащие в радиусе `ForestRadius=7500`, `BuildStreamTile` пропускает — там домик не строится); сортировка по удалённости от игрока; за заход — срез из 12 ближайших тайлов, 4 прохода по рельефу (34/85/85/250 см), 28 проб, обязательна открытая изба; первые два захода на срез ищут только **строго ближе** текущего домика (и не ближе 16 м), затем повтор с другим зерном и другие срезы; если все срезы не дали результата — запасной режим «в любом месте до 98 м» (см. `HunterCabinRelocateAttempt`). При неудаче повтор через 30 с. Переезд пересобирает старый тайл (без домика) и новый (домик + лут), лог `RAVEN_HUNTER_CABIN relocated=1 distanceM=... tile=... from=...`; при отказе — `relocate_failed fromM=... attempt=...`. Если игрок уже ближе 24 м к домику — не трогаем.
- QA-фикстуры (только !Shipping, не включают QA-режим):
  - `-RavenHunterCabinCheck` — ждёт сборки тайла, телепортирует игрока внутрь, проверяет: вход, этап 1→2, дробовик и 3 сигареты в инвентаре → `RAVEN_HUNTER_CABIN_CHECK pass=1 ...`.
  - `-RavenHunterCabinRelocateCheck` — ускоряет только задержку переезда до 8 с (сам механизм тот же), поднимает игрока над спауном (чтобы не вошёл и не погиб), ждёт переезда, проверяет что домик переехал и этап ещё 1-й, затем входит в новый домик и проверяет награду/этап 2 (включая запас патронов дробовика ≥ 60 и наличие фонарика) → `RAVEN_HUNTER_CABIN_RELOCATE_CHECK pass=1 ...`.
  - `-RavenHunterCabinViewCheck` — только скриншоты для проверки ламп: ставит игрока перед входом (вид на фонарь над дверью) → `Saved/CabinView/CabinView_Entrance.png`, затем внутри избы (вид на висячую лампу, лавку и лут) → `Saved/CabinView/CabinView_Interior.png`, лог `RAVEN_HUNTER_CABIN_VIEW shot=.../done=1`.

### Проверенные прогоны (Development Editor, `-game -windowed -ResX=1280 -ResY=720 -WinX=0 -WinY=0`)

- Обычный запуск без флагов: `RAVEN_STAGE reason=set index=1/3 ... initial=1 targetNear=1 maxAlive=2 spawn=30-55s`, `STARTER_LOADOUT weapons=0 cigarettes=0 phone=1 flashlight=0 qa=0`, `RAVEN_HUNTER_CABIN placed=1 distanceM=96.9 tile=2,3 relocateAfter=60s`, `RAVENWOOD_LANDMARK_INSTALLED type=cabin ... mesh=SM_Raven_AbandonedCabin_Open`, `RAVEN_HUNTER_CABIN loot=shotgun,cigarettes`.
- `-RavenHunterCabinCheck`: PASS в 3 прогонах (домик 69.8 / 71.3 / 88.8 м → вход → `stage=1` (2-й этап), `shotgun=1 cigarettes=3`, `lootLeft=0`).
- `-RavenHunterCabinRelocateCheck`: PASS ×4 (разные случайные раскладки; задержка переезда в фикстуре 8 с):
  - 86.8 м → 57.4 м (тайл 2,-3 → 0,-3), с 1-й попытки, `loot=2`;
  - 71.0 м → 63.0 м (1,-3 → 0,-3) → (вторая итерация фикстуры) 61.4 м (-3,0), с 1-й попытки;
  - 83.7 м → 72.6 м (-1,-4 → -3,-2), с 3-й попытки (попытки 1–2 не нашли подходящей площадки в ближних тайлах);
  - 70.0 м → 63.3 м → 57.8 м → 50.6 м (-3,-2 → 0,-3 → 1,-3 → 2,1), с 1-й попытки.
  Во всех: домик строго ближе, на новом тайле `loot=shotgun,cigarettes`, вход → `RAVEN_LOOT` (дробовик + 3 сигареты) и `RAVEN_STAGE ... index=2/3`, `stageBefore=0`.
- `-RavenHumanSmoke` PASS, `-RavenGameplaySmoke` PASS, `-RavenHumanLifecycleSmoke` PASS (QA-режим с прежним набором/спавном).

### Дополнение (лампы и награда, 29.12.2026)

- Лампы: фонарь над входом и висячая лампа внутри (см. выше). Скриншоты `-RavenHunterCabinViewCheck` проверены глазами: тёплый свет над дверью освещает фасад, в интерьере горит лампа под потолком, видны лавка с пачкой сигарет, стены/пол читаемы; интенсивности 42 кд (вход) и 62 кд (интерьер).
- Награда за вход: `ARavenHunterShotgun` (6 в магазине + 60 в запасе, было 24 в запасе), фонарик, 3 сигареты.
- Прогоны после дополнения: `-RavenHunterCabinCheck` PASS (`loot=shotgun(6+60),cigarettes`, `collected=RavenHunterShotgun`, `reward=flashlight added=1`, `pass=1 ... reserve=60 flashlight=1 cigarettes=3`); `-RavenHunterCabinRelocateCheck` PASS (70.9→66.3→63.5→62.1 м, `reserve=60 flashlight=1`); `-RavenHumanSmoke` PASS; `-RavenGameplaySmoke` PASS; `-RavenHunterCabinViewCheck` — 2 скриншота.

### Дополнение 2 (вещи лежат внутри и подбираются на E, 29.12.2026)

- **При входе в домик вещи НЕ выдаются**: вход только переключает этап 1→2 (`RAVEN_HUNTER_CABIN entered=1`). Внутри лежат три находки `ARavenLootPickup`: дробовик `ARavenHunterShotgun` (6+60 патронов) на полу у входа, пачка из 3 сигарет на лавке и фонарик (стоит вертикально на лавке; визуал — корпус, головка, линза, ободок, хвостовик).
- **Подбор — существующим E** (`Interact` → `ToggleGrab` → `FindHoldableInReach` → `ARavenLootPickup::Collect`): предмет уходит в инвентарь (`RAVEN_LOOT collected=... slot=N`), находка удаляется из мира (`gone=1`). Если инвентарь полон — находка остаётся лежать (`RAVEN_LOOT not_collected reason=inventory_full`).
- Подобранное запоминается в `HunterCabinLootTaken[3]` (`RAVEN_HUNTER_CABIN loot_taken slot=N`): при пересборке тайла (уход дальше 5 тайлов и возврат) неподобранные вещи появляются снова, подобранные — нет.
- **Баг-фикс**: `ARavenLootPickup::BeginPlay()` теперь вызывает `Super::BeginPlay()` — без этого `ActorHasBegunPlay` навсегда оставался `BeginningPlay`, и `AActor::Destroy()` откладывался (находка не исчезала с карты). `BuildVisual()` вызывается после `Super` и перекрашивает материал корня.
- **Фонарик поставлен вертикально** (Pitch 90°, канонические (207,166), центр z=100 на лавке): лежащий плашмя тонкий предмет (3 см) не ловится сферическим свипом подбора (радиус 16 см) — сфера касается лавки раньше; вертикальный ловится уверенно.
- QA-фикстуры обновлены: `-RavenHunterCabinCheck` / `-RavenHunterCabinRelocateCheck` после входа проверяют, что награда НЕ выдана (`entered_only=1 ... shotgun=0 flashlight=0 cigarettes=0 pickups=3`), затем пошагово (`RunHunterCabinPickupFixture`) подходят к каждой находке, наводятся и подбирают её через `FindHoldableInReach` + `InteractGrab()` (тот же `ToggleGrab`, что по E), проверяя `gone=1`; итог `picked=3 errors=0 lootLeft=0 shotgun=1 reserve=60 flashlight=1 cigarettes=3`.
- В `BearOrManCharacter.h/.cpp` добавлен публичный `InteractGrab()` (вызывает приватный `ToggleGrab()`) — только для QA-фикстур подбора; игровой ввод не менялся. В `-RavenHunterCabinViewCheck` руки на скриншоте интерьера опускаются выбором пустого слота, чтобы телефон не загораживал лут.
- Прогоны: `-RavenHunterCabinCheck` PASS (`pass=1 ... enteredOnly=1 ... picked=3 errors=0`); `-RavenHunterCabinRelocateCheck` PASS (84.8→71.2→67.5 м, `enteredOnly=1`, `picked=3`, `reserve=60 flashlight=1 cigarettes=3 lootLeft=0 errors=0`); `-RavenHumanSmoke` PASS; `-RavenGameplaySmoke` PASS; `-RavenHunterCabinViewCheck` — скриншоты (в интерьере видны лампа, пачка на лавке, фонарик).

### Ограничения / заметки

---

# B-10 — медленный страх, спаун врагов рядом и видимо, агрессия по подходу/выстрелу (29.12.2026, DeepSeek)

Ветка `feature/gameplay`. Сборка `Bear_or_manEditor Win64 Development` — `Result: Succeeded`.

## Что изменено
- **Страх растёт намного медленнее**: `ABearOrManCharacter::FearPerSecond` 0.5 → **0.10**/с (с рабочим фонарём в руках ×0.90 ≈ 0.09/с, без ×1.10 ≈ 0.11/с; множители и логика страха/паники/сигарет не менялись). 0→80 (порог паники) ≈ 12–15 минут вместо ~2.5–3.
- **Спаун врагов** (`BearOrManCharacter::SpawnHumanEnemy` / `MaintainHumanEnemies`):
  - подспавн: радиус от игрока **18–32 м** (было 14.5–31 м) и первые 44 из 64 попыток — в переднем секторе ±60° от взгляда игрока **с открытой линией видимости** (`occluded=0`), чтобы игрок успел заметить фигуру; раньше, наоборот, спаун в открытом поле зрения запрещался; если в секторе места нет — запасные 20 попыток по любым углам;
  - стартовые NPC (этап 1 — один variant 0 впереди, 12.5–22 м, без преграды) — как раньше.
- **Агрессия людей** (`AHostileMan`, `AEnemyCharacter::ShouldStartChase/ShouldKeepChase/OnChaseEnded`):
  - видя игрока в радиусе зрения (`AggroRadius`: 23/17/20 м по вариантам), человек больше **не бросается в атаку** — может только наблюдать (`HoldBeforeChase`);
  - **нападает только если**: (1) игрок подошёл ближе `ProvokeRadius = 8.5 м` (в любой момент, независимо от того, видит ли его человек); (2) человек **услышал выстрел** — `GunshotHearRadius = 45 м` (больше радиуса зрения 17–23 м на всех вариантах); получив урон, враг тоже переходит в погоню (как раньше);
  - услышавшие выстрел преследуют, пока игрок в радиусе слышимости (+5 м запас), затем возвращаются к блужданию (`OnChaseEnded` сбрасывает флаг); `ABearOrManCharacter::NotifyWeaponFired()` (вызывается из `AFirearm::FireShot`) оповещает людей в радиусе слышимости, логи `RAVEN_GUNSHOT heard=N`, `RAVEN_HUMAN_HEAR variant=.. distanceM=.. hearRadiusM=45.0 sightM=.. alerted=1`;
  - базовый `AEnemyCharacter` (пассивный медведь / QA-медведь в GameplaySmoke) сохраняет прежнее поведение по зрению — хуки по умолчанию возвращают зрение в `AggroRadius`.
  - QA-совместимость: `-RavenHumanWatchCheck` (старый прогон «взгляд → погоня») и отладочный `-RavenLegacyEnemySightAggro` возвращают прежнюю агрессию по зрению; `-RavenHumanSmoke` (подход на 7 м < 8.5 м) проходит по новым правилам.
- **QA-фикстура** `-RavenEnemySensesCheck` (в `RavenHumanSmoke.cpp`; `SpawnTestEnemies` для неё подавлен): сцена на площадке Z=22000 — A в 12 м перед игроком, B в 30 м, C в 57 м; проверяет: нет агро по одному зрению (3.5 с, все Wander), подход к A на 6 м → A бьёт (HP 100→89), выстрел (`NotifyWeaponFired`) → B (30 м) слышит и бежит (768 см за 1.4 с), C (57 м) не слышит, `hearRadius > sight`.

## Проверено (Development Editor, `-game -windowed -ResX=1280 -ResY=720 -WinX=0 -WinY=0`)
| Прогон | Результат |
|---|---|
| `-RavenEnemySensesCheck` | `RAVEN_ENEMY_SENSES_CHECK pass=1 radiiOk=1 sightNoAggro=1 provoke=1 hearNear=1 hearFar=0 hearChase=1 movedCm=768 hearRadiusM=45.0 sightM=20.0 provokeM=8.5` |
| `-RavenFearLightCheck` | `RAVENWOOD_FEAR_LIGHT_QA complete pass=1 phases=4`, реальный темп 0.11000/с (без фонаря) при ожидании 0.11000 |
| `-RavenHumanSmoke` | `RAVEN_HUMAN_SMOKE PASS` (walk/run/attack/hit при подходе на 7 м < 8.5 м) |
| `-RavenHumanSmoke -RavenHumanWatchCheck` | `RAVEN_HUMAN_WATCH_SMOKE ... thenRun=1 thenHit=1 pass=1`, `RAVEN_HUMAN_SMOKE PASS` |
| `-RavenHumanLifecycleSmoke` | `RAVEN_HUMAN_SMOKE PASS` (`before=3 alive=6 dead=1 stayed=1 fallen=1`) |
| `-RavenGameplaySmoke` | `RAVENWOOD_GAMEPLAY_SMOKE PASS` |
| `-RavenStage=3` (обычный режим, 3-й этап для частого подспавна) | старт: 15.2/17.3/19.4 м `occluded=0`; подспавн: 29.5, 31.8, 29.5, 19.5, 19.9 м — все `occluded=0` |

## Ограничения / заметки
- Радиусы (см): `ProvokeRadius=8.5 м`, `GunshotHearRadius=45 м` — поля `AHostileMan` (`HostileMan.h`), правятся в одном месте; радиус зрения — прежний `AggroRadius` по вариантам (23/17/20 м, лог `RAVEN_HUMAN_SPAWN ... detect=`).
- Услышавший выстрел человек идёт к текущему положению игрока (существующий `MoveChase` без «последней известной точки»); если игрок убежал дальше ~50 м — теряет интерес.
- Одновременно слышат выстрел все люди в радиусе 45 м (на 3-м этапе это может быть до 7–10 человек) — они бегут на звук; это задумано, но при желании радиус можно уменьшить через `GunshotHearRadius`.
- Спаун в переднем секторе с проверкой видимости (до 44 попыток) может не найти место за 64 попытки в очень плотном лесу — тогда `SpawnHumanEnemy` вернёт false и подспавн повторится на следующей попытке этапа (не чаще интервала этапа).

- Домик — часть тайла стриминга: при уходе игрока дальше `RetainRadius` тайл выгружается вместе с домиком и лутом; при возврате тайл пересобирается (домик на том же месте; лут после входа не возрождается).
- В legacy-зоне вокруг спауна (±48 м) стриминговые тайлы не строятся, поэтому при переезде у спауна домик не может оказаться ближе ~50 м; при игроке дальше от спауна доступны дистанции от 16 м.
- Переезд не всегда удаётся с первой попытки: подходящая площадка под открытую избу ищется в срезе из 12 ближайших стриминговых тайлов (4 прохода по рельефу, 28 проб). При неудаче — повтор через 30 с (в игре: 60 с → 90 с → 120 с, другие тайлы/зерно; в фикстуре 8 с → 12 с → 16 с), затем запасной режим «в любом месте до 98 м». В 4 финальных прогонах переезд потребовал 1–3 попыток.
- Переезд пересобирает 2 тайла синхронно (старый + новый, ~10–20 мс на кадр) — один короткий хитч на попытку, пока домик не найден.
