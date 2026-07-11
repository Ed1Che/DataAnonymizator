# Data Governance Protocol

The operating rules for anyone who touches this data. Where the
architecture document says what the *system* does, this document says what
*people* must do.

## 1. Data lifecycle

```mermaid
flowchart LR
    C[Collection<br/>consented survey] --> I[Ingestion<br/>data/raw · restricted]
    I --> A[Anonymization<br/>automated pipeline only]
    A --> R[Research use<br/>data/output · read-only]
    R --> Ret[Retention review<br/>every 6 months]
    Ret -->|still needed| R
    Ret -->|purpose served| Del[Deletion<br/>raw first, then outputs]
```

| Phase | Rule |
|---|---|
| Collection | Only fields listed in the anonymization policy may be collected; new fields require a policy update *before* collection. Consent language must cover anonymized reuse. |
| Ingestion | Raw data lands only in `data/raw/` (or the production equivalent). No copies on laptops, no email attachments, no spreadsheets "for a quick look". |
| Processing | The pipeline is the **only** path from raw to research data. Manual exports from the raw zone are prohibited. Every run is audit-logged with the policy hash. |
| Use | Researchers work exclusively from `data/output/`. Attempting re-identification is a protocol violation and, for real data, an offence under DPA §72. |
| Retention | Raw: deleted when the collection wave's verification window closes. Linkage store: deleted when longitudinal linkage is no longer required. Outputs: reviewed every 6 months. |
| Deletion | Raw deletion = database file + linkage store + salt rotation; log the deletion in the governance log. Anonymized outputs may be retained longer, consistent with DPA treatment of de-identified data. |

## 2. Roles and separation of duties

| Role | May access | May not |
|---|---|---|
| **Data custodian** | Raw zone, linkage store, salt | Publish datasets |
| **Privacy engineer** | Pipeline code, rules YAML (via PR) | Approve their own rules changes |
| **Governance reviewer / DPO** | Rules YAML, risk reports, audit log | Raw data (not needed) |
| **Researcher** | `data/output/` only | Raw zone, linkage store, salt |

One person may not hold both *custodian* and *researcher* roles for the
same dataset. In this demo repository the separation is enforced by
convention and filesystem permissions; production deployments should map
the roles to distinct OS/service accounts and a secrets manager.

## 3. Access control

- Secrets (`HASH_SALT`, `DATABASE_URL`) exist only in the environment;
  `.env` is gitignored and blocked by pre-commit.
- The linkage store is written `0600`; exported datasets are read-only.
- Access grants and revocations are recorded in the governance log
  (who, what zone, why, expiry).

## 4. Change management

Changes to `config/anonymization_rules.yaml`, the dictionaries, or any
recognizer are **governance changes**, not just code changes:

1. PR describing the privacy impact ("weakens/strengthens/neutral" + why).
2. Review by someone other than the author; DPO review if protection is
   reduced (higher bucket sizes, lower k, removed recognizers…).
3. Merge → the next run's policy hash changes; the audit trail makes the
   switchover point provable.

## 5. Anonymization rules, minimization, purpose limitation

- The field-by-field rules live in `anonymization-policy.md` and the YAML.
- Default k is 5; releases beyond the research team use k=10 (PIA §7).
- The dataset may be used for NLP/socio-economic research on financial
  behaviour. Any new purpose (credit scoring, program targeting, model
  productization) requires a new PIA and DPO approval **before** use.

## 6. Audit

- `logs/audit.log` is append-only JSONL: run ID, stage, event, aggregate
  details, policy hash. It contains no personal data by construction
  (the API rejects value-like keys) and by test.
- Governance reviews (retention, access, pre-release audits) are logged in
  a governance log kept with the DPO.

## 7. Incident response

1. Suspected leak of raw data, linkage store, or salt → freeze exports,
   rotate the salt, notify the DPO immediately.
2. For real data: assess notification duties under DPA §43 (ODPC within
   72 hours where feasible; affected subjects where high risk).
3. Post-incident: add the failure mode to the threat model and, where
   possible, a pipeline check that makes it structurally impossible.
