# Katahoire Force Systems Studio

Stage One Android engineering workbench owned by **Kenneth Musinguzi Katahoire**. It combines deterministic gravity, pressure, rotational/gyro, electrical and thermal calculations with separated Gemini, Claude and GPT assistants; project evidence; supplier/RFQ planning; and CAD/manufacturing handoffs.

> Safety: this software produces desk-study estimates. It is not a pressure-vessel, electrical, rotor, furnace, automotive, building, or product certification tool. Fabrication and energization require qualified engineering review, applicable codes, testing, guarding and independent safety controls.

## Current build

- `app/`: Kotlin + Jetpack Compose phone shell and deterministic energy ledger.
- `backend/`: FastAPI simulation and AI-provider gateway. API keys never enter the APK.
- `docs/AI_STUDIO_HANDOFF.md`: paste-ready Google AI Studio build instructions.
- `docs/ARCHITECTURE.md`: complete Stage One architecture and requirement map.
- `docs/PHONE_TEST_GUIDE.md`: emulator and physical ZTE test steps.
- `docs/PLAY_STORE_CHECKLIST.md`: release requirements and blockers.
- `legacy/`: original Claude-generated material, retained for traceability and clearly marked non-production.

## Fast start

1. Open the repository root in Android Studio (or import the GitHub URL in an AI coding workspace).
2. Let Gradle sync, install Android SDK 35 if prompted, and run the `app` configuration.
3. For backend tests: `cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && pytest`.
4. For a real phone, follow `docs/PHONE_TEST_GUIDE.md`.

The application ID is `com.katahoire.forcesystems`. Change it only before the first Play Console upload.

