# Google AI Studio / Gemini handoff

Copy the repository URL and the prompt below into your Google AI Studio coding workspace. If the workspace cannot clone GitHub directly, download the repository ZIP and upload it.

Repository: `https://github.com/katahoirekenneth-afk/Kiosk-app-b2b/tree/main/katahoire-force-systems-studio`

## Paste this instruction

```text
Import the GitHub project at:
https://github.com/katahoirekenneth-afk/Kiosk-app-b2b/tree/main/katahoire-force-systems-studio

Act as the implementation engineer for Kenneth Musinguzi Katahoire. Read README.md, docs/ARCHITECTURE.md, docs/PHONE_TEST_GUIDE.md, docs/PLAY_STORE_CHECKLIST.md, backend/main.py, all Kotlin sources, and legacy/README.md before changing code.

Goal: finish a stable Android phone MVP for a ZTE Android device today. Keep applicationId com.katahoire.forcesystems unless the owner explicitly changes it before Play upload. Use Kotlin, Jetpack Compose, Material 3, minSdk 26, target/compile SDK 35, Java 17, ViewModel/state-flow architecture, Room for offline projects, WorkManager for sync, Firebase Authentication with Google Sign-In through Credential Manager, and Google Drive appDataFolder backup through a backend or narrowly scoped user consent. Do not use a Google Authenticator TOTP secret as application sign-in or as an API-sharing mechanism.

Keep all Gemini, Anthropic Claude and OpenAI GPT keys on the FastAPI server. Implement the Android Retrofit client for /health, /simulate and /assist. Preserve strict provider separation and label every result as USER FRAMEWORK, STANDARD, ASSISTANT-DERIVED PROPOSAL, HYPOTHESIS, OBSERVED, or FAILED/REJECTED. Never request or display hidden chain-of-thought. Provide concise answers, calculations, sources, assumptions and uncertainty.

Complete these phone flows: Google sign-in; project create/open; parameter editor with units; gravity/pressure/rotational/electrical/thermal and coupled energy ledger; scenario compare; safety-limit warnings; signed run history; document import with page/section citation; Gemini/Claude/GPT assistant tabs; parts/BOM/RFQ workspace; supplier quote fields (vendor, URL, quote date, currency, MOQ, unit price, quantity, lead time, Incoterm, freight, duty/tax, local transport, uncertainty); user-confirmed sharing through Android Sharesheet to Alibaba, WhatsApp and WeChat; export manifest/checksums/redaction; PDF, CSV/XLSX BOM, SVG/DXF profiles, STEP/IGES references, and STL/3MF/OBJ meshes. Treat Alibaba prices and freight only as dated supplier estimates. Do not scrape or automate supplier chat; use official APIs only when documented access and consent exist.

Preserve Kenneth's named framework concepts as USER FRAMEWORK: Step 12 Restructure, Step 16 Transition/Development, Step 36 Central Moment Summation/Gain, Zeta vacuum-seal, entropy/enthalpy, natural harmonic force, capacitated pressure, electromotive-force sequences, hybrid electrical-pressure battery, and gyro generator. Treat them as hypotheses until equations, boundary conditions, measurements and independent tests support them. Enforce conservation of energy; never claim over-unity/free energy. Any pressure vessel, mains/high voltage, furnace, battery, automotive or high-speed rotor design must be blocked from fabrication-ready status until qualified review and applicable standards/certification records are attached.

Create debug and release build variants. Make debug backend URL configurable in local.properties; require HTTPS and certificate-safe networking for release. Add unit tests for dimensions, energy conservation, invalid inputs, provenance, quote totals and hash-chain integrity; Compose UI tests for main navigation; and an instrumented sign-in/sync smoke test. Add Firebase setup instructions but never commit google-services.json, API keys, signing keys or passwords.

Run all available tests and build assembleDebug. Fix compile failures. Report exact commands, results, remaining blockers, and the APK path. Do not silently invent missing credentials, Play signing, Firebase IDs, supplier API access or engineering validation.
```

