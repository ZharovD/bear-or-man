# bear-or-man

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

Current source snapshot contains experimental fixes for NPC visibility and respawning, passive bears, landmarks, terrain UV and cosmetic shot particles. The latest rebuild was interrupted by a disconnected development PC; this snapshot has not passed a full build/playtest yet.
