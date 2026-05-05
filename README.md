# Deprecated Scope Registry Compiler

Self-contained Python compiler for turning sanitized task-state evidence into a canonical deprecated-scope registry for Hive Mind generation preflights.

The compiler is designed to help generation guards suppress stale, cancelled, already-rewarded, or off-grid workstream issuance while preserving explicit manual-review paths for legitimate adjacent work.

## What It Emits

Running the script prints deterministic JSON with:

- `registry_version`
- `source_record_count`
- `deprecated_scope_count`
- `sanctioned_scope_count`
- `ambiguous_scope_count`
- `evidence_strength_counts`
- `compiled_scope_rules`
- `exception_rules`
- `generator_preflight_contract`
- `prioritized_registry_update_queue`
- `regression_case_count`

## How It Works

The compiler uses embedded sanitized fixtures only. It does not read external data, call APIs, or require credentials.

It normalizes task titles and objectives, extracts candidate scope terms through deterministic alias matching, classifies each scope as sanctioned, deprecated, or ambiguous, then assigns evidence strength from task status, refusal reason, and mission alignment.

The output registry separates:

- deny rules for deprecated or off-grid scopes
- allow rules for sanctioned adjacent scopes
- ambiguity rules that require manual review
- exception rules for explicit adjacent-work approvals
- a prioritized update queue for downstream guard state updates

## Usage

```bash
python deprecated_scope_registry_compiler.py
```

The script uses only the Python standard library.

## Downstream Guard Contract

Hive Mind generation preflights should ingest `prioritized_registry_update_queue` in ascending `priority` order. Priority `1` deny rules must be applied before manual-review exception paths and allowlist confirmations, so stale or off-grid issuance is blocked before adjacent legitimate work is evaluated.

## Sensitive Data Posture

This repository intentionally contains only sanitized fixture data. It does not contain private keys, wallet seeds, service tokens, account credentials, host credentials, production endpoints, or live task records.

## License

MIT
