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

### Prerequisites
- **ODS (Osmantic Deployment System)** running locally (`ods/current` served on `http://localhost:4000/v1`)
- **Python 3.10+** (standard library only — **zero `pip install`**, zero `npm`, zero build step)

---

### Windows (PowerShell + WSL2 Ubuntu)

1. **Open PowerShell and clone the repository:**
   ```powershell
   git clone https://github.com/vedasamhith146/ods-journal.git
   cd ods-journal
   ```

2. **(Optional) Seed the Demo vault** with 14 sample journal entries, approved & achieved Mind Model goals, 3 Quick Sparks, and 4 sample Mirror conversations *(never touches your Personal vault)*:
   ```powershell
   wsl -d Ubuntu -- python3 seed_demo.py
   ```

3. **Launch the app** *(works 100% offline in Airplane Mode once ODS is running)*:
   ```powershell
   .\run.bat
   ```
   *(Or simply double-click `run.bat` in File Explorer. It automatically detects WSL Ubuntu, runs `./run.sh`, auto-loads `LITELLM_KEY` from `$HOME/ods/.env`, and falls back to native Windows Python if WSL is not installed.)*

4. **Open in your browser:**
   Go to **http://127.0.0.1:5050**
   - To explore the seeded sample data, open the **Vault** tab and click **Demo**.
   - Press **`Ctrl + C`** in PowerShell to stop the server cleanly.

---

### macOS & Linux

1. **Open Terminal and clone the repository:**
   ```bash
   git clone https://github.com/vedasamhith146/ods-journal.git
   cd ods-journal
   ```

2. **(Optional) Seed the Demo vault** *(never touches your Personal vault)*:
   ```bash
   python3 seed_demo.py
   ```

3. **Launch the app** *(works 100% offline in Airplane Mode once ODS is running)*:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```
   `run.sh` automatically loads `LITELLM_KEY` from `$HOME/ods/.env` if present and starts the local server on port `5050`.

4. **Open in your browser:**
   Go to **http://127.0.0.1:5050**
   - To explore the seeded sample data, open the **Vault** tab and click **Demo**.
   - Press **`Ctrl + C`** in Terminal to stop the server cleanly.

---

### Optional Environment Overrides
ODS Journal connects to `http://localhost:4000/v1` using `ods/current` by default. You can point it at any local OpenAI-compatible endpoint if desired:
```bash
export ODS_BASE_URL="http://localhost:4000/v1"
export ODS_MODEL="ods/current"
export LITELLM_KEY="your-local-key"   # auto-loaded from $HOME/ods/.env by run.sh
```

### Run Tests

- **macOS / Linux / WSL:**
  ```bash
  python3 -m unittest discover -s tests
  ```
- **Windows (PowerShell via WSL):**
  ```powershell
  wsl -d Ubuntu -- python3 -m unittest discover -s tests
  ```

All **7 test suites / 57 tests** should pass.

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