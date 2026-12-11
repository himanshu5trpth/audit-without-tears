"""Domain engine for Audit Without Tears (audittrail)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from evidence_store import EvidenceStore, SourceRecord, TenantIsolationError
from neurosymbolic import (
    GateDecision,
    GateInput,
    KGNode,
    KnowledgeHyperGraph,
    QualifiedRelation,
    WorkflowDAG,
    check_required_event,
    draft_gate,
    sanitize_untrusted_text,
)
from ontology_io import export_jsonld, validate_graph_shapes

SKILL_NAME = 'Audit Without Tears'
SKILL_SLUG = 'audit-without-tears'
ALIAS = 'audittrail'
VERSION = "0.1.0"
QUIP = 'Collecting versioned quality-audit receipts once instead of recreating the same spreadsheet every quarter.'


def run_workflow(
    data: Dict[str, Any],
    subcommand: str = 'run',
    dry_run: bool = False,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    tenant_id = str(data.get("tenant_id") or (config or {}).get("tenant_id") or "")
    subject_id = str(data.get("subject_id") or "")
    policy_version = data.get("policy_version")
    feed_current = bool(data.get("feed_current", False))
    scope_complete = bool(data.get("scope_complete", False))

    if not tenant_id:
        raise TenantIsolationError("Missing tenant_id; cross-tenant guard blocked execution.")

    store = EvidenceStore(tenant_id=tenant_id)
    graph = KnowledgeHyperGraph(tenant_id=tenant_id)
    dag = WorkflowDAG()

    encs = data.get("encounters", [])
    findings = []
    gaps = False
    for e in encs:
        eid = e["id"]
        graph.add_node(KGNode(eid, "DenominatorCandidate", f"{eid}: {e['criterion']}", {"evidence_present": e["evidence_present"]}))
        if e["evidence_present"] and e.get("source_ref"):
            findings.append({"kind": "evidence_verified", "status": "observed", "item": eid, "detail": f"Criterion '{e['criterion']}' linked to {e['source_ref']}.", "owner": "none"})
            graph.add_hyperedge(QualifiedRelation(f"ev-{eid}", "CriterionEvaluation", {"encounter": eid, "criterion": e["criterion"], "source": e["source_ref"]}, (eid, e["source_ref"]), "qi-audit", str(policy_version or "v1"), "observed"))
        elif not scope_complete or not feed_current:
            gaps = True
            findings.append({"kind": "coverage_limitation", "status": "unknown", "item": eid, "detail": f"Scope incomplete for '{e['criterion']}'; report coverage limitation (never infer noncompliance).", "owner": "qi-reviewer"})
        else:
            gaps = True
            findings.append({"kind": "missing_receipt", "status": "not_observed", "item": eid, "detail": f"No evidence observed for '{e['criterion']}' in declared complete scope.", "owner": "qi-reviewer"})

    decision = draft_gate(GateInput(
        tenant_matches=True,
        subject_verified=bool(subject_id),
        authorized=True,
        source_current=feed_current,
        evidence_complete=scope_complete and not gaps,
        conflict_present=False,
        policy_version_known=bool(policy_version),
    ))

    repo_root = Path(__file__).resolve().parents[3]
    ctx_path = repo_root / "ontology" / "context.jsonld"
    if not ctx_path.exists():
        ctx_path = Path(__file__).resolve().parents[1] / "assets" / "context.jsonld"
    jsonld = export_jsonld(graph, ctx_path)
    shape_errors = validate_graph_shapes(jsonld)
    if shape_errors:
        decision = GateDecision.REVIEW

    return {
        "skill": SKILL_NAME,
        "slug": SKILL_SLUG,
        "alias": ALIAS,
        "version": VERSION,
        "subcommand": subcommand,
        "dry_run": dry_run,
        "tenant_id": tenant_id,
        "subject_id": subject_id,
        "decision": decision.value,
        "feed_current": feed_current,
        "scope_complete": scope_complete,
        "findings": findings,
        "shape_errors": shape_errors,
        "record_count": len(store.all_records()),
        "node_count": len(graph.nodes),
        "hyperedge_count": len(graph.hyperedges),
        "jsonld": jsonld,
    }
