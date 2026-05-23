import json
import os
import re
from typing import Any, Dict, List

BASE_DIR = os.path.dirname(__file__)
DATA_PATH = os.path.join(BASE_DIR, "compatibility.json")


def load_data() -> Dict[str, Any]:
    with open(DATA_PATH, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def get_demo_cluster(name: str, data: Dict[str, Any]) -> Dict[str, Any]:
    if not name:
        return None
    normalized = name.strip().lower()
    for cluster in data.get("demo_clusters", []):
        if cluster.get("name", "").strip().lower() == normalized:
            return cluster
    return None


def find_upgrade_path(start: str, target: str, esxi_map: Dict[str, Any]) -> List[str]:
    from collections import deque

    queue = deque([[start]])
    visited = {start}
    while queue:
        path = queue.popleft()
        node = path[-1]
        if node == target:
            return path
        for next_ver in esxi_map.get(node, {}).get("upgrade_allowed_to", []):
            if next_ver not in visited:
                visited.add(next_ver)
                queue.append(path + [next_ver])
    return []


def get_prism_suggestions(target_esxi: str, prism_map: Dict[str, Any]) -> List[str]:
    return [pv for pv, meta in prism_map.items() if target_esxi in meta.get("compatible_esxi", [])]


def validate_upgrade(target_esxi: str, target_prism: str, cluster: Dict[str, Any]) -> Dict[str, Any]:
    data = load_data()
    esxi_map = data.get("esxi_versions", {})
    prism_map = data.get("prism_versions", {})
    components_map = data.get("components", {})
    hardware_models = data.get("hardware_models", {})

    result = {"cluster": cluster.get("name"), "prism_current": cluster.get("prism_version"), "nodes": [], "remediation": []}

    for node in cluster.get("nodes", []):
        node_name = node.get("name")
        current = node.get("esxi_version")
        hardware = node.get("hardware")
        firmware_ver = node.get("components", {}).get("Firmware")
        node_result = {
            "name": node_name,
            "current": current,
            "hardware": hardware,
            "firmware_version": firmware_ver,
            "hardware_status": "unknown",
            "firmware_status": "unknown",
            "hardware_supported_esxi": [],
            "recommended_firmware_versions": [],
            "remediation": []
        }

        allowed = esxi_map.get(current, {}).get("upgrade_allowed_to", [])
        compatible_prisms = esxi_map.get(target_esxi, {}).get("compatible_prism_versions", [])
        prism_ok = target_prism in compatible_prisms

        if target_esxi == current:
            if prism_ok:
                node_result["recommendation"] = "No action needed"
                node_result["reason"] = "Node already at target ESXi version and Prism target is compatible"
            else:
                node_result["recommendation"] = "No Go"
                node_result["reason"] = f"Current ESXi {current} works, but Prism {target_prism} is incompatible"
                node_result["remediation"].append(
                    f"Use a Prism version compatible with ESXi {current}: {get_prism_suggestions(current, prism_map)}"
                )
        else:
            if target_esxi in allowed:
                if prism_ok:
                    node_result["recommendation"] = "Go"
                    node_result["reason"] = f"Upgrade path allowed and Prism {target_prism} compatible"
                else:
                    node_result["recommendation"] = "No Go"
                    node_result["reason"] = f"Prism {target_prism} is not compatible with ESXi {target_esxi}"
                    node_result["remediation"].append(
                        f"Choose a Prism version compatible with ESXi {target_esxi}: {compatible_prisms}"
                    )
            else:
                # Check if there's a multi-step upgrade path
                path = find_upgrade_path(current, target_esxi, esxi_map)
                if path and len(path) > 1:
                    # Path exists (e.g., 7.0.3 -> 8.0.0 -> 8.0.1)
                    if prism_ok:
                        node_result["recommendation"] = "Go"
                        node_result["reason"] = f"Upgrade path available via staged upgrades: {' -> '.join(path)}. Prism {target_prism} compatible."
                    else:
                        node_result["recommendation"] = "No Go"
                        node_result["reason"] = f"Upgrade path available via staged upgrades, but Prism {target_prism} is not compatible with target ESXi {target_esxi}"
                        node_result["remediation"].append(
                            f"Choose a Prism version compatible with ESXi {target_esxi}: {compatible_prisms}. Then perform upgrades: {' -> '.join(path)}"
                        )
                    node_result["remediation"].append(
                        f"Perform staged upgrades: {' -> '.join(path)}"
                    )
                else:
                    node_result["recommendation"] = "No Go"
                    node_result["reason"] = f"No upgrade path from {current} to {target_esxi}"
                    node_result["remediation"].append(
                        f"Check compatibility matrix for supported upgrade paths from {current}"
                    )
                    if not prism_ok:
                        node_result["remediation"].append(
                            f"Target Prism {target_prism} is also not compatible with ESXi {target_esxi}"
                        )

        hardware_meta = hardware_models.get(hardware)
        if hardware:
            if hardware_meta:
                node_result["hardware_supported_esxi"] = hardware_meta.get("supported_esxi_versions", [])
                node_result["recommended_firmware_versions"] = hardware_meta.get("recommended_firmware_versions", [])
                if target_esxi not in hardware_meta.get("supported_esxi_versions", []):
                    node_result["hardware_status"] = "unsupported"
                    if node_result.get("recommendation") == "Go":
                        node_result["recommendation"] = "No Go"
                    node_result["reason"] += f" Hardware {hardware} supports ESXi {hardware_meta.get('supported_esxi_versions')} only."
                    node_result["remediation"].append(
                        f"HP DL370 Gen10 Server hardware is supported on ESXi versions {hardware_meta.get('supported_esxi_versions')}. Choose a supported ESXi target or use a different host model."
                    )
                else:
                    node_result["hardware_status"] = "ok"

                if firmware_ver:
                    if firmware_ver not in hardware_meta.get("recommended_firmware_versions", []):
                        node_result["firmware_status"] = "not_recommended"
                        node_result["remediation"].append(
                            f"Firmware {firmware_ver} on {hardware} is not a recommended version. Use {hardware_meta.get('recommended_firmware_versions')} for this server model."
                        )
                    else:
                        node_result["firmware_status"] = "ok"
                else:
                    node_result["firmware_status"] = "unknown"
            else:
                node_result["hardware_status"] = "unknown"
                node_result["firmware_status"] = "unknown"
                node_result["remediation"].append(
                    f"Hardware model '{hardware}' is not defined in compatibility metadata. Verify firmware and ESXi support for this server model."
                )
        else:
            node_result["hardware_status"] = "missing"
            node_result["firmware_status"] = "missing"
            node_result["remediation"].append(
                "Hardware model information is missing for this node. Add a supported server model and firmware version."
            )

        result["nodes"].append(node_result)

    # Component checks per node
    comp_results = []
    overall_component_issues = []
    for node in cluster.get("nodes", []):
        cname = node.get("name")
        node_comps = node.get("components", {})
        checks = []
        for comp_name, comp_meta in components_map.items():
            supported = comp_meta.get("supported_versions", [])
            found = node_comps.get(comp_name)
            if not found:
                checks.append({"component": comp_name, "status": "missing", "found": None, "supported": supported})
                overall_component_issues.append(f"{cname} missing component {comp_name}; install one of {supported}")
            elif found in supported:
                checks.append({"component": comp_name, "status": "ok", "found": found})
            else:
                checks.append({"component": comp_name, "status": "unsupported", "found": found, "supported": supported})
                overall_component_issues.append(
                    f"{cname} has unsupported {comp_name} {found}; upgrade to one of {supported}"
                )
        comp_results.append({"node": cname, "checks": checks})
    result["component_checks"] = comp_results
    if overall_component_issues:
        # Create solution-oriented remediation steps per component issue
        for node_comp_issue in comp_results:
            node = node_comp_issue.get("node")
            for chk in node_comp_issue.get("checks", []):
                if chk.get("status") != "ok":
                    comp = chk.get("component")
                    found = chk.get("found")
                    supported = chk.get("supported")
                    if chk.get("status") == "missing":
                        result["remediation"].append(
                            f"On {node}: component '{comp}' is missing. Recommended versions: {supported}. Steps:\n"
                            "1) Backup Prism/cluster configuration.\n"
                            "2) Schedule a maintenance window for the host.\n"
                            f"3) Install {comp} using the supported Prism Element procedure and target one of: {supported}.\n"
                            "4) Exit maintenance mode and verify the service is healthy."
                        )
                    else:
                        result["remediation"].append(
                            f"On {node}: {comp} version {found} is unsupported. Recommended upgrade targets: {supported}. Steps:\n"
                            "1) Backup Prism/cluster configuration.\n"
                            "2) Place the host into maintenance mode.\n"
                            f"3) Upgrade {comp} to a supported version (choose from: {supported}) using Prism UI or documented CLI.\n"
                            "4) Exit maintenance mode and validate services and logs."
                        )

    # Prism component check (simple)
    prism_compat_esxi = prism_map.get(target_prism, {}).get("compatible_esxi", [])
    prism_ok_overall = all(n.get("esxi_version") in prism_compat_esxi for n in cluster.get("nodes", []))
    result["prism_check"] = {
        "target_prism": target_prism,
        "compatible_with_all_nodes": prism_ok_overall,
        "compatible_esxi_list": prism_compat_esxi,
    }
    if not prism_ok_overall:
        # Provide solution-oriented choices to align Prism vs ESXi
        result["remediation"].append(
            f"Prism {target_prism} is not compatible with all nodes. Compatible ESXi for this Prism are: {prism_compat_esxi}."
        )
        result["remediation"].append(
            "Remediation options:\n"
            "Option A - Upgrade Prism to a compatible version:\n"
            "  1) Backup Prism configuration and cluster metadata.\n"
            "  2) Schedule maintenance and follow the vendor upgrade procedure (UI or CLI) to one of the compatible Prism versions listed above.\n"
            "  3) Verify cluster and host health after upgrade.\n"
            "Option B - Adjust upgrade plan to target an ESXi version compatible with the existing Prism:\n"
            "  1) Select a target ESXi from the compatible list and re-run validation.\n"
        )

    # DRS rule validation
    # Build VM -> host map
    vm_map: Dict[str, str] = {}
    for n in cluster.get("nodes", []):
        host = n.get("name")
        for vm in n.get("vms", []):
            vm_map[vm] = host

    drs_rules = []
    for rule in cluster.get("drs_rules", []):
        rname = rule.get("name")
        rtype = rule.get("type")
        vms = rule.get("vms", [])
        hosts = [vm_map.get(v) for v in vms]
        missing = [v for v, h in zip(vms, hosts) if h is None]
        if missing:
            drs_rules.append({"name": rname, "result": "invalid", "reason": f"Missing VM host assignments: {missing}"})
            continue

        unique_hosts = set(hosts)
        if rtype == "affinity":
            if len(unique_hosts) == 1:
                drs_rules.append({"name": rname, "result": "satisfied", "hosts": list(unique_hosts)})
            else:
                drs_rules.append({"name": rname, "result": "violated", "hosts": list(unique_hosts), "reason": "Affinity rule requires co-location"})
        elif rtype == "anti-affinity":
            if len(unique_hosts) == len(vms):
                drs_rules.append({"name": rname, "result": "satisfied", "hosts": list(unique_hosts)})
            else:
                drs_rules.append({"name": rname, "result": "violated", "hosts": list(unique_hosts), "reason": "Anti-affinity rule requires separation"})
        else:
            drs_rules.append({"name": rname, "result": "unknown", "reason": f"Unknown rule type: {rtype}"})

    result["drs_rules"] = drs_rules

    for rule in drs_rules:
        if rule.get("result") == "violated":
            result["remediation"].append(
                f"DRS rule '{rule.get('name')}' is violated: {rule.get('reason')}\n"
                "Suggested actions:\n"
                "  Option 1 - Remediate by moving VMs:\n"
                "    a) Identify the VMs and target hosts that satisfy the rule.\n"
                "    b) Use vMotion (or equivalent) to move VMs to the required hosts while respecting maintenance windows.\n"
                "    c) Re-evaluate the DRS rule.\n"
                "  Option 2 - Update rule configuration (use caution):\n"
                "    a) Review rule scope and intent.\n"
                "    b) Modify the rule to match current placement constraints if appropriate, then validate."
            )
        elif rule.get("result") == "invalid":
            result["remediation"].append(
                f"DRS rule '{rule.get('name')}' is invalid: {rule.get('reason')}\n"
                "Suggested action: Review the listed VMs and ensure they are assigned to hosts. Fix VM inventory or rule membership and re-run validation."
            )

    return result


def call_llm(prompt: str) -> str:
    """Stub: replace this with a real LLM call (Copilot/other) if desired.

    The project intentionally does not include credentials. To integrate a real LLM,
    implement a function here that calls the LLM provider and returns a plain English reply.
    """
    # Very small local 'LLM' simulation using rules — safe fallback
    return local_nlp_handler(prompt)


def local_nlp_handler(prompt: str) -> str:
    data = load_data()
    cluster = data.get("sample_cluster", {})

    p = prompt.lower().strip()
    # Quick patterns
    if re.search(r"(compatib|compatible).*prism", p):
        return f"This workspace contains compatibility metrics. Prism {cluster.get('prism_version')} is current. Sample compatible Prism versions and ESXi versions are in the metrics. Try: 'Can I upgrade my nodes to ESXi 8.0.1 with Prism 5.22?'"

    m = re.search(r"upgrade.*esxi.*(\d+\.\d+\.\d+)", p)
    prism_m = re.search(r"prism.*(\d+\.\d+)", p)
    if m:
        target_esxi = m.group(1)
        target_prism = prism_m.group(1) if prism_m else cluster.get("prism_version")
        val = validate_upgrade(target_esxi, target_prism, cluster)
        summary = []
        for n in val["nodes"]:
            summary.append(f"{n['name']}: {n['recommendation']} ({n['reason']})")
        prism_check = val.get("prism_check", {})
        # Component summary
        comp_lines = []
        for c in val.get("component_checks", []):
            node = c.get("node")
            for chk in c.get("checks", []):
                status = chk.get("status")
                comp = chk.get("component")
                found = chk.get("found")
                if status == "ok":
                    comp_lines.append(f"{node} - {comp}: OK ({found})")
                else:
                    comp_lines.append(f"{node} - {comp}: {status} ({found})")

        # DRS rules summary
        drs_lines = []
        for r in val.get("drs_rules", []):
            drs_lines.append(f"Rule {r.get('name')}: {r.get('result')}" + (f" - {r.get('reason')}" if r.get('reason') else ""))

        parts = [f"Cluster: {val['cluster']}", f"Prism target: {prism_check.get('target_prism')}", "Node results:", *summary]
        if comp_lines:
            parts.extend(["\nComponent checks:", *comp_lines])
        if drs_lines:
            parts.extend(["\nDRS rules:", *drs_lines])
        return "\n".join(parts)

    if "dashboard" in p:
        return "I can generate a minimal dashboard. Click 'Generate Dashboard' in the chat to create it."

    # Default help
    samples = [
        "Can I upgrade my nodes to ESXi 8.0.1 with Prism 5.22?",
        "Show compatibility for Prism versions",
        "Generate a dashboard for ESXi upgrade status"
    ]
    return "I can answer questions about ESXi/Prism compatibility. Sample queries:\n- " + "\n- ".join(samples)


def handle_query(query: str) -> Dict[str, Any]:
    """Returns a structured response with fields `source` and `text`.

    `source` indicates whether it was handled locally or by an LLM.
    """
    # In this sample we only use the local handler, but keep abstraction for LLM.
    text = call_llm(query)
    return {"source": "local-simulated-copilot", "text": text}
