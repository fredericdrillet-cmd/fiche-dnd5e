# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

D&D 5e character sheet & generator, entirely in French (code comments, UI strings, data, docs, commit messages). A PyQt6 desktop app (Windows exe) over a UI-independent rules engine, plus (v55) a multiplayer web app in `web/` (FastAPI + WebSockets + Firestore, deployed on Render — see `README_WEB.md`). The former Flask web app was removed in v53 (commit 4d36be7); its engine façade was restored as `web/dnd_engine.py` and `web/levelup.py`.

## Commands

```bash
pip install -r requirements-desktop.txt   # desktop (PyQt6)
python main.py                            # desktop app
python main.py --check                    # load/validate all JSON in data/ without opening the UI
python -m unittest discover tests         # full suite (~900 tests, ~2,5 min); no PyQt6 or display needed
python -m unittest tests.test_v53_retours   # one module
python -m unittest tests.test_v53_retours.HarmonisationEquipementTests   # one class
python build_executable.py --simulation   # show the PyInstaller command (real build is Windows-only)
pip install -r requirements.txt           # web app (FastAPI, firebase-admin)
STORAGE_BACKEND=memory TABLE_CODE=test uvicorn web.main:app --reload   # web app without Firebase
python -m unittest tests.test_v55_web     # web API tests (memory storage; skipped if FastAPI is missing)
```

CI (`.github/workflows/build-exe.yml`) runs `build_executable.py` on Windows when triggered manually (`workflow_dispatch`, only when the user asks for an exe): it runs the tests, then builds `dist/Fiche_Personnage_DnD5E.exe` — failing tests block the build.

## Architecture

- **`core/`** — pure rules logic, **no UI dependency**. `Database` (`data_loader.py`) loads, repairs (e.g. missing commas between objects) and cross-links every JSON in `data/`. `Character` (`character.py`) is a plain dataclass holding only user state + JSON save/load — no rule calculations. `Engine(db, char)` (`engine.py`) computes all derived values and exposes business commands; it is assembled from many mixins (`class_actions`, `combat_flow`, `levelup`, `turn`, `equipment`, `invocations`, `spell_swap`, `magic_gear`, …), so a feature usually lives in its own `core/*.py` mixin. Automatic effects of feats live in `core/feat_effects.py` (registry `REG` keyed by base name + edition) and of class features in `core/class_auto.py`; player choices for both go through `option_sets()` (keys `don:<feat>:<choice>`). Activatable class/subclass features are tiles: `core/class_tiles.py` (`TILES`) plus `core/class_tiles_mains.py` (v53: each tile names its `capacite`; `NO_TILE` lists features covered elsewhere, with the reason); `core/feature_tiles.py` is only a fallback generator and a test requires it to produce nothing — a new active feature needs a hand-written tile (and a drawing in its `FORMULES`). Saves imposed on a target by class features (tiles, maneuvers, Channel Divinity options, on-hit effects) are described in `core/save_effects.py` (DC stat, failure / success effects, `@2024` variants); a test requires every tile with `js` to have an entry there. `@memo` methods cache only inside `with engine.batch():`. `Engine.normalize()` migrates old saves (renamed races/subclasses, see `NAME_MIGRATIONS`/`RACE_RENAMED`) and must keep old saves loadable.
- **`ui/`** — PyQt6 desktop, roughly one file per tab, `main_window.py` wires them. Only the visible tab is recalculated. `ui/theme.py` is pure Python (no Qt import); theme colors are `Theme` fields injected into one stylesheet, and tests audit WCAG AA contrast (≥ 4.5:1) of every theme.
- **Desktop-only v48–v51 features** (`core/creation.py`, `core/class_guide.py`, `ui/creation_wizard.py`, `ui/class_guide_panel.py`, `ui/spell_inspector.py`): BG3-style level-1 creation wizard, class guide, and a *Mode guidé* (default; locks class/level/name edits, changes go through « Niveau supérieur ») vs *Mode libre* (Options).
- **Editions & table rules (v52)** — `core/editions.py` (modes `2014` / `2024` / `libre`, `filter_items`, `badge`, `EditionCatalog` over `data/editions/*.json`, cross-edition multiclass spell slots) and `core/house_rules.py` (registry `RULES`, per-mode defaults). State lives in the character: `edition_mode`, `regles_optionnelles`, `edition` on each class entry; old saves get `HR.LEGACY` (pre-v52 behaviour). Gate optional mechanics with `Engine.rule_active(key)`. `data/editions/` is the 2014+2024 reference set (`Database.editions`); `core/edition_import.py` merges it into the loaded database at startup (missing 2014 content + all 2024 spells/feats/backgrounds/species, 2024 name collisions suffixed " (2024)"; `data/*.json` is never rewritten). One edition per sheet: a `2024` sheet sees `Database.view_2024()` (`EditionView`: 2024 classes/subclasses built by `build_classes_2024()`), because `Engine.db` is a property chosen from `ch.edition_mode` — use `self.db` (never a stored base db) and `Engine.subclass_level()` / `martial_arts_die()` / `table_row()` instead of the 2014-only tables in `rules.py`. Filter player choices with `Engine.race_options()` / `background_options()` / `feat_options()` / `available_spells()`. See `ARCHITECTURE_EDITIONS_v52.md`.
- **`web/`** (v55) — multiplayer web app. `dnd_engine.py` is the only bridge to `core/`: each `op_*` of `Controller` mirrors a desktop UI handler and `build_sheet()` computes the displayed sheet; `rolls.py` builds every roll from the engine's `*_spec()` methods (never in JS). Characters live in Firestore `characters/{id}` (save format + `_meta.rev`), chat in `chat_logs`; `state.py` serialises updates per character and applies ops to the latest revision (Firestore transaction checks `rev`). No Firestore listeners or polling (Spark quotas): realtime goes through `realtime.py` WebSockets (single Render instance). Never write to local disk; secrets only via env (`FIREBASE_CREDENTIALS_JSON`, `TABLE_CODE`) or the git-ignored `firebase-key.json`. Front end: vanilla JS, three layouts (desktop / mobile / detached) in `static/css/app.css`.
- **`data/`** — editable JSON database. Files are recognised by **content**, not filename. `Sorts_Listes.json` and `Bonus_Raciaux.json` are project additions (spell class lists, racial bonuses/subraces). Images in `data/images/`.
- **`tools/`** — one-off/idempotent data generators and fixers that rewrite `data/*.json` (e.g. `apply_class_texts.py` applies `tools/class_texts/<classe>.py` descriptions; `build_spell_lists.py`, `split_magic_items.py`, `audit_regles.py`). Many support `--check`.
- **Paths** — always go through `core/paths.py`: `get_resource_path()` for read-only resources (works from source and from the PyInstaller `_MEIPASS` bundle), `user_data_dir()` / `working_copy()` for anything written (settings go to `%APPDATA%\Fiche_DnD5E` or `~/.dnd5e_fiche`). Never write next to bundled data.

## Tests

- `tests/qt_stub.py` installs a fake PyQt6 so UI code (construction, refreshes, handlers) runs headless; it checks Python logic, not the real Qt API. UI tests call `qt_stub.install()` before importing `ui.*`.
- Tests are grouped by release (`test_vNN_*.py`); the project version history is documented in `RAPPORT_*_vNN.md` reports and `README.md` ("Nouveautés vN"). `AUDIT_REGLES.md` lists known structural deviations from official rules.
