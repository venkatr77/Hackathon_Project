Frontend Status — Nutanix Readiness Chat

Date: 2026-05-21

Files:
- `frontend/index.html` — simple chat UI with cluster input, preface, chat pane, and composer.
- `frontend/app.js` — chat logic, parsing cluster names, target versions, validating via `/api/validate`, rendering summary and detail panels when available. Greeting message present on load.
- `frontend/styles.css` — polished, simple background gradient, centered container, and chat bubble styles.

Current behavior:
- Greeting: "Hello User ! I can validate Upgrade Readiness for Prism Cluster integrated with ESXi Servers." plus example lines show on load.
- Conversation flow: enter "Prism ClusterN", then provide ESXi/Prism versions; the assistant displays node results, component issues, DRS, and remediation.
- Dashboard: "Generate Dashboard" button posts to `/api/dashboard` and opens the rich server-generated HTML report in a new tab. Button handler is attached if present in DOM.

Pending frontend tasks:
- Optional per-section downloads (CSV/ZIP) client-triggered
- Minor UI polish for mobile small screens

