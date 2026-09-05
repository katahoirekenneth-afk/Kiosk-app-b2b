# Stage One architecture and requirements

## Boundary

The MVP is a decision-support and simulation notebook, not a fabrication authority. A deterministic kernel owns units, equations, conservation and limits. AI assistants can explain, compare and suggest tests, but cannot silently change numerical results or safety state.

```mermaid
flowchart TD
  A[Android Compose app] --> B[Local encrypted project store]
  A --> C[FastAPI gateway]
  C --> D[Deterministic simulation]
  C --> E[Gemini / Claude / GPT adapters]
  C --> F[Document and sourcing services]
  B --> G[Drive app-data backup]
```

## Requirement map

| Capability | Stage One implementation | Provenance / guardrail |
|---|---|---|
| Gravity | `mgh` potential-energy term | STANDARD |
| Pressure | `pV` screening upper bound | STANDARD approximation; EOS needed for real gas |
| Rotation/gyro | `0.5 I omega²` energy plus later torque/precession module | STANDARD |
| Electrical | `VIt`, DC first; AC RMS/power factor next | STANDARD |
| Thermal | sensible heat `mcΔT`; loss/network model next | STANDARD |
| Hybrid coupling | input/output/loss ledger, efficiency hypothesis | HYPOTHESIS until measured |
| Kenneth framework | Steps 12/16/36, Zeta, harmonic and capacitated-force ideas | USER FRAMEWORK, never relabeled as established physics |
| Evidence | append-only events, SHA-256 run hashes, source citations | Tamper-evident, not tamper-proof |
| AI | one server-side adapter per provider | ASSISTANT-DERIVED PROPOSAL; no hidden reasoning |
| Auth | Firebase Google Sign-In; optional MFA | Authenticator is not OAuth, storage, or key sharing |
| Storage | Room/offline-first; Drive `appDataFolder`; export/import archive | Consent, encryption and conflict handling required |
| Supplier sourcing | dated quote model, landed-cost estimate, RFQ pack | No autonomous purchase or invented live price |
| Messaging | Android Sharesheet/deep links to official apps | User confirms recipient and attachment |
| CAD exchange | canonical geometry + export adapters and manifest | Validate scale, units, tolerance, watertight mesh |

## Data entities

`Project`, `DesignParameter`, `Equation`, `SimulationRun`, `EvidenceItem`, `SafetyGate`, `Component`, `SupplierQuote`, `BOMLine`, `RFQ`, `DocumentCitation`, `ExportManifest`, `AssistantMessage`, and `AuditEvent` use UUIDs, timestamps, actor, provenance and content hashes.

## Safety gates

- Pressure: design pressure/temperature, fluid compatibility, relief path, proof/leak test and qualified-code review.
- Electrical: isolation, creepage/clearance, overcurrent protection, earthing, enclosure and certified test plan.
- Thermal: runaway cutoff independent from software, refractory/insulation, surface-temperature and ventilation review.
- Rotation: critical-speed analysis, balance grade, containment, overspeed trip and remote test boundary.
- Battery/automotive: chemistry-specific BMS, propagation/fire controls, transport rules and vehicle functional-safety review.

## Cross-platform formats

Keep a unit-aware canonical model. Export drawings to PDF and DXF/SVG, neutral solid exchange to STEP/IGES, meshes to STL/3MF/OBJ, and BOM to CSV/XLSX. DWG import/export needs a licensed translator. Every export gets a manifest containing units, coordinate system, tolerance, revision, source hash and redaction status.

