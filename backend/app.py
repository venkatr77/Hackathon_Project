from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import json
import os
from .validator import load_data, validate_upgrade, handle_query, get_demo_cluster

app = FastAPI(title="Nutanix Readiness Validator (Sample)")

BASE_DIR = os.path.dirname(__file__)

# Serve frontend static files
static_dir = os.path.join(os.path.dirname(BASE_DIR), "frontend")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    index_path = os.path.join(static_dir, "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


@app.get("/api/metrics")
def metrics():
    data = load_data()
    return JSONResponse(data)


class ValidateRequest(BaseModel):
    target_esxi: str
    target_prism: str = None
    cluster: dict = None
    cluster_name: str = None


@app.post("/api/validate")
def api_validate(req: ValidateRequest):
    data = load_data()
    cluster = None
    if req.cluster is not None:
        cluster = req.cluster
    elif req.cluster_name:
        cluster = get_demo_cluster(req.cluster_name, data) or data.get("sample_cluster")
    else:
        cluster = data.get("sample_cluster")

    target_prism = req.target_prism if req.target_prism else cluster.get("prism_version")
    res = validate_upgrade(req.target_esxi, target_prism, cluster)
    return JSONResponse(res)


class QueryRequest(BaseModel):
    query: str


@app.post("/api/query")
async def api_query(req: QueryRequest):
    res = handle_query(req.query)
    return JSONResponse(res)


@app.post("/api/dashboard")
async def api_dashboard(req: Request):
    payload = await req.json()
    # Ensure target_esxi is provided; default to 8.0.0 if missing
    target_esxi = payload.get("target_esxi")
    if not target_esxi:
        return JSONResponse({"error": "target_esxi is required"})
    target_prism = payload.get("target_prism", None)
    data = load_data()
    # Get the cluster: from explicit payload, from cluster_name, or use sample
    cluster = payload.get("cluster")
    if cluster is None and payload.get("cluster_name"):
        cluster = get_demo_cluster(payload.get("cluster_name"), data)
    cluster = cluster if cluster is not None else data.get("sample_cluster")
    prism = target_prism if target_prism else cluster.get("prism_version")
    result = validate_upgrade(target_esxi, prism, cluster)

    # Build an informative HTML dashboard using Chart.js via CDN
    nodes = result.get("nodes", [])
    labels = [n["name"] for n in nodes]
    go_values = [1 if n.get("recommendation") == "Go" else 0 for n in nodes]
    go_count = sum(go_values)
    no_go_count = len(nodes) - go_count
    # Extract all distinct current ESXi versions
    esxi_versions = sorted(set(n.get('current', 'N/A') for n in nodes if n.get('current')))
    current_esxi = ', '.join(esxi_versions) if esxi_versions else 'N/A'

    # component issue counts per node
    comp_checks = result.get("component_checks", [])
    comp_issue_counts = []
    comp_issue_total = 0
    node_to_issues = {n['name']: 0 for n in nodes}
    for c in comp_checks:
        issues = sum(1 for chk in c.get('checks', []) if chk.get('status') != 'ok')
        comp_issue_counts.append(issues)
        comp_issue_total += issues
        node_to_issues[c.get('node')] = issues

    # DRS summary
    drs_rules = result.get('drs_rules', [])
    drs_violations = [r for r in drs_rules if r.get('result') == 'violated']

    # Remediation list
    remediation = result.get('remediation', [])

    # JSON encode arrays for client JS
    labels_json = json.dumps(labels)
    go_json = json.dumps(go_values)
    comp_json = json.dumps(comp_issue_counts)
    result_json = json.dumps(result)

    # Build server-side HTML tables for clarity
    nodes_rows = []
    for n in nodes:
        nodes_rows.append("""
          <tr>
            <td>{name}</td>
            <td>{esxi}</td>
            <td>{hardware}</td>
            <td>{hw_status}</td>
            <td>{fw}</td>
            <td>{fw_status}</td>
            <td>{rec}</td>
          </tr>
        """.format(
            name=n.get('name'),
            esxi=n.get('current'),
            hardware=n.get('hardware','-'),
            hw_status=n.get('hardware_status','-'),
            fw=n.get('firmware_version','-'),
            fw_status=n.get('firmware_status','-'),
            rec=n.get('recommendation','-')
        ))

    # Build component table with components as columns
    # First, collect all unique components and build a node-to-component map
    all_components = set()
    node_comp_map = {}  # node_name -> {component -> {found, status}}
    
    for c in comp_checks:
        node = c.get('node')
        if node not in node_comp_map:
            node_comp_map[node] = {}
        for chk in c.get('checks', []):
            comp_name = chk.get('component')
            all_components.add(comp_name)
            node_comp_map[node][comp_name] = {
                'found': chk.get('found') if chk.get('found') is not None else '-',
                'status': chk.get('status')
            }
    
    # Sort components for consistent column order
    sorted_components = sorted(list(all_components))
    
    # Build header row with component names
    comp_header_cells = '<th>Node</th>' + ''.join([f'<th>{comp}</th>' for comp in sorted_components])
    
    # Build data rows - one row per node
    comp_rows = []
    for node_name in sorted(node_comp_map.keys()):
        row_cells = [f'<td><strong>{node_name}</strong></td>']
        comp_data = node_comp_map[node_name]
        for comp in sorted_components:
            version_info = comp_data.get(comp, {})
            found_version = version_info.get('found', '-')
            status = version_info.get('status', 'unknown')
            # Show version if found, add visual indicator for status
            if status == 'ok':
                cell = f'<td style="color:#059669; font-weight:500">{found_version} ✓</td>'
            else:
                cell = f'<td style="color:#dc2626">{found_version}</td>'
            row_cells.append(cell)
        comp_rows.append(f'<tr>{" ".join(row_cells)}</tr>')

    drs_rows = []
    for r in drs_rules:
        drs_rows.append("""
          <tr>
            <td>{name}</td>
            <td>{type}</td>
            <td>{result}</td>
            <td>{hosts}</td>
            <td>{reason}</td>
          </tr>
        """.format(
            name=r.get('name'),
            type=r.get('type','-'),
            result=r.get('result'),
            hosts=', '.join(r.get('hosts', []) if r.get('hosts') else []),
            reason=r.get('reason','')
        ))

    remediation_html = ''.join([f'<li>{r}</li>' for r in remediation]) or '<li>None</li>'

    html = f"""
    <!doctype html>
    <html>
    <head>
      <meta charset='utf-8' />
      <title>Upgrade Readiness Report - {result.get('cluster')}</title>
      <meta name='viewport' content='width=device-width,initial-scale=1' />
      <link href='https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap' rel='stylesheet'>
      <script src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"></script>
      <style>
        body {{ font-family: Inter, system-ui, -apple-system, 'Segoe UI', Roboto, 'Helvetica Neue', Arial; padding:20px; background:#f4f6fb; color:#0f172a }}
        .card {{ background:#fff; border-radius:12px; padding:20px; box-shadow:0 2px 8px rgba(15,23,42,0.08); margin-bottom:20px }}
        .grid {{ display:grid; grid-template-columns: repeat(3,1fr); gap:12px; margin-bottom:20px }}
        .h1 {{ font-size:16px; margin:0 0 8px; font-weight:600; color:#1e293b }}
        table {{ width:100%; border-collapse:collapse; font-size:0.95rem }}
        thead tr {{ border-bottom:2px solid #e2e8f0 }}
        th {{ padding:12px 14px; text-align:left; font-weight:600; color:#1e293b; background:#f8fafc }}
        td {{ padding:11px 14px; border-bottom:1px solid #f1f5f9 }}
        tbody tr:hover {{ background:#f8fafc }}
        tbody tr:nth-child(even) {{ background:#fbfcfd }}
        .muted {{ color:#64748b; font-size:0.95rem }}
        .chart-wrap {{ width:100%; max-width:900px }}
        .btn {{ background:#2563eb; color:#fff; border:none; padding:8px 12px; border-radius:6px; margin-right:8px; cursor:pointer; font-size:0.9rem; transition:background 0.2s }}
        .btn:hover {{ background:#1d4ed8 }}
        ul.rem {{ margin:0; padding-left:20px; line-height:1.6 }}
        ul.rem li {{ margin:6px 0 }}
      </style>
    </head>
    <body>
      <h2>Upgrade Readiness Report</h2>
      <div class='muted'>Cluster: <strong>{result.get('cluster')}</strong> &nbsp;|&nbsp; Current ESXi: <strong>{current_esxi}</strong> &nbsp;|&nbsp; Current Prism: <strong>{result.get('prism_current')}</strong> &nbsp;|&nbsp; Target Prism: <strong>{prism}</strong> &nbsp;|&nbsp; Target ESXi: <strong>{target_esxi}</strong></div>

      <div style='margin:12px 0'>
        <button class='btn' onclick='downloadJSON()'>Download JSON</button>
        <button class='btn' onclick='downloadCSV()'>Download CSV</button>
        <button class='btn' onclick='downloadPDF()'>Download PDF</button>
      </div>

      <div class='grid'>
        <div class='card'>
          <div class='h1'>Overall Go / No-Go</div>
          <div style='font-size:28px; font-weight:700'>{go_count} Go / {no_go_count} No-Go</div>
        </div>
        <div class='card'>
          <div class='h1'>Component Issues</div>
          <div style='font-size:28px; font-weight:700'>{comp_issue_total} total</div>
        </div>
        <div class='card'>
          <div class='h1'>DRS Violations</div>
          <div style='font-size:28px; font-weight:700'>{len(drs_violations)}</div>
        </div>
      </div>

      <div class='card'>
        <h3>Node Summary</h3>
        <table>
          <thead><tr><th>Node</th><th>ESXi</th><th>Hardware</th><th>Hardware status</th><th>Firmware</th><th>Firmware status</th><th>Recommendation</th></tr></thead>
          <tbody>
            {''.join(nodes_rows)}
          </tbody>
        </table>
      </div>

      {'<div class="card"><h3>Component Checks</h3><table><thead><tr>' + comp_header_cells + '</tr></thead><tbody>' + ''.join(comp_rows) + '</tbody></table></div>' if comp_rows else ''}

      {'<div class="card"><h3>DRS Rules</h3><table><thead><tr><th>Name</th><th>Type</th><th>Result</th><th>Hosts</th><th>Reason</th></tr></thead><tbody>' + ''.join(drs_rows) + '</tbody></table></div>' if drs_rows else ''}

      <div class='card'>
        <h3>Remediation Actions</h3>
        <ul class='rem'>
          {remediation_html}
        </ul>
      </div>

      <script>
        const labels = {labels_json};
        const goData = {go_json};
        const compData = {comp_json};
        const resultData = {result_json};

        // Export helpers
        function downloadJSON(){{
          const blob = new Blob([JSON.stringify(resultData, null, 2)], {{type:'application/json'}});
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url; a.download = (resultData.cluster || 'report') + '_report.json';
          document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
        }}

        function escapeCsv(v){{ if(v==null) return ''; v = String(v); if(v.includes(',')||v.includes('"')||v.includes('\n')) return '"'+v.replace(/"/g,'""')+'"'; return v; }}

        function downloadPDF(){{ const elem = document.querySelector('body'); const opt = {{ margin: 10, filename: (resultData.cluster || 'report') + '_report.pdf', image: {{type: 'jpeg', quality: 0.98}}, html2canvas: {{scale: 2}}, jsPDF: {{orientation: 'portrait', unit: 'mm', format: 'a4'}} }}; html2pdf().set(opt).from(elem).save(); }}

        function downloadCSV(){{
          const lines = [];
          // Node summary
          lines.push(['section','node','esxi','hardware','hardware_status','firmware','firmware_status','recommendation'].join(','));
          (resultData.nodes||[]).forEach(n=>{{
            lines.push(['node', n.name||'', n.current||'', n.hardware||'', n.hardware_status||'', n.firmware_version||'', n.firmware_status||'', n.recommendation||''].map(escapeCsv).join(','));
          }});
          lines.push('');
          // Component checks
          lines.push(['section','node','component','status','found','supported'].join(','));
          (resultData.component_checks||[]).forEach(c=>{{
            (c.checks||[]).forEach(ch=>{{
              lines.push(['component', c.node||'', ch.component||'', ch.status||'', ch.found||'', (ch.supported||[]).join('|')].map(escapeCsv).join(','));
            }})
          }});
          lines.push('');
          // DRS rules
          lines.push(['section','name','type','result','hosts','reason'].join(','));
          (resultData.drs_rules||[]).forEach(r=>{{
            lines.push(['drs', r.name||'', r.type||'', r.result||'', (r.hosts||[]).join('|'), r.reason||''].map(escapeCsv).join(','));
          }});
          lines.push('');
          // Remediation
          lines.push(['section','index','remediation'].join(','));
          (resultData.remediation||[]).forEach((rem,i)=>{{
            lines.push(['remediation', String(i+1), rem].map(escapeCsv).join(','));
          }});

          const blob = new Blob([lines.join('\r\n')], {{type:'text/csv'}});
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url; a.download = (resultData.cluster || 'report') + '_report.csv';
          document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
        }}
      </script>
    </body>
    </html>
    """

    return HTMLResponse(html)

    table_rows = "\n".join([
        f"<tr><td>{n['name']}</td><td>{n['current']}</td><td>{n.get('hardware','-')}</td>"
        f"<td>{n.get('hardware_status','-')}</td><td>{n.get('firmware_version','-')}</td>"
        f"<td>{n.get('firmware_status','-')}</td><td>{n.get('recommendation','-')}</td></tr>"
        for n in nodes
    ])

    html = f"""
    <!doctype html>
    <html>
    <head>
      <meta charset='utf-8' />
      <title>Upgrade Dashboard</title>
      <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
      <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
        th, td {{ border: 1px solid #ccc; padding: 8px; text-align: left; }}
        th {{ background: #f7f7f7; }}
        .status-ok {{ color: #218838; font-weight: bold; }}
        .status-no {{ color: #c82333; font-weight: bold; }}
      </style>
    </head>
    <body>
      <h3>Upgrade Go/No-Go Dashboard</h3>
      <p>Cluster: {result.get('cluster')} | Prism target: {prism} | ESXi target: {target_esxi}</p>
      <p>Hardware and firmware are treated as upgrade constraints. Nodes that do not meet hardware support or firmware recommendations are marked as No-Go.</p>
      <canvas id="bar" width="600" height="200"></canvas>
      <h4>Node constraint summary</h4>
      <table>
        <thead>
          <tr>
            <th>Node</th>
            <th>ESXi</th>
            <th>Hardware</th>
            <th>Hardware status</th>
            <th>Firmware</th>
            <th>Firmware status</th>
            <th>Recommendation</th>
          </tr>
        </thead>
        <tbody>
          {table_rows}
        </tbody>
      </table>
      <script>
      const labels = {labels};
      const data = {values};
      const ctx = document.getElementById('bar').getContext('2d');
      new Chart(ctx, {{
        type: 'bar',
        data: {{
          labels: labels,
          datasets: [{{
            label: 'Go (1) / No-Go (0)',
            data: data,
            backgroundColor: data.map(v => v ? 'rgba(40,167,69,0.7)' : 'rgba(220,53,69,0.7)')
          }}]
        }},
        options: {{
          scales: {{
            y: {{ beginAtZero: true, ticks: {{ stepSize: 1 }} }}
          }}
        }}
      }});
      </script>
    </body>
    </html>
    """
    return HTMLResponse(html)
