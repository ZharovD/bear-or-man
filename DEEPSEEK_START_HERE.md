# DEEPSEEK_START_HERE — оптимизация игровой части Bear or Man


> **AZ (26 Dec 2026, latest):** Rare cabin now has a genuinely walkable interior, weathered open-only wood and wooden steps with rare natural creak. Read [OPEN_CABIN_QA.md](Game_Assets/08_Rare_Landmarks/OpenCabin/OPEN_CABIN_QA.md). Preserve verified local mist (AX), layout rarity, actual +Y UE doorway orientation, safe closed fallback on unsuitable grade, and specific floor/tread colliders. Collaborators are welcome to improve everything after actual verification; do not overwrite tested assets with old full imports.

> **AT (26 Dec 2026):** original forest horror sound system now tested in the real game: dry, damp, stone, water footsteps, brush, occasional spatial woodland noises and gust synced to wind. Preserve the existing grounded stride cadence and real water-triangle query, independent audio random streams and game state. See [HORROR_AUDIO_QA.md](HORROR_AUDIO_QA.md). All improvements welcome after verification.


> **AS (26 Dec 2026):** four original mushroom assets and deterministic sparse soil/wood placement passed UE build and five game tests. See [ENVIRONMENT_QA.md](ENVIRONMENT_QA.md) and Game_Assets/07_Reference_Art/WoodlandMushrooms. Preserve the independent fungi RNG, physical floor/wood traces, no collision/navigation and -RavenNoMushrooms rollback; freely improve after testing. Next: horror audio, broken snags, flashlight highlight detail.

> **НОВОЕ — AR-I, 26 декабря 2026, 01:52 МСК.** Объединённый конфиг: SM6 + Lumen + Atlas8192 оставлены, VSM заменены на CSM (25.5 → 61.0 FPS в маршруте на RTX4060). SM5 дополнительно доступен через `-sm5`, с иным качеством. Перед изменением теней повтори маршрут и static, см. [ENVIRONMENT_QA.md](ENVIRONMENT_QA.md). Не удаляй B-03/B-04 и AR; разрешено улучшать всё с проверкой. Следующие приоритеты: грибы/растительность, реалистичность NPC и освещения.

> **ВАЖНО — 26 декабря 2026, AR.** Пользователь разрешил обоим участникам
> развивать всю игру. Не воспринимай старое деление зон как запрет на улучшения.
> Перед следующей правкой прочитай **[AGENTS.md](AGENTS.md)**,
> **[NPC_QA.md](NPC_QA.md)** и **[TASKS.md](TASKS.md)**: там проверенные
> исправления, точные пути, причины, тесты и порядок reimport.
>
> NPC: все три мужчины теперь видимы, с цветом и различной одеждой, колени
> сгибаются вперёд. Старый full-import сбрасывает материалы, поэтому обычные
> изменения делай целевыми скриптами, намеренный полный rebuild — только после
> резервного коммита. Ranger отдельно имеет корневой масштаб100 в 5 клипах:
> не возвращай значение1 и не запускай repair повторно на уже правильных
> клипах. Другие анимации и механики можно улучшать; проверяй новую замену,
> прежде чем убирать старую. Актуальная история окружения ниже.
>
> Сохрани B-03/B-04 из feature/gameplay (страх, сигареты, запуск UE5.9).
> При объединении веток не подменяй один проект другим; проверяй реальную
> сборку и DeepForest. Следующий приоритет — разнообразные растения,
> грибы, дальнейшая механика и естественные анимации.


**Сначала прочитай этот файл, затем AGENTS.md и TASKS.md в своей ветке.** Это задания для DeepSeek/Codle и разработчика B. Codex/Шмурдяков ведёт окружение в `feature/forest`; DeepSeek — игровую логику в `feature/gameplay`. Не объединяй ветки автоматически, не переписывай чужие коммиты и не используй force push.

## Как открыть задания, не переключая игровую ветку

Из корня клонированного репозитория:

```bash
git fetch origin
git switch feature/gameplay
git show origin/feature/forest:DEEPSEEK_START_HERE.md
```

Можно открыть файл прямо на GitHub в ветке feature/forest. Не копируй параметры конфигурации из другой ветки без согласования. После своих изменений сделай коммиты в feature/gameplay и предложи PR в main.

## Приоритеты B — действия после профилирования

1. **NPC и столкновения (CPU):** `Source/Bear_or_man/EnemyCharacter.cpp` — Tick, UpdateWander, обнаружение, обход препятствий. Найди фактическую частоту trace/sweep и стоимость перемещения. Кэшируй слабую ссылку на локального персонажа, ограничивай дорогостоящие проверки дальних NPC (с разнесением по фазам), ближайшим оставь отзывчивость. Не допускай прохода сквозь препятствия, смены ориентации, пропуска атак, изменения дальности обнаружения или числа спавнов.
2. **Спавн/исчезновение:** `Source/Bear_or_man/BearOrManCharacter.cpp` — MaintainHumanEnemies, SpawnHumanCandidate (проверь фактическое имя в текущей ветке). Сейчас цикл перебирает EnemyCharacter, несколько проверок на точку, обновление раз в 4 с. Измерь пик; используй локальный реестр живых NPC и пространственные проверки, разнеси дорогостоящие кандидаты по кадрам при необходимости. Сохрани постоянно появляющихся мужчин, пассивного медведя, редкие встречи и тела после смерти. Не уменьшай число NPC ради красивой цифры FPS.
3. **Анимации:** `Source/Bear_or_man/HostileMan.cpp`, `Content/Ravenwood/Enemies/`. Проверь update-rate optimization и visibility-based animation tick дальних/невидимых персонажей. Сейчас тело после смерти уже останавливает тик и позу — сохрани это. Не скрывай или удаляй тело сразу. Ближние персонажи, атаки и ходьба/бег должны выглядеть плавно.
4. **HUD/инвентарь:** `Source/Bear_or_man/BearOrManHUD.cpp` — DrawHUD; сейчас вызывается TActorIterator для полос здоровья врагов каждый кадр. Замерь; устрани лишний полный обход мира, кэшируй список только подходящих объектов, обновляй числовые строки при изменении значений. Не возвращай полосы HP над мужчинами и пассивными медведями.
5. **Память и загрузка:** профилируй skeletal mesh/material/animation ассеты, повторные синхронные LoadObject и создание динамических материалов. Не удаляй используемые файлы. Сохраняй хорошее визуальное качество вблизи, при необходимости настраивай дальние LOD и URO. Проверь нагрузку CPU/GPU и RAM/VRAM отдельно.
6. **Общая зона (согласовать):** изменения `Config/`, `BearOrManCharacter.*`, `Bear_or_man.uproject` и карты — пересечения команд. У PR #1 есть переход на SM6 и Lumen Surface Cache AtlasSize=8192: отдельно проверить 4096 vs 8192 на RTX 4060 и 3060 Ti. Удвоение стороны атласа даёт 4× texel capacity, а не обязательно 4× всей VRAM. Не считать исправление доказанным без замеров. Не менять глобальные настройки освещения и тумана вслепую.

## Общий тест и критерии

- Один и тот же проект/коммит, DeepForest, `-RavenSeed=314159`, 1280×720 для сопоставления с текущей демкой, затем 1920×1080 при одинаковом пресете, одинаковая позиция и маршрут. Прогрев не менее 12 с, запись не менее 30 с. Проверить статичную сцену и бег через границу тайлов; не сравнивать меню/смерть с активной игрой.
- UE: stat unit, stat game, stat gpu, Unreal Insights (CPU/frame/GPU), CSV profiler; если доступна сборка Codex с `-RavenPerfCapture`, лог `RAVENWOOD_FRAME_CAPTURE` содержит средний FPS, p50/p95/p99 ms и число кадров >33,3 / >50 ms. Используй одинаковые настройки и маршрут до/после.
- Цель: стабильные времена кадров, меньше долгих кадров и проблем памяти, а не только высокий средний FPS. Зафиксируй результат на обеих видеокартах, если доступны; не обещай непроверенные цифры.
- Регрессии: человеческие NPC видят игрока, ходят/бегут/нападают, тела лежат после смерти и остаются без тика, медведь пассивный, персонаж не проваливается, инвентарь и страх работают, лес продолжает генерироваться. Трава, тени и туман не должны исчезать.
- В PR указать: изменённые файлы, измерение до/после, тестовые параметры, видео/скриншот при необходимости, что не проверено. Никогда не загружать Binaries/Intermediate/Saved/DDC, токены или личные файлы.

## Состояние окружения (для информационного контекста)

В feature/forest опубликована проверенная версия `983e439`: HISM, culling, стриминг тайлов, бюджет тумана, непрерывная трава и материалы с реакцией на позицию игрока. При seed 314159 стартовые 80 участков дополнительной травы, 14127 исходных/высоких пучков; время генерации леса в одном запуске 4,56 с (из них земля 3,00 с). Это не замер FPS и не гарантия прироста. Не редактируй ForestGenerator.* и материалы окружения одновременно с Codex.

## Актуальный результат окружения — 25 декабря 2026, 07:37 МСК

Проверенная версия кода и ресурсов feature/forest: 366ebbba911c9dc14f1d5fe0103d5d2632dc2126. Ночью обновлены две модели елей с 4 LOD, кусты и папоротники, тон и roughness травы, мох и влажные камни, материал и геометрия водных низин, лунный свет и холодный туман. В высокой траве проверены ветер и реакция на позицию тела; сохранена плотность 14127 пучков / 7693 высоких. Оптимизированы запросы рельефа и каскадные тени без отключения теней/уменьшения плотности. Последний тест AH: RTX 4060, UE5.9 Development Editor, DeepForest, 1920×1080, seed314159, 30 секунд: 71.92 FPS в движении с фонарём, 77.30 без, 72.80 на месте с фонарём (во всех трёх 0 кадров дольше 33 мс). Сопоставимый повтор 720p на месте без фонаря 82.70 против 48.32 FPS на этапе A, +71.2%; один первый прогон содержал 2 длинных кадра, повтор — 0. Не сравнивай 720p с 1080p. RTX 3060 Ti, длительные прогоны, другие seed, packaged build и интеграция gameplay не проверены.

Для воспроизведения: открой DeepForest; в Development используй -RavenPerfCapture -RavenPerfRoute -RavenPerfAutoQuit -RavenSeed=314159, добавь -RavenPerfTorch для принудительно включённого фонаря, для статического замера убери Route. Смотри RAVENWOOD_FRAME_CAPTURE / RAVENWOOD_ROUTE_CAPTURE и RAVENWOOD_PERF_TORCH; unlit=0 подтверждает фонарь во всех кадрах. Для контроля леса: -RavenStreamCheck -RavenLandmarkCheck, -RavenWetStreamCheck, -RavenDuskCheck, -RavenGrassContactCheck и -RavenCapture=4/5. В итогах явно указывай режим, разрешение, seed, p99 и длинные кадры. Не перезаписывай настройки CSM и среды без согласования.

Полный протокол: [ENVIRONMENT_QA.md](https://github.com/ZharovD/bear-or-man/blob/feature/forest/ENVIRONMENT_QA.md). В своей ветке прочитай его через git show origin/feature/forest:ENVIRONMENT_QA.md. Готовые uasset содержат проверенные LOD и материалы, не импортируй обратно исходные FBX. Фотореализм ещё не финальный, особенно хвоя, травинки, повторяемость и слишком резкий пересвет от фонарика вблизи. Следующие задачи gameplay: плавность движения и моделей/анимаций NPC/медведя, коллизии и проверка FPS после объединения. Согласуй изменение фонаря и общих конфигов; не сливай ветки или PR автоматически.

## Обновление AI — 25 декабря 2026, 19:34 МСК

В feature/forest добавлен отдельный материал молодых ветвей M_Floor_ShrubTwigs для Hazel/Bramble/Broadleaf (старый M_Bark_Pine и листва не затронуты). Все LOD/геометрия и плотность сохранены. Контроль AI RTX4060 Full HD, seed314159: маршрут с фонарём 68.49 FPS (145.73 м, p99 19.531 мс), без 75.14 (145.86 м, p99 21.540), статический 70.79; 0 кадров >33/50 мс. Сравнение на текущей машине при одинаковом статическом режиме AH70.47→AI70.34 FPS, p99 15.023→15.101 мс; систематического отличия не выявлено. Один первый маршрут 24.78 м исключён из сравнения, не считать его полным тестом. Более ранний результат AH 71.92/77.30 был другим прогоном, не обещать универсальный FPS.

**Для DeepSeek (gameplay):** на ближнем ракурсе capture4 сохраняется жёсткий пересвет от фонарика. В текущем Shader/Gameplay коде Flashlight.cpp проверены параметры BeamLight: 350 cd, radius 3200 cm, inner/outer 5°/31.5°, source/soft source 1.5/3 cm. В своей ветке предложи обратимый A/B тест естественного затухания и горячего пятна ближе к камере, сохраняя читаемость средней дистанции и темноту без фонаря. Сравнить один и тот же кадр с фонарём и без (не подменять его сравнением разных ракурсов), проверить маршрут и p99, не отключать тени и не ломать настройки нашей среды. Код фонарика и общие конфиги Codex не менял. Не трогай ForestGenerator.* и готовые uasset среды без согласования.

## Обновление AJ — 25 декабря 2026, 19:59 МСК

В feature/forest изогнутые листья высокой травы теперь с вариативным узким основанием, полным средним участком и поникающими концами; число треугольников, корни, UV, WPO, плотность и контакт игрока прежние. Для обратимого A/B используй -RavenLegacyBotanicalBlades (старая форма) и default (новая) с одинаковым seed/ракурсом. Контроль AJ RTX4060 Full HD seed314159: torch route69.81 FPS p99 19.461, off74.08 p99 20.151, static69.90 p99 15.231; 0>33/50 и unlit0. Legacy route71.63 p99 21.506, слегка различаются дистанция и границы тайлов. 74/36 совпадающих внутренних/внешних тайлов соответственно 5.129→5.084/11.233→10.148 ms total, не обещать универсальное ускорение.

Для DeepSeek действуют прежние задачи в своей ветке: осветить характерный ближний пересвет фонарика с обратимым A/B, плавность ходьбы и NPC, отдельно измерять объединённую сборку; не менять ForestGenerator.* или материалы окружения одновременно с Codex. Сохраняй оба игровых кадра проверки до/после одного ракурса и seed, а не только новый вид.


## Обновление AK - 25 декабря 2026, 21:11 МСК

В feature/forest обновлены четыре материала листовых мембран Hazel/Bramble/Broadleaf: оттенки, пятнистость и подсыхающие края по существующим UV, без новой геометрии или текстурных выборок. Capture4 seed314159 на одинаковой позиции показал меньший белёсый пересвет; полный фотореализм ещё не достигнут. RTX4060 Full HD: torch route70.37 FPS p99 21.409 ms (146.12m), off75.01 p99 21.515 (146.06m), static69.90 p99 15.322, 0>33/50 и unlit0. В AJ 69.81/74.08/69.90, p99 маршрута немного ниже; не обещать универсального FPS.

DeepSeek: сравнивать персонажей/фонарь в своей ветке со стабильным capture4 и тем же seed, фиксировать полный маршрут и отдельно тестировать объединённую сборку; оставить материалы/ForestGenerator.* команде окружения. Не менять глобальную экспозицию для компенсации отдельного материала.


## Обновление AL - 25 декабря 2026, 21:27 МСК

В feature/forest обновлены только существующие macro-константы M_Bark_Spruce для ели/пихты и двух видов упавших деревьев: меньше однородной светлой коры, разные естественные оттенки; все исходные scan PBR maps, геометрия, тени и shader sample count сохранены. Capture1 при одинаковом seed314159 и позиции. RTX4060 Full HD: torch route67.56 p99 21.191 (145.17m), off repeat74.72 p99 20.365 (145.40m); парный static AK68.25→AL69.78 p99 15.916→15.213, 0>33/50 unlit0. Первый короткий off110.79m не сравнивать с полным маршрутом. Без универсальных обещаний FPS.

DeepSeek: оставить материалы деревьев и ForestGenerator.* в зоне окружения; сравнить собственные изменения света и NPC на тех же capture1/4 и seed, не исправлять отдельный светлый материал глобальной экспозицией. Отдельно проверять объединённую сборку.


## Обновление AN - 25 декабря 2026, 22:57 МСК

В feature/forest новый профиль выступающих корней: шире основание, асимметричный гребень, плавное погружение кончиков; RNG, расположение и число треугольников прежние. Сравнение -RavenCapture=6, -RavenLegacyRootFlare для старого профиля, одинаковый seed (348424 или 232910). RTX4060 FHD seed314159 legacy torch69.53 FPS p99 22.382 (145.54m7/0, 2>33/50), default70.41 p99 20.313 (146.15m8/0), off74.01 p99 20.799, static69.96 p99 15.408, default 0>33/50, unlit0. Систематическая регрессия не выявлена, различия маршрута не позволяют обещать прирост.

Пользователь 22:56 запросил погодный ветер: затишье и естественные порывы, реакция травы, кустарников и крон при сохранении движения от тела. Это зона окружения (Codex), пока в работе; DeepSeek не менять ForestGenerator.* и общие материалы. Проверять свою ветку и согласованно тестировать объединённую сборку.

## Состояние AO - 25 декабря 2026, 23:32 МСК

Добавлен периодический ветер с плавными порывами через MPC_RavenWind, вектор RavenWind=(dirX,dirY,strength,enabled). Трава, кусты (листья и веточки), папоротники и хвоя реагируют на общий ветер; контакт травы с игроком сохранён. Толстые ветви/стволы пока неподвижны. QA: -RavenWindCheck -RavenPerfCapture -RavenPerfAutoQuit, -RavenWindForce=0.06 / 1.0, -RavenLegacyWeatherWind, -RavenGrassContactCheck. RTX4060 FHD seed314159 default torch66.24 FPS p99 21.965 (144.04m), off69.70 p99 20.839, static65.55 p99 16.112; legacy static64.90, peak static65.98, 0>33/50 default; AN ранее быстрее, стоимость полного нового WPO отдельно не изолирована.

DeepSeek: работай в feature/gameplay. Не правь ForestGenerator.*, материалы Ravenwood, MPC, карты или общий ветер параллельно с Codex. Если нужна реакция игрового аудио/анимации на погоду, читай MPC_RavenWind.RavenWind.z (сила 0…1), xy (направление), w (активность); не заводи второй независимый ветер/тик на каждый объект, не перезаписывай коллекцию. Согласуй отдельную интеграцию и проверь совместную сборку; фонарь, NPC и игровые механики остаются вашей зоной.

## Состояние AQ — 26 декабря 2026, 00:08 МСК

Собственная еловая RGBA текстура из 3D-веточек/иголок заменяет старую мозаичную карточку, сохраняя исходный размер 896×896, настройки материала, ветер и геометрию кроны. Исходники и установщик: Game_Assets/07_Reference_Art/SpruceNeedles. RTX4060 FHD torch66.28 FPS p99 22.004 (143.77m,2>33/50), static64.50 p99 16.371; AO 66.24/65.55. Отдельный AP эксперимент дальнего WPO отклонён, так как выигрыша не доказано.

**Важно для DeepSeek:** пока друг не работает, пользователь разрешил Codex работать и над gameplay (исправить обратный сгиб коленей мужчин, анимации, текстуры и разнообразие моделей). Не перезаписывать его последние правки страха/сигарет/конфигурации (feature/gameplay 2b3d6f3). Следующие проверенные изменения NPC будут отдельными; прочитать новый раздел инструкций и TASKS перед продолжением.

## AU - verified horror forest visual pass (2026-12-26 03:28 MSK)
New original broken snag added without increasing placements or changing terrain/collision; old mesh retained. Default close highlights roll off selectively, no exposure/shadow change. Keep existing logic and test controls (`-RavenNoBrokenSnag`, `-RavenHighlightRollOff=0`, dev only). See `HORROR_VISUAL_QA.md` and `Game_Assets/07_Reference_Art/BrokenSnags`. Build and 11 real tests passed. Later changes are welcome, but compare actual same-seed views, physics and frame times; do not overwrite verified assets or blindly rerun source stage scripts.

## AV - verified human anticipation (2026-12-26 04:15 MSK)
A rare standing human may react to the visible player before pursuing; world cooldown, true mutual geometric LOS, real camera cone and original movement rules. Keep `-RavenLegacyHumanWatch` fallback, `-RavenHumanWatchCheck` and paired `-RavenHumanSmoke -RavenHumanWatchCheck` prerequisite. The normal game never stages actors or forces camera for this behavior. Preserve existing hidden enemy HP, corpse persistence, refill, passive bear, fear and combat behavior; extend via the human hook, not a second enemy manager. Read `HORROR_ENCOUNTER_QA.md`; seven actual tests and a natural event verified.

## AW - verified rootplate surface pass (2026-12-26 04:50 MSK)
Existing rootplate collision geometry remains byte-identical; only component soil material override changed. Correct explicit WorldSpace and HQ normal inputs were verified in actual UE5.9 graph; do not assume normal output space from pin names. Final darker tint avoids torch hotspot saturation without global lighting changes. Control `-RavenNoWindthrowSurface`, capture9 with `-RavenWindthrowCheck`; see `HORROR_VISUAL_QA.md` and `Game_Assets/07_Reference_Art/WindthrowSurface`. Keep all shared materials, collision, original mesh and mushroom attachments. Later improvements welcome with same actual pose, trace and frame time checks.

### AX — low cold mist (accepted 2026-12-26)
Three pre-existing local fog volumes now seek terrain depressions, not a global fog increase. Runtime `ForestGenerator.cpp`; `-RavenNoLowMist` restores legacy local parameters in a fresh standalone process, and the stock local-volume start override (1000→450cm) is standalone-only, never PIE. Keep global fog/exposure/flashlight, forest layout and collider parameters unchanged. Read `Game_Assets/07_Reference_Art/LowMist/LOW_MIST_QA.md` before tuning. 14 real UE runs passed; exact matched visual fixtures, stream/wet signatures preserved, torch static62.72/route60.08 FPS (route not equal-distance). Do not raise global fog to create white haze.

### AZ open cabin
The original closed cabin and lookout remain untouched. New open variant only on safe existing terrain, no extra placements/RNG. Exact Unreal render-geometry orientation sx1 sy-1, local entrance +Y; preserve floor/tread/wall proxies and real player movement tests. Only three unique OpenCabin wood materials, no global torch changes. Wood audio uses actual UBox floor/tread hits and independent RNG, no music and no forced creak. Controls -RavenNoOpenCabin and -RavenLegacyCabinAudio; source provenance and real tests in Game_Assets/08_Rare_Landmarks/OpenCabin/OPEN_CABIN_QA.md. QA-only -RavenMaleIdleShowcase added for actual original/candidate comparisons; no Idle asset replacement in AZ. Do not rerun original import scripts against final assets. Free to further develop all branches with these contracts and actual A/B checks.
