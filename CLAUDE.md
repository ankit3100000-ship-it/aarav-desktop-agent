# AARAV: instructions for Claude Code

Local-first personal AI companion for Windows 11. The owner is a beginner in Python: explain
decisions simply (Hinglish is welcome) and work in small, tested steps.

## Commands
- Set up: `uv sync` (Python 3.13; never touch the system Python 3.14)
- Run: `uv run aarav-app` (window) or `uv run aarav` (terminal)
- Fast tests: `uv run pytest`
- Real-model tests: `uv run pytest -m live`
- Voice check (no mic, no sound): `uv run python scripts/voice_check.py`
- Quality and speed check: `uv run python scripts/quality_check.py [model]`

## Rules
- No paid APIs, Docker or WSL without the owner's approval.
- Follow `docs/development-roadmap.md`; do not start a later phase early.
- Create a module only when its phase begins. No placeholder files.
- Model settings belong in `config/default-settings.yaml`, not in code.
- The model never executes commands directly (`docs/security-model.md`).
- Never report a test or action as successful unless it ran and succeeded.
- Do not mix this project with FINCRIME INTELLIGENCE OS or CYBERSHIELD INDIA.

## Known trap
Windows long paths are disabled on this laptop. In a deeply nested folder, `.venv` files can
pass 260 characters and imports such as pytest fail. Keep the project in a short path.
