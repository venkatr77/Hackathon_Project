const state = {
  mode: 'awaiting_cluster',
  selectedClusterName: null,
  selectedCluster: null,
  lastValidation: null
};

function addMessage(text, who='bot'){
  const chat = document.getElementById('chat');
  const div = document.createElement('div');
  div.className = 'message ' + (who==='user'?'user':'bot');
  const b = document.createElement('div'); b.className='bubble'; b.textContent = text;
  b.style.whiteSpace = 'pre-wrap';
  div.appendChild(b); chat.appendChild(div); chat.scrollTop = chat.scrollHeight;
}

async function postJSON(url, body) {
  const r = await fetch(url, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
  });
  return r.json();
}

function resetConversation() {
  state.mode = 'awaiting_cluster';
  state.selectedClusterName = null;
  addMessage('You can enter another Prism cluster name when ready.', 'bot');
}

function parseClusterSelection(text) {
  const normalized = text.trim().toLowerCase();
  const match = normalized.match(/prism cluster\s*(\d+)/);
  if (match) {
    const num = parseInt(match[1], 10);
    if (num >= 1 && num <= 10) {
      return `Prism Cluster${num}`;
    }
  }
  return null;
}

function parseVersionInputs(text) {
  const esxiMatch = text.match(/esxi\s*([0-9]+\.[0-9]+\.[0-9]+)/i);
  const prismMatch = text.match(/prism\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)/i);
  const esxiVersion = esxi_match_to_string(esxiMatch);
  const prismVersion = prismMatch ? prismMatch[1] : null;

  if (!esxiVersion) {
    // fallback: first three-part version looks like ESXi
    const fallbackEsxi = text.match(/([0-9]+\.[0-9]+\.[0-9]+)/);
    return {
      target_esxi: esxi_match_to_string(fallbackEsxi),
      target_prism: prismVersion
    };
  }

  return {
    target_esxi: esxiVersion,
    target_prism: prismVersion
  };
}

function esxi_match_to_string(match) {
  return match ? match[1] : null;
}

function summarizeNodeResults(nodes) {
  return nodes.map(n => `${n.name}: ${n.recommendation} (${n.reason})`).join('\n');
}

function summarizeComponentIssues(component_checks) {
  const lines = [];
  component_checks.forEach(check => {
    check.checks.forEach(item => {
      if (item.status !== 'ok') {
        lines.push(`${check.node} - ${item.component}: ${item.status} (${item.found || 'missing'})`);
      }
    });
  });
  return lines;
}

function summarizeDrsResults(rules) {
  return rules.map(rule => `${rule.name}: ${rule.result}` + (rule.reason ? ` - ${rule.reason}` : '')).join('\n');
}

async function validateCluster(clusterName, target_esxi, target_prism) {
  const payload = { target_esxi, target_prism, cluster_name: clusterName };
  const res = await postJSON('/api/validate', payload);
  res.target_esxi = target_esxi;
  res.target_prism = target_prism;
  state.lastValidation = { clusterName, target_esxi, target_prism };

  const currentEsxi = [...new Set((res.nodes || []).map(n => n.current))].join(', ');
  const lines = [];
  lines.push(`Validating cluster ${res.cluster}`);
  lines.push(`Current Prism: ${res.prism_current}`);
  lines.push(`Current ESXi: ${currentEsxi}`);
  lines.push(`Target ESXi: ${target_esxi}, Target Prism: ${target_prism}`);
  lines.push('');
  lines.push('Node results:');
  lines.push(summarizeNodeResults(res.nodes));

  const componentIssues = summarizeComponentIssues(res.component_checks || []);
  if (componentIssues.length) {
    lines.push('');
    lines.push('Component issues:');
    lines.push(componentIssues.join('\n'));
  }

  if ((res.drs_rules || []).length) {
    lines.push('');
    lines.push('DRS validation:');
    lines.push(summarizeDrsResults(res.drs_rules));
  }

  if (res.remediation && res.remediation.length) {
    lines.push('');
    lines.push('Remediation actions:');
    lines.push(res.remediation.join('\n'));
  }

  addMessage(lines.join('\n'), 'bot');
  renderSummary(res);
  renderDetails(res);
}

async function selectCluster(text) {
  const choice = parseClusterSelection(text);
  if (!choice) {
    addMessage('I could not identify that cluster. Please provide a cluster name in the form "Prism ClusterN" where N is 1-10.', 'bot');
    return;
  }

  state.selectedClusterName = choice;
  state.mode = 'awaiting_versions';
  addMessage(`Selected cluster: ${choice}.`, 'bot');
  addMessage('Please enter the target ESXi version and Prism version, for example: ESXi 8.0.1 Prism 5.22', 'bot');
}

async function handleVersions(text) {
  const parsed = parseVersionInputs(text);
  if (!parsed.target_esxi) {
    addMessage('I need a target ESXi version like 8.0.1. Please try again.', 'bot');
    return;
  }
  const target_prism = parsed.target_prism || null;
  await validateCluster(state.selectedClusterName, parsed.target_esxi, target_prism);
  resetConversation();
}

function sendChatInput() {
  const q = document.getElementById('query').value.trim();
  if (!q) return;
  document.getElementById('query').value = '';
  addMessage(q, 'user');

  if (state.mode === 'awaiting_cluster') {
    selectCluster(q);
    return;
  }
  if (state.mode === 'awaiting_versions') {
    handleVersions(q);
    return;
  }

  addMessage('I am ready to validate a cluster. Please provide a Prism Cluster name in the form "Prism ClusterN".', 'bot');
}

const _send = document.getElementById('send');
if (_send) _send.onclick = sendChatInput;

const _dashboard = document.getElementById('dashboard');
if (_dashboard) _dashboard.onclick = async () => {
  if (!state.lastValidation) {
    addMessage('Please validate a cluster first before generating the dashboard.', 'bot');
    return;
  }

  const { clusterName, target_esxi, target_prism } = state.lastValidation;
  const payload = { cluster_name: clusterName, target_esxi, target_prism };
  const res = await fetch('/api/dashboard', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  const html = await res.text();
  const w = window.open('about:blank', '_blank');
  w.document.write(html);
};

async function renderSummary(res) {
  const cards = document.getElementById('summaryCards');
  if (!cards) return; // no summary container in simple chat UI
  cards.innerHTML = '';
  const goCount = res.nodes.filter(n => n.recommendation === 'Go').length;
  const noGoCount = res.nodes.length - goCount;
  const componentIssues = (res.component_checks || []).reduce((sum, check) => sum + check.checks.filter(c => c.status !== 'ok').length, 0);
  const drsViolations = (res.drs_rules || []).filter(r => r.result === 'violated').length;

  const items = [
    { label: 'Cluster', value: res.cluster },
    { label: 'Ready nodes', value: `${goCount} Go / ${noGoCount} No-Go` },
    { label: 'Component issues', value: `${componentIssues}` },
    { label: 'DRS violations', value: `${drsViolations}` }
  ];

  items.forEach(item => {
    const card = document.createElement('div');
    card.className = 'summary-card';
    card.innerHTML = `<span>${item.label}</span><strong>${item.value}</strong>`;
    cards.appendChild(card);
  });
}

async function renderDetails(res) {
  const details = document.getElementById('detailSections');
  if (!details) return; // no detail container in simple chat UI
  details.innerHTML = '';

  const sections = [
    {
      title: 'Cluster snapshot',
      content: `<p><strong>Cluster:</strong> ${res.cluster}</p><p><strong>Current ESXi:</strong> ${[...new Set((res.nodes||[]).map(n => n.current))].join(', ')}</p><p><strong>Current Prism:</strong> ${res.prism_current}</p><p><strong>Target ESXi:</strong> ${res.target_esxi || 'N/A'}</p><p><strong>Target Prism:</strong> ${res.target_prism || 'N/A'}</p>`
    },
    {
      title: 'Key findings',
      content: `<p>${res.remediation && res.remediation.length ? res.remediation[0] : 'No immediate remediation actions. Cluster is ready.'}</p>`
    },
    {
      title: 'DRS policy results',
      content: `<ul>${(res.drs_rules || []).map(rule => `<li><strong>${rule.name}:</strong> ${rule.result}${rule.reason ? ` — ${rule.reason}` : ''}</li>`).join('')}</ul>`
    }
  ];

  sections.forEach(section => {
    const card = document.createElement('div');
    card.className = 'detail-card';
    card.innerHTML = `<h4>${section.title}</h4>${section.content}`;
    details.appendChild(card);
  });
}

// Ensure initial greeting messages are added after DOM is ready
window.addEventListener('DOMContentLoaded', () => {
  addMessage('Hello User ! I can validate Upgrade Readiness for Prism Cluster integrated with ESXi Servers.', 'bot');
  addMessage('Type a cluster name like "Prism Cluster1" and then enter target versions.', 'bot');
  addMessage('For example: Prism Cluster1', 'bot');
});
