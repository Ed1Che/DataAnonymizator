# Threat Model

Scope: the anonymization pipeline, its data zones, and the published
research dataset. The participants are women in low-income settlements
sharing financial and health information — a population for whom
re-identification is not an abstract harm (debt collectors, abusive
partners, stigma around health spending and group finances).

## Assets

| Asset | Where | Impact if compromised |
|---|---|---|
| A1. Raw participant records | `data/raw/femdiginomics.db` | Direct exposure of identity + finances + health |
| A2. Pseudonym linkage store | `data/raw/linkage_store.json` | Re-links every published record to a participant ID |
| A3. Hash salt | `.env` / environment | Enables brute-force recovery of national IDs from hashes (~10⁸ ID space) |
| A4. Published research dataset | `data/output/` | Re-identification via residual quasi-identifiers |
| A5. Audit & application logs | `logs/` | PII leakage through careless logging |

## Adversaries

- **T1 — Motivated acquaintance / "nosy neighbour"**: knows one woman's
  ward, age, occupation, chama; searches the published dataset for her.
- **T2 — Journalist / researcher (demonstration attack)**: links the
  dataset against public records or another leaked dataset.
- **T3 — Malicious insider**: staff member with repository or server access
  seeking raw data or the linkage key.
- **T4 — External attacker**: compromises the host or the repo supply chain.
- **T5 — Downstream ML team (unintentional)**: trains a model on the data;
  the model memorizes or allows inversion/membership inference.

## Attacks and mitigations

### 1. Re-identification by quasi-identifier linkage (T1, T2 → A4)
Attack: filter the published data on age band + ward + occupation +
household size until one record remains.
Mitigations: k-anonymity with configurable k (default 5) over exactly those
attributes; generalization ladder to county level; suppression of residual
small groups; risk stage re-verifies the smallest group before export;
report publishes the max re-identification probability (1/k).
**Residual:** attacker knowledge outside the QI set (e.g. "she mentioned a
loan of exactly KES 7,350") — mitigated by bucketing amounts and redacting
them in narratives.

### 2. Narrative content leakage (T1, T2 → A4)
Attack: free text mentions "Upendo Chama huko Kibera Soweto" — group + place
identifies a member even with clean structured fields.
Mitigations: multi-recognizer redaction (regex, dictionaries, rules) with a
fail-closed bias; the entity dictionaries are the same ones used to generate
data, guaranteeing recall on known entities; leak scan for all captured
direct identifiers before export.
**Residual:** novel spellings ("Up3ndo") and oblique references ("chama
yetu ya mtaa wa tatu"). Controls: pre-publication sample audit (PIA §6),
extensible dictionaries.

### 3. Linkage through the pseudonym key or salt (T3 → A2, A3)
Attack: insider reads `linkage_store.json` or `HASH_SALT` and joins them to
the published dataset.
Mitigations: both live only in the raw zone / environment; linkage store is
chmod 0600; `.env` and `data/raw/` are gitignored **and** blocked by a
pre-commit hook; role separation documented in the governance protocol
(data engineer runs the pipeline; custodian holds the key; researchers see
only `data/output/`).
**Residual:** an OS-level administrator can read anything — accepted and
logged; production deployments should move the salt to a secrets manager.

### 4. Hash reversal of national IDs (T2, T4 → A4)
Attack: Kenyan IDs are 7–8 digits; an unsalted SHA-256 table of the whole
space takes minutes to build.
Mitigations: HMAC-SHA-256 with an installation-specific salt; empty or
placeholder salts are refused at startup (`ConfigError`).
**Residual:** salt compromise (see #3). Rotation breaks longitudinal
linkage and therefore requires governance sign-off.

### 5. Data leakage via logs, audit trail, or error messages (T4, T5 → A5)
Attack: a stack trace or debug log prints a row of raw data.
Mitigations: logging filter scrubs phone/ID-shaped strings from every log
record; the audit logger *rejects* detail keys named like values
(`national_id=…` raises); tests assert that no seeded identifier appears in
the audit log.
**Residual:** free-form exception text from third-party libraries; run
level defaults to INFO.

### 6. Raw data committed to version control (T4 → A1)
Attack: `git add -f data/raw/…` or a novice commit of the SQLite file.
Mitigations: `.gitignore`; pre-commit hook that hard-fails on
`data/raw/**`, `database/*.db`, and `.env`; CONTRIBUTING policy: PRs with
real-looking data are closed on sight.

### 7. Inference attacks on published aggregates (T2 → A4)
Attack: combine the risk report's group statistics with the dataset to
infer suppressed records' attributes.
Mitigations: the report contains only counts and rates, never group keys;
suppressed records are absent, not flagged.
**Residual:** low; accepted.

### 8. Model inversion / membership inference downstream (T5 → A4)
Attack: an NLP model trained on redacted narratives memorizes rare strings;
membership inference reveals a woman took part in the study.
Mitigations: entity content is removed before training data exists;
governance protocol requires downstream users to sign purpose-limitation
terms; participation itself is treated as confidential.
**Residual:** memorization of unusual phrasing. Recommended future work:
differential-privacy fine-tuning (DP-SGD) for models trained on this data,
and canary-based memorization audits.

### 9. Malicious rules change (T3 → A4)
Attack: an insider edits `anonymization_rules.yaml` (e.g. `k: 1`,
`technique: keep` on phone numbers) and re-runs the pipeline.
Mitigations: policy hash recorded in every audit event and printed in the
risk report; rules changes require review per governance protocol; the
suppression-budget and leak-scan checks run regardless of configuration.

## Assumptions

- The host OS and Python supply chain are trusted (pinned requirements,
  pre-commit `detect-private-key`, no network calls at runtime).
- All current data is synthetic; the model above is written for the day it
  isn't.
