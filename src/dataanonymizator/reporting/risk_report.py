"""Render pipeline run statistics as human (Markdown) and machine (JSON) reports.

Reports contain only aggregates — counts, rates, hashes of configs — so they
can be shared with governance reviewers without access controls.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _fmt_pct(value: float) -> str:
    return f"{value:.1%}"


def render_markdown_report(stats: dict[str, Any]) -> str:
    """Build the anonymization & risk report as Markdown."""
    ka = stats.get("k_anonymity", {})
    redaction = stats.get("redaction", {})
    pii = stats.get("pii_detection", {})
    transforms = stats.get("transformations", {})
    validation = stats.get("validation", {})

    lines: list[str] = [
        "# Anonymization & Re-identification Risk Report",
        "",
        f"- **Run ID:** `{stats.get('run_id', 'n/a')}`",
        f"- **Timestamp (UTC):** {stats.get('timestamp', 'n/a')}",
        "- **Policy hash (anonymization_rules.yaml, SHA-256):** "
        f"`{stats.get('policy_hash', 'n/a')}`",
        f"- **Records ingested:** {validation.get('records', 'n/a')}",
        "",
        "## 1. PII detected",
        "",
        "| Location | Entity type | Occurrences |",
        "|---|---|---|",
    ]
    for column, count in sorted(pii.get("structured", {}).items()):
        lines.append(f"| structured field | `{column}` | {count} |")
    for label, count in sorted(redaction.get("by_label", {}).items()):
        lines.append(f"| narrative text | {label} | {count} |")

    lines += [
        "",
        "## 2. Transformations applied",
        "",
    ]
    for action, columns in sorted(transforms.items()):
        if columns:
            listed = ", ".join(f"`{c}`" for c in columns)
            lines.append(f"- **{action.replace('_', ' ').capitalize()}:** {listed}")

    lines += [
        "",
        "## 3. Narrative redaction",
        "",
        f"- Narratives processed: {redaction.get('narratives_processed', 0)}",
        f"- Narratives containing PII: {redaction.get('narratives_redacted', 0)}",
        f"- Total entities redacted: {redaction.get('total_redactions', 0)}",
        "",
        "## 4. k-anonymity",
        "",
        f"- k required: **{ka.get('k', 'n/a')}** over QIs "
        f"{', '.join(f'`{q}`' for q in ka.get('quasi_identifiers', []))}",
        f"- Records before / after: {ka.get('records_before', 0)} / {ka.get('records_after', 0)}",
        f"- Records violating k before enforcement: {ka.get('violating_records_before', 0)}",
        f"- Suppressed records: {ka.get('suppressed_records', 0)} "
        f"({_fmt_pct(ka.get('suppression_rate', 0.0))})",
        f"- Smallest group size: {ka.get('min_group_size_before', 0)} → "
        f"{ka.get('min_group_size_after', 0)}",
        f"- Max re-identification probability: "
        f"{_fmt_pct(ka.get('max_reid_probability_before', 1.0))} → "
        f"{_fmt_pct(ka.get('max_reid_probability_after', 0.0))}",
        "",
        "### Generalization ladder",
        "",
    ]
    steps = ka.get("steps", [])
    if steps:
        lines += ["| Step | Violations before | Violations after |", "|---|---|---|"]
        lines += [
            f"| {s['description']} | {s['violating_before']} | {s['violating_after']} |"
            for s in steps
        ]
    else:
        lines.append("_No generalization needed: dataset already satisfied k._")

    residual = stats.get("residual_risk", {})
    lines += [
        "",
        "## 5. Residual risk assessment",
        "",
        f"- Every published record now shares its quasi-identifier combination with at least "
        f"{ka.get('min_group_size_after', 0)} records "
        f"(prosecutor-model re-identification probability ≤ "
        f"{_fmt_pct(ka.get('max_reid_probability_after', 0.0))}).",
        "- Free-text redaction is deterministic (regex + dictionaries + rules); novel entity "
        "spellings outside the pattern space may survive. Sample-audit narratives before "
        "publication (see docs/privacy-impact-assessment.md §6).",
        "- Hashed national IDs remain pseudonymous, not anonymous: the salt holder can "
        "re-compute. The salt must stay in the environment, never in the repository.",
    ]
    for note in residual.get("notes", []):
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)


def write_reports(stats: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    """Write Markdown + JSON reports; returns their paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / "risk_report.md"
    json_path = output_dir / "risk_report.json"
    md_path.write_text(render_markdown_report(stats), encoding="utf-8")
    json_path.write_text(json.dumps(stats, indent=2, default=str), encoding="utf-8")
    return md_path, json_path
