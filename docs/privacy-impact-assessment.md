# Privacy Impact Assessment (PIA)

| | |
|---|---|
| Project | DataAnonymizator — anonymization of women's financial-diaries survey data for NLP/AI research |
| Assessment date | 2026-07-11 |
| Status | Living document — re-assess on any change to data fields, rules, or recipients |
| Legal frame | Kenya Data Protection Act (2019); ODPC guidance; GDPR & NIST PF used comparatively |

> A Data Protection Impact Assessment is mandatory under **DPA §31** where
> processing is likely to result in high risk to data subjects. Financial +
> health data about a vulnerable population meets that bar; this PIA is
> written as if the data were real (it is currently 100% synthetic).

## 1. Description of processing

- **Data subjects:** women participating in community financial-diaries
  research in Kenyan informal settlements.
- **Data:** identity (name, national ID, phone), location to street level,
  socio-economics (income, savings, debt, loans), health expenses, group
  membership (chamas), children, and free-text narratives in
  Swahili/Sheng/English.
- **Purpose:** produce a de-identified dataset for NLP and socio-economic
  research; explicitly *not* individual-level analytics, credit scoring, or
  targeting.
- **Flow:** collection → raw zone (restricted) → automated anonymization
  pipeline → research zone (read-only) → approved researchers.

## 2. Necessity & proportionality

| Question | Answer |
|---|---|
| Could the purpose be met with less data? | Yes — and the pipeline enforces it: names, streets, settlements, GPS, chama names are removed entirely; nothing unused is retained in outputs. |
| Is identification needed for the research? | No. Longitudinal linkage is preserved via pseudonyms without identity. |
| Retention | Raw data: shortest period the collection protocol allows, then deletion (governance protocol §5). Outputs: retained while the research programme runs. |
| Lawful basis (if real data) | Consent under DPA §30 plus research provisions §52; consent language must name anonymized reuse. |

## 3. Risk assessment

Scores: likelihood × impact, 1–5 each, after existing controls.

| # | Risk | L | I | Score | Key controls |
|---|---|---|---|---|---|
| P1 | Re-identification via quasi-identifiers | 2 | 5 | 10 | k-anonymity (k≥5), generalization ladder, suppression, verified floor |
| P2 | Identifying detail survives in narratives | 3 | 4 | 12 | Multi-technique redaction, fail-closed bias, leak scan, sample audits |
| P3 | Linkage key or salt exposure | 2 | 5 | 10 | Raw-zone isolation, 0600 perms, env-only salt, pre-commit guards |
| P4 | Raw data exfiltration (insider/external) | 2 | 5 | 10 | Zone separation, role separation, no raw data in VCS, audit trail |
| P5 | PII in logs/reports | 2 | 3 | 6 | Scrubbing filter, aggregate-only audit API, tested |
| P6 | Downstream model memorization | 3 | 3 | 9 | Entity removal pre-training, purpose-limited access, DP recommended |
| P7 | Group harm (chama/ward-level stigma) even without individual re-id | 3 | 3 | 9 | County-level geography in output, group names redacted, publication review |
| P8 | Policy misconfiguration weakening protection | 2 | 4 | 8 | Policy hash in audit trail + report, review requirement, hard-coded leak scan |

## 4. Mitigation strategies (mapped)

- **Technical:** the nine-stage pipeline itself; suppression budget; the
  export-abort leak scan; read-only outputs.
- **Organizational:** governance protocol (roles, access, review); PR
  review for rules changes; incident path via private security advisories.
- **Contractual:** researcher data-use agreements: no re-identification
  attempts, no linkage to other datasets without a new PIA, deletion on
  project end.

## 5. Residual risks (accepted, with conditions)

1. **Novel entity spellings in narratives** may evade deterministic
   recognizers. Condition: §6 audit before any external release.
2. **Prosecutor-model risk of 1/k** remains by design (20% at k=5).
   Condition: k=10 for public or semi-public releases.
3. **Salt/key holder can re-link.** Condition: custodian role separation;
   move to a managed secrets store in production.
4. **Small-group inference below the QI set** (e.g. rare marital-status ×
   children combinations). Condition: risk report review before release;
   extend QI list if a recipient could plausibly know those attributes.

## 6. Pre-release audit procedure

Before any dataset leaves the research zone:

1. Run the pipeline; confirm the risk report shows 0 leaks and
   `min_group_size_after ≥ k`.
2. Manually review a random 5% sample (≥50) of redacted narratives for
   surviving entities; any hit → add to dictionaries/patterns, re-run,
   restart the audit.
3. Record the review (reviewer, date, run ID, policy hash) in the
   governance log.

## 7. Recommendations

| Priority | Recommendation |
|---|---|
| High | Adopt k=10 for any release beyond the immediate research team |
| High | Move `HASH_SALT` and the linkage store to a secrets manager / KMS in production |
| Medium | Add l-diversity checks on sensitive attributes within QI groups |
| Medium | Human-in-the-loop review queue for narratives the redactor flags as low-confidence |
| Low | Differential-privacy release mode for aggregate statistics |

## 8. Sign-off

| Role | Responsibility | Status |
|---|---|---|
| Data Protection Officer | Approve PIA & residual risks | ☐ (template) |
| Research lead | Confirm purpose limitation | ☐ (template) |
| Engineering | Confirm controls implemented & tested | ☑ automated tests, 2026-07-11 |
