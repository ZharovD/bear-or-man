# Bear or Man — AI_HANDOFF

Общий короткий журнал передачи работы между Codex и DeepSeek. Оба агента — равноправные участники одного проекта. Подробные правила: [AGENTS.md](AGENTS.md); очередь: [TASKS.md](TASKS.md); подробные результаты и ссылки на исходники: [DEEPSEEK_START_HERE.md](DEEPSEEK_START_HERE.md).

## 1. Проект и правила совместной работы

- Unreal Engine 5.9, C++, оригинальные ассеты Blender/FBX, уровень DeepForest. Репозиторий ZharovD/bear-or-man. Существующие main, feature/forest и feature/gameplay; не создавать отдельный проект или ветку синхронизации, не удалять ветки и не делать force push.
- Перед работой: git fetch origin, git status -sb; сверить свежие коммиты и прочитать этот файл, AGENTS, TASKS и тематический QA. Не затирать незакоммиченные правки другого участника.
- Взять конкретную задачу: записать ответственного, ветку, базовый коммит и затрагиваемые файлы в TASKS или согласованной записи ниже. Не изменять один и тот же .uasset/.umap или общий C++ файл параллельно. Если зоны пересекаются — сначала согласовать последовательность.
- Уже принятые решения менять только при понятной причине и с сопоставимыми тестами, не по принципу «другая нейросеть сделала — перепишу». При противоречии сохранить рабочий вариант, описать обе альтернативы, проверить результат и согласовать решение. При конфликте с пожеланиями пользователя приоритет у его последнего явного решения.
- После задачи обновить этот журнал и TASKS перед коммитом: что именно сделано, точные пути/коммит, реальные проверки, известные проблемы и следующий шаг. Не отмечать DONE без подтверждённых проверок. В main объединять проверенное через PR; затем сверять деревья и актуальность остальных существующих веток.

## 2. Последний проверенный игровой снимок

- DD, 27.12.2026. Локальный исходный игровой коммит: b1569610abac343acd1de4257e82420d2f326247, дерево: 221611ea7474814f3e086fb751fd7aaf16f54ad4. На GitHub этот игровой снимок проверен в feature/forest, коммит 5417fecc8ba19d97daf70da1ed416d598f2f5c06, все 271 изменённый файл совпали побайтно по Git. Последующие документные коммиты не меняют игровые ассеты. Перед началом всегда проверяйте текущее состояние GitHub, а не только эти исторические хеши.
- Последний активный участник: Codex/ChatGPT. Изменения CV–CZB: куртка/карманы, кисти и манжеты трёх NPC, сохранены скелеты и анимации. Источники и отчёты: Game_Assets/09_Male_Enemies/TravelerPockets_CV, TravelerHands_CW, CraftsmanHands_CX, RangerHands_CY, TravelerCuffs_CZ, CraftsmanCuffs_CZA, RangerCuffs_CZB.
- DA: молодые ели; DB: модель медведя, шерсть и морда; DC: материалы лещины; DD: визуальный скелет пассивного медведя, ходьба/покой. Исходники и тесты: Game_Assets/07_Reference_Art/JuvenileSpruce_DA, BearVisual_DB, HazelSurface_DC, BearRig_DD. Рабочие ассеты: Content/Ravenwood/ReferenceArt. Изменены ForestGenerator.cpp/.h и EnemyCharacter.cpp/.h. Существующие взаимодействия, коллизии и поведение не менялись при визуальной интеграции DD.
- Самостоятельный Windows Development билд DD проверен без редактора, Full HD RTX 4060: 63,4 FPS на одном контрольном запуске. Это результат конкретного теста, не гарантированная частота кадров на каждом ПК. Проверка анимаций медведя отдельно пройдена. Подробные отчёты хранятся рядом с исходниками.
- Известные направления улучшения: реализм растительности и силуэтов, разнообразие страшного леса, детализация персонажей и визуальных предметов, оптимизация при сохранении качества; не считать их законченными.

## 3. Журнал принятых решений

- Лес — густой, тёмный и холодный, фотореалистичный хоррор; фонарь локальный, туман даёт глубину, а не сплошную светлую пелену. Разные биомы, естественный рельеф, без фиксированной тропы или видимого края генерации.
- Растительность: высокие деревья и трава, редкие ветер/порывы и реакция на игрока. Сохранять независимые генераторы случайности, реальные коллизии рельефа и водные проверки.
- Изба и вышка редкие, изба проходимая; сценарий радиосвязи необязательный, не навязывать маршрут. Тревожные звуки и встречи редкие, не спамить скримерами или музыкой.
- NPC отличаются внешностью и движением. HP хранится внутренне, без полос над головой; тела остаются. Пассивный медведь не атакует. Визуальные модели игровых предметов и рук не должны нарушать утверждённые положения и поведение.
- Тестировать реальные Unreal-сцены, контрольные seed/маршруты, скриншоты до/после и FPS при сопоставимых условиях. Не ухудшать качество ради неподтверждённой оптимизации.

## 4. Следующий шаг / передача

- Статус DD: опубликован и проверен во всех трёх существующих ветках, включая общий журнал решений; дерево cfe6c3d9b5afa3c13406360c9c023759c49ce23a. Не начинать конкурирующие правки, пока актуальное состояние веток не подтверждено.
- После синхронизации: выбрать одну небольшую проверяемую доработку страшного леса или оптимизации, зафиксировать зону и провести сравнительный тест. Другой участник может параллельно взять непересекающуюся задачу из TASKS. Не назначать себе чужую активную задачу.
- Формат следующего обновления: дата/агент | задача и зона | базовый коммит | изменённые пути | проверка и результат | открытые вопросы/решения | следующий шаг/ответственный. Принятые решения не удалять без записи причины.

## 27.12 14:00 MSK | Codex | DF: визуальная доработка редкой вышки (DONE)
- Base: 4f1518bcb5016e028709617a5b1a41edf1eadbc7; remote main/forest/gameplay all tree cfe6c3d9b5afa3c13406360c9c023759c49ce23a at fresh fetch.
- Scope: only SM_Raven_HunterWatchtower visual geometry/materials and a new isolated source/QA directory under Game_Assets/08_Rare_Landmarks. Keep cabin, placement, radio, route, collision, physics and gameplay unchanged. Avoid shared C++/material changes. Control and candidate via actual UE landmark screenshots and reload/trace QA. No publication before validated.

- Результат DF: 308 граней балки/брёвен/ступеней, правильное направление волокон, убраны поперечные полосы, крыша и геометрия без изменений. UE import и реальные проверки 2047931393 и 314159 exit0; 4 коллизии вышки, закрытая/проходимая изба 1/10 коллизий. Только один игровой ассет изменён. [DF_FINAL_QA.md](Game_Assets/08_Rare_Landmarks/LookoutWood_DF/DF_FINAL_QA.md). Нет заявления об ускорении FPS.
- Следующее: выбрать отдельную проверяемую доработку страшного леса; не перезаписывать вышку/избу совместным старым импортом. DF опубликован и проверен во всех трёх ветках, PR34/35, дерево d4da0c18aecc604b225eaab012edcb2feda56e2b.

## 27.12 14:30 MSK | Codex | DG: древесина заброшенной избы (DONE)
- Base: a1a6aafcefe77baad73a8f43f8363e258f9cd8c0; fresh Git verification all three branches tree d4da0c18aecc604b225eaab012edcb2feda56e2b, PR34/35 complete.
- Scope: only visual UV of SM_Raven_AbandonedCabin and SM_Raven_AbandonedCabin_Open, plus dedicated original aged endgrain texture/material for their endgrain slot; no shared material/code edits. Preserve exact geometry, entry orientation, 10/1 runtime boxes, interior floor/bench, footsteps, rare placement and radio objective. Use previous DF exterior actual seed captures as control, plus fresh cabin walk/interior/audio control. No publication before validated.

- Результат DG: 872/1020 боковых граней закрытой/открытой избы и 136/138 спилов, правильное направление древесины, отдельная состаренная текстура годовых колец V2. Точная позиционная CRC треугольников обеих моделей, 6096/6552, размеры/ориентация/коллизии прежние; walk+audio и оба seed exterior реально exit0. [DG_FINAL_QA.md](Game_Assets/08_Rare_Landmarks/CabinWood_DG/DG_FINAL_QA.md). Не трогать проверенные вход, пол, редкие POI или совместные старые материалы. Нет заявления об ускорении FPS.
- Следующее: выбрать отдельную доработку страшного леса; синхронизация принятой DG после коммита.

## 27.12 17:00 MSK | DeepSeek | B-06: профилирование и безопасная оптимизация игрового потока (REVIEW)
- Base: 886b119 (свежий feature/gameplay после DD..DG); rebase наших 4 коммитов поверх, дерево рабочее, конфликтов с DD/DB нет (реестр и кэш игрока в EnemyCharacter совмещены с ActivatePassiveVisualDD/DB-визуалом).
- Scope: `EnemyCharacter.*` (реестр врагов GetAllEnemies, кэш локального игрока, проверка достижимости удара раз в 0.12 с, обход в MoveChase 0.30 с для дальних >28 м, тик движения дальних спокойных NPC 20 Гц >60 м), `HostileMan.*` (кэш sight-trace в CanDetectPlayer ~0.1 с со своей фазой, `OnlyTickPoseWhenRendered` для анимаций людей, SetPlayRate только при изменении), `BearOrManHUD.cpp` (полоски HP по реестру вместо TActorIterator каждый кадр), `BearOrManCharacter.cpp` (MaintainHumanEnemies/SpawnHumanEnemy/QA-счётчик по реестру; QA-гард колеса в `-RavenPerfCapture`), `Bear_or_man.Build.cs` (+RenderCore), новые `RavenThreadProbe.*` (QA-пробник `-RavenThreadStats`), `GAMEPLAY_QA.md`, `TASKS.md`, `DEEPSEEK_START_HERE.md`.
- Проверка: сборка Development Editor Win64 Succeeded (после rebase тоже). RTX 3060 Ti, `-game` DeepForest, 1920×1080, seed 314159, 12 с прогрев + 30 с замер, `-RavenPerfCapture -RavenPerfTorch -RavenThreadStats`: GameThread статик 3.00–3.02 → 3.03–3.05 мс (без изменений), маршрут 3.7–4.1 мс; RenderThread 18–23 мс → кадр GPU/render-bound; прироста FPS нет и не заявляется. Smoke: `-RavenHumanSmoke`, `-RavenHumanLifecycleSmoke`, `-RavenHumanWatchCheck`, `-RavenGameplaySmoke` — PASS. Подробности и таблицы: [GAMEPLAY_QA.md](GAMEPLAY_QA.md).
- Открытые вопросы: общие файлы `EnemyCharacter.*` и `BearOrManCharacter.cpp` изменены — учитывать реестр/кэш при следующих правках; `OnlyTickPoseWhenRendered` не влияет на тела после смерти (HandleDeath возвращает AlwaysTickPoseAndRefreshBones). Реальный запас FPS на FHD — рендер/GPU (зона forest/Codex), нужно согласование. PR #38 (feature/gameplay → main).
