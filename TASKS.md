# Совместный список задач

Статусы: TODO / IN PROGRESS / REVIEW / DONE. DONE только после проверки, а не только написания кода. Перед началом уточнить разделение с обоими участниками.

| ID | Команда | Ветка | Задача | Зона | Статус |
|---|---|---|---|---|---|
| A-01 | A / Codex | feature/forest | Проверить рельеф, UV земли, плотность леса, траву и лунный свет в последней версии. Исправлять наблюдаемые дефекты. | ForestGenerator, окружение Ravenwood | TODO |
| A-02 | A / Codex | feature/forest | Проверить генерацию редких изб и охотничьих вышек, лесных полян и рельефа при движении игрока. | ForestGenerator, окружение | TODO |
| B-01 | B / DeepSeek | feature/gameplay | Проверить модели NPC, спавн при движении, направление бега, сохранение тел после смерти. | EnemyCharacter, HostileMan, Enemies; общую часть согласовать | TODO |
| B-02 | B / DeepSeek | feature/gameplay | Проверить пассивных медведей, перемещение и интерфейс персонажа; убрать ошибки визуальной части. | EnemyCharacter, игровые механики | TODO |
| B-03 | B / DeepSeek | feature/gameplay | Страх теперь медленно растёт сам (0.5/с вместо спада); добавлены сигареты: стопка до 20, на старте 3 шт., ЛКМ в руках — затяжка (−25 страха, −1 сигарета), Q — выбросить. Общая зона BearOrManCharacter: UpdateFear, StartFire, выдача стартовых предметов таймером. Сборка Development Editor Win64 успешна, DeepForest запущена, использование сигарет проверено в PIE (лог RAVEN_CIGARETTE). PR #1. | Source/Bear_or_man/Cigarette.* (новые), Inventory*, BearOrManHUD.*, BearOrManCharacter.* (общая зона), TASKS.md | REVIEW |
| B-04 | B / DeepSeek | feature/gameplay | Исправлен запуск под UE 5.9: целевые шейдерные форматы SM6 для D3D12/D3D11 (без них «Отсутствуют настройки проекта»), r.LumenScene.SurfaceCache.AtlasSize=8192 (без этого переполняется атлас Lumen), убран StartupActions с импортом StarterContent.upack (файла нет в 5.9, контент уже в Content/StarterContent). Проверено запуском DeepForest без ошибок. PR #1. | Config/DefaultEngine.ini, Config/DefaultGame.ini (общая зона) | REVIEW |
| B-05 | Codex / DeepSeek | feature/forest + feature/gameplay | AR: мужские NPC, исправление коленей/корневого масштаба, материалы, три модели, скорость движения. Проверено UE5.9, подробности NPC_QA.md. | HostileMan.*, RavenHumanSmoke.cpp, Content/Ravenwood/Enemies, Game_Assets/09_Male_Enemies | DONE |
| B-06 | B / DeepSeek | feature/gameplay | Профилирование и оптимизация игровой части: реестр врагов вместо TActorIterator (HUD каждый кадр, обслуживание спавна, скученность), кэш локального игрока, throttled trace (удар 0.12 с, sight ~0.1 с с фазой, обход 0.30 с для дальних), тик движения дальних спокойных NPC 20 Гц, OnlyTickPoseWhenRendered для анимаций людей, SetPlayRate только при изменении; QA-пробник -RavenThreadStats и гард колеса в -RavenPerfCapture. Замеры (RTX 3060 Ti, FHD, seed314159): GameThread статик 3.00–3.02 → 3.03–3.05 мс, маршрут 3.7–4.1 мс, render thread 18–23 мс (GPU-bound) — измеримого прироста FPS/кадра нет, изменения безопасны; humansmoke/watch/lifecycle/gameplay PASS. Подробности GAMEPLAY_QA.md. PR #38. | EnemyCharacter.*, HostileMan.*, BearOrManHUD.*, BearOrManCharacter.cpp (общая зона), Build.cs (RenderCore), RavenThreadProbe.*, DEEPSEEK_START_HERE.md, GAMEPLAY_QA.md, TASKS.md | REVIEW |
| A-03 | Codex / DeepSeek | feature/forest | Разнообразие подлеска и природные группы грибов с отдельным RNG, проверкой стриминга и производительности. | ForestGenerator, растительность | IN PROGRESS |
| S-02 | Codex / DeepSeek | feature/forest + feature/gameplay | AR-I: сохранены B-03/B-04 и AR; D3D12 SM6 + Lumen + Atlas8192, CSM вместо VSM; добавлен SM5 fallback для D3D12, D3D11 остаётся SM5. RTX4060 FHD маршрут без override 60.97 FPS вместо 25.50; static65.25 с CSM. Подробности ENVIRONMENT_QA.md. Dusk/подлесок Capture4 exit0, проверены кадры. Перед merge проверить точное дерево. | Config/DefaultEngine.ini, ENVIRONMENT_QA.md | REVIEW |
| S-01 | Обе | main (интеграция через PR) | Проверить сборку UE5.9, запуск DeepForest, отсутствие конфликтов и производительность после объединения. | Общие файлы только после согласования | TODO |

## Перед началом работы

В задаче указать ответственного, точный список планируемых файлов, ветку и тест. Если требуется общая карта, конфиг или BearOrManCharacter, сначала договориться с другой командой. Не работать одновременно с одним бинарным ассетом.

Ссылки на PR и проверку добавлять в соответствующую строку или GitHub Issue. Новые задачи добавлять после согласования направления.

## DF — 27.12.2026, Codex

- DONE: UV-ремап старой охотничьей вышки, сохранил оригинальные 1104 triangles, bounds, коллизии и редкость POI; реальные проверки UE двух seed exit0. Исходники и тесты: [DF_FINAL_QA.md](Game_Assets/08_Rare_Landmarks/LookoutWood_DF/DF_FINAL_QA.md). Не трогать проверенную вышку полным импортом старого набора. FPS gain не заявлен.

## DG — 27.12.2026, Codex

- DONE: UV и годовые кольца закрытой/открытой избы; геометрия, вход, пол, шаги, коллизии и редкость POI сохранены. Реальные walk/audio и 2 seed exterior exit0. [DG_FINAL_QA.md](Game_Assets/08_Rare_Landmarks/CabinWood_DG/DG_FINAL_QA.md). Не откатывать старым полным импортом.
