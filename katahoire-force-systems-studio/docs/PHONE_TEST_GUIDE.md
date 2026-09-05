# Test on a ZTE Android phone

## First debug install

1. Install current Android Studio on the computer and clone/download this repository.
2. Open the project root, accept SDK 35 installation, and wait for Gradle sync.
3. On the ZTE phone: Settings → About phone → tap Build number seven times; open Developer options; enable USB debugging.
4. Connect by a data-capable USB cable, accept the phone's RSA fingerprint prompt, select the `app` run configuration, then Run.
5. If using the local backend, run `uvicorn main:app --host 0.0.0.0 --port 8000` inside `backend/`. Set a reachable LAN HTTPS/debug URL before physical-device testing; `10.0.2.2` works only in the emulator.

## Minimum smoke test

- Launch without crash and navigate all five bottom tabs.
- Change each simulator input; confirm results update and negative/non-numeric values do not enter the model.
- Confirm high-pressure/high-RPM warnings appear.
- Confirm no API key, password, token, `google-services.json`, or signing key is present in the APK/repository.
- Exercise Google sign-in only after configuring a Firebase Android app with the final SHA fingerprints.
- Record phone model, Android version, build commit, test time and result as OBSERVED evidence.

The current repository is a substantial Stage One scaffold. Google sign-in, Room/Drive sync, Retrofit wiring, document ingestion, exports and live supplier handoffs are specified but still implementation tasks; the AI Studio prompt directs Gemini to complete and test them.

