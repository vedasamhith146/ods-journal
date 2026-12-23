# ODS Journal — Living Journal

[![Built in ODS Portal](https://img.shields.io/badge/Built%20in-ODS%20Portal-blue)](https://github.com/openclaw/openclaw)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)

A private, offline-first journaling system built for the ODS Portal ecosystem. Your thoughts stay on your machine—no cloud, no tracking, no compromises.

## Four Pure Private Pillars

### 1. Write Sanctuary
A calm, distraction-free writing page designed for deep focus. Track your mood with every entry, revisit verbatim quotes from your past entries through Memory Echo, and capture fleeting ideas instantly with the Quick Sparks modal. Import existing journal entries from `.txt` or `.md` files to bring your writing history into the sanctuary.

### 2. Auto-Updating Mind Model + Goal Fireworks
Your journal entries automatically feed a structured mind model with deduplicated Goals, Principles, Habits, Blockers, and Achieved Goals. The model updates continuously as you write, surfacing patterns and progress over time. When you achieve a goal, the system celebrates with continuous fireworks. Close Today instantly triggers streak milestones.

### 3. Grounded Mirror + 4 Lenses + Chat History
Ask natural questions about your mood, goals, habits, or any date range and get concise reflections strictly grounded in your actual entries—with clickable `[YYYY-MM-DD]` citation pills that jump straight to the source entry. Includes four Reflection Lenses (Emotional Patterns, Behavioral Loops, Goal Alignment, and Momentum & Focus) and local Past Conversations history.

### 4. Vault + Calendar Heatmap + Personal/Demo Switcher + Sovereign Exports
Multiple vaults (Personal, Demo) with instant switching. Calendar heatmap shows writing streaks at a glance. Export your entire journal as sovereign `.zip` or `.jsonl` files—your data, your format, your control.

## Five Offline Frosted-Glass Scenic Themes

Choose from five beautiful offline themes, each with frosted-glass aesthetics:

- **Forest** — Deep greens and earthy tones
- **Dawn** — Soft oranges and morning light
- **Aurora** — Northern lights in purple and teal
- **Alpine** — Cool blues and mountain whites
- **Christmas** — Festive reds with falling snow animation

All themes work completely offline. No external fonts, no CDN dependencies.

## Zero-Pip Architecture

**Pure Python 3 stdlib + SQLite FTS5 + vanilla HTML/CSS/JS**

- No package installation required
- 100% Airplane-Mode offline compatible
- Swap-safe with `ods/current` model
- SQLite full-text search built in
- No Node.js, no npm, no build step

## Quick Start

### Linux / macOS / WSL

```bash
./run.sh
```

The script auto-loads `LITELLM_KEY` from `$HOME/ods/.env` if present, then starts the server on port 5050.

### Windows

Double-click `run.bat` to launch. The script tries WSL first (Ubuntu), then falls back to native Python.

### Optional: Seed Demo Data

```bash
python3 seed_demo.py
```

Populates the demo vault with 14 realistic journal entries, approved & achieved Mind Model goals, and Quick Sparks. Never touches your personal vault.

### Run Tests

```bash
python3 -m unittest discover -s tests
```

All 7 test suites / 57 tests should pass.

## Hardware & Model Notes

**Tested locally on:**
- Windows 11 + WSL2
- RTX 4050 Laptop GPU (6 GB VRAM)
- ODS 3.0.0 with local Qwen3.5-4B runtime

**Built inside ODS Portal** using the open-weight `qwen/qwen4-35b-a3b` model (35B-A3B MoE, ≤ 180B parameters) connected via ODS Remote Model (NVIDIA NIM API), and verified to run 100% locally offline in Airplane Mode on the local `Qwen3.5-4B` runtime.

The journal runs comfortably on modest hardware. The local model handles journal analysis, pattern recognition, and conversational responses without cloud dependencies.

## Privacy & Sovereignty

Your journal is yours. All data lives in `data/vaults/` on your machine. The SQLite database, markdown entries, and configuration files are plain text—no proprietary formats, no lock-in.

Export anytime with the sovereign `.zip` or `.jsonl` export feature. Import back into any compatible system. Your thoughts, your data, your rules.

## License

Apache License 2.0 — see [LICENSE](LICENSE) for details.

Copyright 2026 ODS Journal Contributors