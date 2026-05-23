Backend Status — Nutanix Readiness Validator

Date: 2026-05-21

Files:
- `backend/app.py` — FastAPI app exposing `/api/validate`, `/api/dashboard`, `/api/query`.
- `backend/validator.py` — core validation engine (loads `compatibility.json`, evaluates nodes, components, hardware, firmware, DRS rules, and produces remediation arrays).
- `backend/compatibility.json` — compatibility matrix including components and hardware models (HP DL370 Gen10).

Capabilities:
- Detects staged ESXi upgrade paths and suggests Prism upgrade options.
- Validates component presence and compatibility per node.
- Evaluates hardware and firmware constraints and marks node recommendation Go/No-Go.
- Renders an informative HTML dashboard with charts and export buttons.

Pending backend tasks:
- Replace `call_llm` stub with an LLM integration (if desired).
- Add executable remediation generators (Ansible/CLI templates).
- Add tests and CI for validators.

