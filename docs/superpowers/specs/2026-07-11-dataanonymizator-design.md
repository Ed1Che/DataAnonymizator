# DataAnonymizator — Design Specification

**Date:** 2026-07-11
**Status:** Approved (design supplied in full by project owner; recorded here verbatim in condensed form with engineering decisions made explicit)

## 1. Purpose

An end-to-end privacy engineering pipeline that transforms sensitive, synthetic
financial/health survey records (modelled on data collected from women in Kenyan
communities) into a research-ready dataset that resists direct and indirect
re-identification. Portfolio project demonstrating Responsible AI, Data
Governance, Privacy Engineering, and NLP pre-processing practice — **not** an
analytics project.

## 2. Scope

In scope: synthetic data generation, PII detection, pseudonymization, masking,
hashing, generalization, free-text redaction (Swahili/Sheng/English),
k-anonymity, risk reporting, audit logging, export (CSV/JSON/SQLite), CLI,
YAML-configurable rules, documentation suite (PIA, threat model, governance
protocol, Kenya DPA 2019 mapping), tests (>90% coverage), Dockerfile.

Out of scope (documented as future work): Streamlit dashboard, REST API,
PostgreSQL deployment, Presidio integration (optional adapter interface left
open), differential privacy beyond a documented discussion.

## 3. Key engineering decisions

| Decision | Choice | Rationale |
|---|---|---|
| Package layout | Single installable package `src/dataanonymizator/` with submodules `masking`, `pseudonymization`, `kanonymity`, `text_processing`, `generalization`, `reporting`, `utils`, `pipeline.py` | Proper namespacing; avoids polluting top-level import space with generic names like `masking` |
| NER engine | Regex + curated Kenyan/Swahili dictionaries + rule-based recognizers as the **core**; spaCy behind an optional adapter | spaCy ships no Swahili model; English NER underperforms on Sheng. Deterministic recognizers are auditable and testable |
| Database | SQLite via SQLAlchemy 2.0 ORM; `DATABASE_URL` env var allows PostgreSQL | Zero-infrastructure default, enterprise-ready escape hatch |
| Hashing | SHA-256 with installation-specific salt/pepper from env (`HASH_SALT`) | Defends against rainbow-table reversal of low-entropy national IDs |
| Pseudonyms | Deterministic mapping table (`Participant_NNNNN`) kept in a **separate** linkage store, never exported with research output | Mirrors real pseudonymization practice: re-identification key held apart under access control |
| k-anonymity | Generalization-hierarchy + suppression greedy algorithm over configurable quasi-identifiers, configurable k (3/5/10) | Simple, explainable, reportable |
| Config | `config/anonymization_rules.yaml` drives field→technique mapping, bucket sizes, k, QI list | Policy-as-code; rules reviewable by governance staff |
| Raw vs processed | `data/raw/` (600-permission, gitignored) vs `data/processed/` and `data/output/` (read-only files after export) | Separation of duties, least privilege |
| Audit | Append-only JSONL audit log of every pipeline stage: counts, config hash, timestamps — never record values | Auditability without creating a new PII store |

## 4. Architecture (pipeline stages)

```
seed (Faker, synthetic) → data/raw/femdiginomics.db
  → validate (schema + completeness)
  → detect PII (structured field scan + free-text recognizers)
  → pseudonymize (names → Participant_NNNNN; national ID → salted SHA-256)
  → mask (phone 0712****78)
  → redact narratives ([NAME] [PHONE] [AMOUNT] [CHAMA] [LOCATION] [HOSPITAL] [SCHOOL] [DATE] [ID])
  → generalize (age→5y bands, income/savings/debt/loan/health→KES 1,000 buckets,
                street/settlement→dropped, ward→sub-county on demand, date→month)
  → k-anonymity (generalize QIs up hierarchy, suppress residual small groups)
  → risk assessment + reports (markdown + JSON)
  → export CSV / JSON / SQLite to data/output/ (read-only)
```

Every stage is a class implementing `PipelineStage.run(df, context) -> df`,
registered in `pipeline.py`; stages log to the audit trail via `context`.

## 5. Data model

`participants_raw` table: participant_id, full_name, age, phone_number,
national_id, county, sub_county, ward, settlement, street, occupation,
monthly_income, household_size, education, marital_status, savings_balance,
debt_balance, loan_amount, health_expenses, chama_name, chama_contribution,
children_count, narrative, collection_date. ≥500 synthetic rows, Kenyan
geography (real county/sub-county/ward names, fictional people), Swahili/Sheng
narratives generated from templates with slot-filling.

## 6. Testing

pytest with coverage ≥90% on `src/`. Unit tests per transform (masking,
hashing, pseudonyms, bucketing, age bands, location generalization, date
generalization, every text recognizer, k-anonymity math) plus an end-to-end
pipeline test on a small fixture and a "no PII leaks" assertion test that scans
final output for known seeded PII values.

## 7. Compliance & documentation set

docs/: architecture.md (+ mermaid diagrams), privacy-impact-assessment.md,
threat-model.md (re-identification, linkage, inference, insider, model
inversion), governance-protocol.md (lifecycle, access, retention, deletion,
minimization, purpose limitation), kenya-data-protection-act.md (section-level
mapping incl. ODPC guidance), anonymization-policy.md (technique definitions:
pseudonymization vs anonymization vs encryption vs masking vs generalization vs
suppression), risk-register.md.
