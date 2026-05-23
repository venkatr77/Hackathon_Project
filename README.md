Nutanix-ESXi Cluster Readiness Validator (Sample)

This project provides a sample Nutanix-ESXi cluster readiness validator with:

- Version compatibility metrics
- Go/No-Go upgrade recommendations for ESXi nodes and Prism components
- A frontend chat interface that accepts natural language queries about the cluster
- A minimal dashboard generator for requested information

This is a sample implementation. It includes a local query handler and clear hooks to integrate a Copilot or other LLM.

## Quick start

1. Create a Python 3.10+ virtual environment and activate it:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Run the server:

```powershell
uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
```

4. Open the frontend in your browser:

http://127.0.0.1:8000/

## Files of interest

- [Hackthon-Git/backend/app.py](backend/app.py)
- [Hackthon-Git/backend/validator.py](backend/validator.py)
- [Hackthon-Git/backend/compatibility.json](backend/compatibility.json)
- [Hackthon-Git/frontend/index.html](frontend/index.html)
- [Hackthon-Git/frontend/app.js](frontend/app.js)

## Project status

- Current status summary: [docs/project_status.md](docs/project_status.md)
- Frontend details: [docs/frontend_status.md](docs/frontend_status.md)
- Backend details: [docs/backend_status.md](docs/backend_status.md)

## How queries are handled

By default the backend handles natural language queries with a lightweight local handler.
To integrate an LLM (e.g., GitHub Copilot LLM), replace the `call_llm` stub in `backend/validator.py` with your provider's API call. Do not store or send sensitive data. The code is structured so the LLM receives only non-sensitive compatibility metrics.

## Security

- This sample deliberately contains no real cluster credentials.
- Do not send sensitive cluster details to external LLMs without sanitization and appropriate security controls.

## Notes

This is a minimal, educational sample. For production adoption integrate secure authentication, rate limits, and real compatibility sources.
