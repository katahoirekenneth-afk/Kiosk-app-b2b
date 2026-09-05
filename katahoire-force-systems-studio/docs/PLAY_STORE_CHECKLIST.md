# Play Store release checklist

Prepared now: unique application ID, semantic version, release boundary, secret exclusions, safety disclosure and architecture.

Required before publishing:

- Confirm final package/application ID before first upload.
- Create Play Console app and complete identity/payment/profile requirements.
- Create and securely back up the upload key; enable Play App Signing.
- Produce signed Android App Bundle (`.aab`) with target API accepted by Play at submission time.
- Provide icon, feature graphic, phone screenshots, short/full descriptions, support email and privacy-policy URL.
- Complete Data safety, content rating, target audience, ads and app-access declarations truthfully.
- Configure Firebase production project, OAuth consent, SHA-1/SHA-256 fingerprints and restricted keys.
- Host the backend over HTTPS; add rate limits, abuse controls, audit retention and deletion/export controls.
- Run closed testing on the exact ZTE device and at least one newer Android version; resolve pre-launch report issues.
- Ensure engineering disclaimers are visible and no screen presents simulation as certification or fabrication approval.

Publishing cannot be completed from source code alone: Play Console access, listing choices, production signing and owner approval are deliberately required.

