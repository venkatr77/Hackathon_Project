Project Status — Nutanix-ESXi Cluster Upgrade Readiness Validator

Date: 2026-05-21

Overview:
- Backend: `backend/validator.py` provides core validation logic. Features include component checks (AOS, NCC, Foundation, LCM, Firmware), hardware/firmware constraints (HP DL370 Gen10 modeled), staged ESXi upgrade path detection, DRS rule checks, and remediation generation.
- Dashboard: `backend/app.py` exposes `/api/dashboard` and renders a rich HTML report with summary cards, charts (go/no-go doughnut, component issues), node & component tables, DRS table, and remediation list. Added JSON/CSV export buttons.
- Frontend: `frontend/index.html`, `frontend/app.js`, `frontend/styles.css` provide a chat UI that accepts cluster name and target versions, shows greeting and examples, and can generate the dashboard. Component checks table now shows components as columns with version cells per node.

Completed:
- Component and DRS validation logic
- Hardware/firmware constraint checks
- Rich server-side dashboard with export functions
- Frontend chat UI restored with greeting and guidance
- Component table pivot (components as columns)

In progress / Pending:
- Add executable remediation snippets (Ansible playbooks / CLI commands)
- Add unit tests and CI pipeline
- Dockerization and deployment artifacts

How to view the latest report:
1. Start the server:
   ```bash
   python -m uvicorn backend.app:app --reload --host 127.0.0.1 --port 8080
   ```
2. Generate a dashboard HTML (example):
   ```bash
   curl -s -X POST http://127.0.0.1:8080/api/dashboard \
     -H "Content-Type: application/json" \
     -d '{"cluster_name":"Prism Cluster3","target_esxi":"8.0.1","target_prism":"5.22"}' > dashboard.html
   ```
3. Open `dashboard.html` in a browser.

Contacts / Notes:
- Repo: root of workspace
- For further changes, update these docs under `docs/` to keep status in sync.
