# Compliance Mapping — Kenya Data Protection Act (2019) and Beyond

How this project's controls map to the Kenyan legal framework, with
comparative references to international frameworks. This is an engineering
compliance mapping, not legal advice.

## 1. Kenya Data Protection Act, 2019

| DPA provision | Requirement | Project control |
|---|---|---|
| §2 (definitions) | "Personal data", "sensitive personal data" include health, and pseudonymized data remains personal data | Health expenses and finances treated as sensitive throughout; pseudonymized artifacts (linkage store, salted hashes) kept in the restricted zone under full protection |
| §25 (principles) | Lawfulness, minimization, accuracy, storage limitation, integrity/confidentiality | Minimization enforced in code (drops), validation stage (accuracy), retention rules (governance §1), zone isolation + read-only exports (integrity) |
| §26 (rights) | Access, correction, deletion | Linkage store preserves the ability to locate a participant's records for correction/erasure *before* anonymization; post-anonymization records are out of scope by design and documented as such |
| §28–29 (collection) | Collect directly, for explicit purposes, with notice | Collection instrument limited to policy-listed fields; consent language covers anonymized reuse (governance §1) |
| §30, §32 (consent) | Valid, demonstrable consent | Out of scope for synthetic data; template obligations documented for real deployments |
| §31 (DPIA) | Required for high-risk processing | `privacy-impact-assessment.md`, maintained as a living document |
| §37 (commercial use) | Restrictions on using personal data for commercial purposes | Purpose limitation in governance protocol; new purposes require a new PIA |
| §41 (safeguards) | Pseudonymization/encryption-class safeguards | Pseudonymization, salted HMAC hashing, masking, generalization, suppression — see anonymization policy |
| §43 (breach notification) | Notify ODPC (72h) and subjects on risky breaches | Incident response path in governance protocol §7 |
| §44 (retention) | Keep no longer than necessary | Lifecycle table, 6-month retention reviews |
| §48–49 (transfers) | Conditions for transfer outside Kenya | Anonymized outputs only; raw data does not leave the raw zone |
| §72 (unlawful disclosure) | Criminal liability for unlawful disclosure/re-identification | Researcher agreements prohibit re-identification attempts; audit trail provides evidence |

## 2. ODPC guidance

The Office of the Data Protection Commissioner's registration and DPIA
guidance informs this project's posture:

- Controllers/processors handling vulnerable populations' data should
  register and appoint a DPO → role defined in the governance protocol.
- ODPC's DPIA template structure (processing description → necessity →
  risks → mitigations → sign-off) is mirrored in the PIA document.

## 3. GDPR (comparative only)

| Concept | GDPR anchor | This project |
|---|---|---|
| Anonymization threshold | Recital 26: "means reasonably likely to be used" | k-anonymity + generalization + redaction aim at this bar; residual risks stated honestly rather than claiming the threshold is met |
| Pseudonymization | Art. 4(5): separate keeping of attribution key | Linkage store held apart, 0600, never exported |
| Data protection by design | Art. 25 | Policy-as-code, fail-closed redaction, leak-scan abort, read-only outputs |
| DPIA | Art. 35 | PIA document |

## 4. NIST Privacy Framework

| Function | Implementation |
|---|---|
| **Identify-P** | Data inventory (PII detection stage), field classification in anonymization policy |
| **Govern-P** | Governance protocol, change management, roles |
| **Control-P** | The pipeline's transformation stages; YAML policy |
| **Communicate-P** | Risk reports, PIA, this mapping |
| **Protect-P** | Zone isolation, permissions, secrets handling, audit trail |

## 5. ISO/IEC 27701 concepts

- PIMS-style role split (controller-like custodian vs processor-like
  pipeline operator) reflected in governance roles.
- A.7.4 (privacy by design and default): minimization defaults, purpose
  limitation, de-identification before use.

## 6. AI ethics frameworks

| Framework | Relevant principle | Reflection here |
|---|---|---|
| OECD AI Principles | Human-centred values; transparency; accountability | Deterministic, auditable redaction over opaque models; every run reproducible from run ID + policy hash |
| UNESCO Recommendation on the Ethics of AI | Proportionality; privacy protection through the AI lifecycle; special attention to vulnerable groups | Anonymization happens *before* any AI training data exists; population-specific threat model (nosy-neighbour, group stigma); Swahili/Sheng handled deliberately rather than as an afterthought |

## 7. Honest limitations

- Kenya's DPA does not define a numeric anonymization threshold; this
  project publishes its parameters (k, bucket sizes, suppression rate) so a
  reviewer can judge adequacy rather than trust an adjective.
- Compliance mappings describe *capability*, not certification. A real
  deployment needs a DPO, registration with ODPC, and legal review.
