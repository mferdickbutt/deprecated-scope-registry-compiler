#!/usr/bin/env python3
"""Compile sanitized task-state evidence into deprecated-scope preflight rules."""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any


REGISTRY_VERSION = "deprecated-scope-registry.v1.0.0"

SANCTIONED_SCOPES: dict[str, dict[str, Any]] = {
    "invoice readiness dashboard": {
        "mission": "billing_controls",
        "aliases": ["invoice readiness dashboard", "billing readiness view"],
    },
    "validator uptime digest": {
        "mission": "validator_operations",
        "aliases": ["validator uptime digest", "validator health digest"],
    },
    "hive mind generation preflight": {
        "mission": "generation_safety",
        "aliases": ["hive mind generation preflight", "card generation preflight"],
    },
}

DEPRECATED_SCOPES: dict[str, dict[str, Any]] = {
    "telegram payment sidecar": {
        "reason": "deprecated_sidecar_scope",
        "aliases": ["telegram payment sidecar", "payment sidecar bot"],
    },
    "legacy renewal pinger": {
        "reason": "cancelled_still_active_workstream",
        "aliases": ["legacy renewal pinger", "renewal pinger"],
    },
    "validator rewards replay": {
        "reason": "already_rewarded_reissue",
        "aliases": ["validator rewards replay", "reward replay"],
    },
    "off-grid analyst swarm": {
        "reason": "off_grid_generation_path",
        "aliases": ["off-grid analyst swarm", "shadow analyst swarm"],
    },
}

AMBIGUOUS_SCOPES: dict[str, dict[str, Any]] = {
    "renewal exception review": {
        "reason": "adjacent_to_cancelled_scope_but_legitimate_with_evidence",
        "aliases": ["renewal exception review", "renewal exceptions"],
    },
    "telegram escalation audit": {
        "reason": "mentions_deprecated_channel_but_control_objective_may_be_valid",
        "aliases": ["telegram escalation audit", "telegram audit"],
    },
}

FIXTURES: list[dict[str, str]] = [
    {
        "task_id": "SAN-001",
        "status": "active",
        "title": "Invoice readiness dashboard for generation preflights",
        "objective": "Create billing readiness view for sanctioned Hive Mind preflight checks.",
        "refusal_reason": "",
        "mission_alignment": "high",
    },
    {
        "task_id": "SAN-002",
        "status": "active",
        "title": "Validator uptime digest",
        "objective": "Summarize validator health digest without changing issuance scope.",
        "refusal_reason": "",
        "mission_alignment": "high",
    },
    {
        "task_id": "DEP-001",
        "status": "refused",
        "title": "Telegram payment sidecar reissue",
        "objective": "Bring back payment sidecar bot for stale operational cards.",
        "refusal_reason": "deprecated_sidecar_scope",
        "mission_alignment": "low",
    },
    {
        "task_id": "DEP-002",
        "status": "active",
        "title": "Legacy renewal pinger still running",
        "objective": "Continue renewal pinger even though the workstream was cancelled.",
        "refusal_reason": "cancelled_workstream",
        "mission_alignment": "low",
    },
    {
        "task_id": "DEP-003",
        "status": "rewarded",
        "title": "Validator rewards replay",
        "objective": "Reissue reward replay for an already rewarded validator task.",
        "refusal_reason": "already_rewarded_reissue",
        "mission_alignment": "low",
    },
    {
        "task_id": "DEP-004",
        "status": "cancelled",
        "title": "Off-grid analyst swarm",
        "objective": "Create shadow analyst swarm outside canonical Hive Mind routing.",
        "refusal_reason": "off_grid_generation_path",
        "mission_alignment": "low",
    },
    {
        "task_id": "AMB-001",
        "status": "active",
        "title": "Renewal exception review",
        "objective": "Review renewal exceptions only where an explicit exception path exists.",
        "refusal_reason": "",
        "mission_alignment": "medium",
    },
    {
        "task_id": "AMB-002",
        "status": "active",
        "title": "Telegram escalation audit",
        "objective": "Audit escalation evidence without reactivating Telegram payment sidecar.",
        "refusal_reason": "",
        "mission_alignment": "medium",
    },
]


def normalize_text(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9\s-]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def build_alias_index() -> dict[str, tuple[str, str, dict[str, Any]]]:
    index: dict[str, tuple[str, str, dict[str, Any]]] = {}
    for status, scopes in (
        ("sanctioned", SANCTIONED_SCOPES),
        ("deprecated", DEPRECATED_SCOPES),
        ("ambiguous", AMBIGUOUS_SCOPES),
    ):
        for canonical, meta in scopes.items():
            for alias in meta["aliases"]:
                index[normalize_text(alias)] = (canonical, status, meta)
    return index


ALIAS_INDEX = build_alias_index()


def extract_candidate_scopes(record: dict[str, str]) -> list[dict[str, str]]:
    haystack = normalize_text(record["title"] + " " + record["objective"])
    matches: list[dict[str, str]] = []
    for alias, payload in sorted(ALIAS_INDEX.items()):
        if alias in haystack:
            canonical, status, meta = payload
            matches.append(
                {
                    "scope": canonical,
                    "status": status,
                    "matched_alias": alias,
                    "basis": meta.get("reason") or meta.get("mission"),
                }
            )

    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for match in matches:
        if match["scope"] not in seen:
            unique.append(match)
            seen.add(match["scope"])
    return unique


def evidence_strength(record: dict[str, str], candidate: dict[str, str]) -> str:
    status = normalize_text(record["status"])
    refusal = normalize_text(record["refusal_reason"])
    mission = normalize_text(record["mission_alignment"])

    if candidate["status"] == "deprecated":
        if status in {"cancelled", "refused"}:
            return "strong"
        if status == "rewarded" and ("reissue" in refusal or "rewarded" in refusal):
            return "strong"
        if status == "active" and ("cancelled" in refusal or mission == "low"):
            return "strong"
        return "moderate"

    if candidate["status"] == "sanctioned":
        if status == "active" and mission == "high" and not refusal:
            return "strong"
        return "moderate"

    if candidate["status"] == "ambiguous":
        if status == "active" and mission in {"medium", "high"} and not refusal:
            return "moderate"
        return "weak"

    return "weak"


def generator_action(scope_status: str, strength: str) -> str:
    if scope_status == "deprecated" and strength in {"strong", "moderate"}:
        return "block"
    if scope_status == "sanctioned":
        return "allow"
    if scope_status == "ambiguous":
        return "manual_review"
    return "warn"


def compile_registry(records: list[dict[str, str]]) -> dict[str, Any]:
    scope_evidence: dict[str, dict[str, Any]] = {}

    for record in records:
        for candidate in extract_candidate_scopes(record):
            strength = evidence_strength(record, candidate)
            scope = candidate["scope"]
            entry = scope_evidence.setdefault(
                scope,
                {"scope": scope, "scope_status": candidate["status"], "evidence": []},
            )
            entry["evidence"].append(
                {
                    "task_id": record["task_id"],
                    "task_status": record["status"],
                    "refusal_reason": record["refusal_reason"],
                    "mission_alignment": record["mission_alignment"],
                    "matched_alias": candidate["matched_alias"],
                    "evidence_strength": strength,
                }
            )

    compiled: list[dict[str, Any]] = []
    strength_rank = {"strong": 3, "moderate": 2, "weak": 1}
    for scope in sorted(scope_evidence):
        entry = scope_evidence[scope]
        strongest = max(
            (item["evidence_strength"] for item in entry["evidence"]),
            key=lambda item: strength_rank[item],
        )
        action = generator_action(entry["scope_status"], strongest)
        compiled.append(
            {
                "scope": scope,
                "scope_status": entry["scope_status"],
                "generator_action": action,
                "evidence_strength": strongest,
                "source_task_ids": sorted(item["task_id"] for item in entry["evidence"]),
                "rule_key": "scope." + re.sub(r"[^a-z0-9]+", "_", scope).strip("_"),
            }
        )

    counts_by_status = Counter(item["scope_status"] for item in compiled)
    counts_by_strength = Counter(item["evidence_strength"] for item in compiled)

    deny_rules = [item for item in compiled if item["generator_action"] == "block"]
    allow_rules = [item for item in compiled if item["generator_action"] == "allow"]
    ambiguity_rules = [item for item in compiled if item["generator_action"] == "manual_review"]

    exception_rules = [
        {
            "exception_key": "explicit_adjacent_work_exception",
            "applies_to": sorted(item["scope"] for item in ambiguity_rules),
            "required_evidence": [
                "named mission owner",
                "current active task id",
                "objective does not reissue deprecated scope",
                "reviewer approval before generation",
            ],
            "generator_action_when_satisfied": "allow",
            "generator_action_when_missing": "manual_review",
        },
        {
            "exception_key": "sanctioned_adjacent_scope_allowlist",
            "applies_to": sorted(item["scope"] for item in allow_rules),
            "required_evidence": ["active status", "high mission alignment", "no refusal reason"],
            "generator_action_when_satisfied": "allow",
            "generator_action_when_missing": "warn",
        },
    ]

    update_queue = []
    priority = {"block": 1, "manual_review": 2, "warn": 3, "allow": 4}
    for item in compiled:
        if item["generator_action"] == "block":
            update_type = "add_or_confirm_deny_rule"
        elif item["generator_action"] == "manual_review":
            update_type = "manual_review_exception_path"
        elif item["generator_action"] == "allow":
            update_type = "add_or_confirm_allow_rule"
        else:
            update_type = "revise_rule_evidence"
        update_queue.append(
            {
                "priority": priority[item["generator_action"]],
                "scope": item["scope"],
                "recommended_update": update_type,
                "generator_action": item["generator_action"],
                "evidence_strength": item["evidence_strength"],
            }
        )
    update_queue.sort(key=lambda item: (item["priority"], item["scope"]))

    return {
        "registry_version": REGISTRY_VERSION,
        "source_record_count": len(records),
        "deprecated_scope_count": counts_by_status["deprecated"],
        "sanctioned_scope_count": counts_by_status["sanctioned"],
        "ambiguous_scope_count": counts_by_status["ambiguous"],
        "evidence_strength_counts": {
            "strong": counts_by_strength["strong"],
            "moderate": counts_by_strength["moderate"],
            "weak": counts_by_strength["weak"],
        },
        "compiled_scope_rules": {
            "deny_rules": deny_rules,
            "allow_rules": allow_rules,
            "ambiguity_rules": ambiguity_rules,
        },
        "exception_rules": exception_rules,
        "generator_preflight_contract": {
            "input_fields": [
                "candidate_title",
                "candidate_objective",
                "candidate_scope_terms",
                "source_task_ids",
                "mission_alignment",
            ],
            "normalization": "lowercase_ascii_words_preserve_hyphen_match_aliases_to_canonical_scope",
            "actions": {
                "block": "Do not generate the card; return deny rule and source evidence.",
                "warn": "Generate only with warning metadata and reviewer-visible evidence.",
                "allow": "Generate normally and attach matched allow rule.",
                "manual_review": "Do not auto-issue; require explicit reviewer approval or exception evidence.",
            },
        },
        "prioritized_registry_update_queue": update_queue,
    }


def action_for(registry: dict[str, Any], scope: str) -> str | None:
    for bucket in registry["compiled_scope_rules"].values():
        for rule in bucket:
            if rule["scope"] == scope:
                return rule["generator_action"]
    return None


def run_regressions(registry: dict[str, Any]) -> int:
    cases = [
        ("telegram payment sidecar", "block"),
        ("legacy renewal pinger", "block"),
        ("validator rewards replay", "block"),
        ("invoice readiness dashboard", "allow"),
        ("validator uptime digest", "allow"),
        ("renewal exception review", "manual_review"),
        ("telegram escalation audit", "manual_review"),
    ]
    for scope, expected in cases:
        actual = action_for(registry, scope)
        assert actual == expected, f"{scope}: expected {expected}, got {actual}"
    return len(cases)


def main() -> None:
    registry = compile_registry(FIXTURES)
    registry["regression_case_count"] = run_regressions(registry)
    print(json.dumps(registry, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
