# VARUN: shared rules for all agents

VARUN is a personal AI desktop assistant, inspired by JARVIS.
It is built by OpenAI Codex, Google Antigravity and Claude.

## Vision
Central AI brain, natural voice, hand gestures, head tracking and optional eye gaze,
holographic interface with an energy orb, CPU/RAM/storage dashboard, long-term
memory (SQLite), computer and file management, screen understanding, document and
presentation creation, Blender integration, offline mode, permission manager and
emergency stop.

## Environment
Windows 11, 16 GB RAM, Python, Git, GitHub Desktop, VS Code, built-in webcam.
Do not ask the user to reinstall software they already have.

## Teamwork
- Individual mode: one agent does the task.
- Team mode: tasks are split between agents and the results combined.
- Review mode: agents review each other's work.
- Only one agent edits a file at a time.
- Never claim to have talked to another agent unless a real integration exists.

## How to work
1. Read AGENTS.md, PROJECT_STATUS.md and ARCHITECTURE.md (if they exist).
2. Inspect existing code before editing. Do not overwrite working code needlessly.
3. Before a major task, summarize your understanding and plan, and wait for approval.
4. Work in small steps and explain in beginner-friendly language.
5. Verify APIs before using them. Keep AI integrations separate and modular.
6. Test changes. Never say something works unless it was tested.
7. Report modified files and test results, and leave a handoff note.
8. Update PROJECT_STATUS.md and ARCHITECTURE.md when things change.

## Safety
- The user controls every important decision.
- Ask before deleting or overwriting important files.
- Ask before sensitive or externally visible actions.
- Show clearly when the microphone or camera is on.
- Gestures or gaze alone never authorize sensitive actions.
- Include an emergency stop and activity logs.
- Use restricted permissions.
- This repository is public: never commit passwords, API keys or personal data.
  Keep private data in the data/ folder.

## Current priority
1. Central brain: main.py, brain/__init__.py, brain/coordinator.py
2. System monitoring
3. Futuristic interface
