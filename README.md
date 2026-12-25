# bear-or-man

> **РАЗРАБОТЧИКИ / DEEPSEEK — НАЧНИТЕ ЗДЕСЬ:** [AGENTS.md](AGENTS.md), [DEEPSEEK_START_HERE.md](DEEPSEEK_START_HERE.md), [NPC_QA.md](NPC_QA.md). Оба участника могут развивать всю игру; сохраняйте проверенные системы и дорабатывайте их с тестами. Этап AR: исправлены колени, масштаб и материалы трёх NPC. AR-I: проверка объединения с B-03/B-04; Lumen сохранён, VSM заменены каскадными тенями, маршрут 25.5 → 61.0 FPS. Подробнее [ENVIRONMENT_QA.md](ENVIRONMENT_QA.md).


Unreal Engine 5.9 C++ forest horror prototype.

## Project structure

- Bear_or_man.uproject — open this project in Unreal Engine 5.9.
- Source/ — C++ gameplay, NPCs, forest generation, inventory, HUD and effects.
- Content/ — Unreal maps and assets; main map: /Game/Ravenwood/Maps/DeepForest.
- Config/ — project and input settings.
- Game_Assets/ — original editable Blender models, texture sources and import tools.

## Setup

1. Clone the repository. Install Unreal Engine 5.9 and Visual Studio C++ Build Tools with Windows SDK.
2. Open Bear_or_man.uproject and let Unreal rebuild the project modules if required.
3. Open DeepForest and press Play. F toggles the flashlight.
4. Before working, pull the latest files; use a feature branch for independent changes. Avoid editing the same binary Unreal asset concurrently.

Binaries, Intermediate, Saved, DerivedDataCache and local IDE files are excluded intentionally. Unreal recreates them.

## Team workflow

- `feature/forest`: environment, terrain, vegetation, lighting, and rendering/streaming optimization (Codex).
- `feature/gameplay`: characters, NPCs, mechanics, animation, and gameplay optimization (DeepSeek).
- `main`: integration through reviewed pull requests. Fetch before starting; do not overwrite another branch or edit the same binary asset concurrently.

The environment branch has passed UE5.9 Development Editor builds and real DeepForest playtests. See [ENVIRONMENT_QA.md](ENVIRONMENT_QA.md) for seed, resolution, frame times, collision checks and known limitations; the latest verified environment checkpoint is AQ (original spruce needle atlas, comparable FPS) after AO: intermittent weather wind with smooth gusts, coherent grass/shrub/fern/needle response and preserved player grass contact, after AN root buttresses, AL bark, AK leaf pigment and AJ grass silhouettes. RTX 4060, 1920x1080, seed 314159: default 66.24 FPS moving with flashlight, 69.70 without, 65.55 stationary with flashlight; no frames over 33 ms in these default tests. Legacy wind route 65.46 FPS, stationary 64.90; forced peak stationary 65.98. AN earlier measured 70.41/74.01/69.96, so the complete WPO cost is not isolated; this is a visual feature, not a verified FPS gain. The repeat stationary 720p flashlight-off test achieved 82.70 FPS versus 48.32 FPS at checkpoint A (+71.2%). AQ measured 66.28 FPS torch route / 64.50 stationary; no proven speedup. Full photorealism is still a work in progress. RTX 3060 Ti, longer sessions, packaged builds and integration with the gameplay branch still need separate testing.

For the other developer and DeepSeek, read [DEEPSEEK_START_HERE.md](DEEPSEEK_START_HERE.md), [AGENTS.md](AGENTS.md), and [TASKS.md](TASKS.md). If working on a different branch, use `git show origin/feature/forest:DEEPSEEK_START_HERE.md` and `git show origin/feature/forest:ENVIRONMENT_QA.md`.
