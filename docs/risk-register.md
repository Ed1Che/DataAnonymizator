# Risk Register

Living register of privacy and security risks. Scores are likelihood ×
impact (1–5 each) **after** current controls. Owners are roles from the
governance protocol. Review cadence: every release and every rules change.

| ID | Risk | Threat ref | L | I | Score | Response | Owner | Status |
|----|------|-----------|---|---|-------|----------|-------|--------|
| R-01 | Re-identification of a participant by quasi-identifier linkage in a published dataset | TM #1 | 2 | 5 | 10 | Mitigate: k≥5 enforced + verified; k=10 required for public release (PIA §7) | Privacy engineer | Open — monitored via risk report each run |
| R-02 | Identifying content survives narrative redaction (novel spellings, oblique references) | TM #2 | 3 | 4 | 12 | Mitigate: fail-closed recognizers, leak scan; pre-release 5% sample audit (PIA §6) | Privacy engineer | Open — highest residual; audit mandatory |
| R-03 | Linkage store or hash salt exposed, enabling re-linkage of published records | TM #3, #4 | 2 | 5 | 10 | Mitigate: raw-zone isolation, 0600 perms, env-only salt; Plan: secrets manager in production | Data custodian | Open |
| R-04 | Raw database exfiltrated (insider or host compromise) | TM #3 | 2 | 5 | 10 | Mitigate: zone isolation, role separation, no raw data in VCS (hook-enforced), audit trail | Data custodian | Open |
| R-05 | PII leaks through application logs or audit trail | TM #5 | 2 | 3 | 6 | Mitigate: scrubbing filter + aggregate-only audit API, both tested | Privacy engineer | Controlled |
| R-06 | Raw data accidentally committed to the repository | TM #6 | 1 | 5 | 5 | Mitigate: .gitignore + pre-commit hard-fail + CONTRIBUTING policy | All contributors | Controlled |
| R-07 | Weakening change to anonymization rules ships unreviewed | TM #9 | 2 | 4 | 8 | Mitigate: policy hash in every audit event & report; PR review requirement; leak scan runs regardless of config | Governance reviewer | Controlled |
| R-08 | Downstream model memorizes redacted narratives; membership inference exposes participation | TM #8 | 3 | 3 | 9 | Mitigate: entity removal pre-training, data-use agreements; Plan: DP training guidance, canary audits | Research lead | Open |
| R-09 | Group-level harm (chama/ward stigma) without individual re-identification | PIA P7 | 3 | 3 | 9 | Mitigate: county-level geography in outputs, group names redacted; publication review for group statistics | Research lead / DPO | Open |
| R-10 | Suppression silently biases the research dataset (suppressed records are not random) | — | 3 | 2 | 6 | Accept with transparency: suppression counts and rates published in every risk report; researchers warned in README | Research lead | Accepted |
| R-11 | Sensitive-attribute homogeneity within a k-group discloses values without identification (no l-diversity) | PIA §7 | 2 | 3 | 6 | Plan: l-diversity check on bucketed financial fields; documented as future work | Privacy engineer | Planned |
| R-12 | Synthetic data mistaken for real participant data | — | 1 | 2 | 2 | Mitigate: SYNTHETIC marker in database metadata, statements in README/docs/seed output | All | Controlled |

**Top residual risks:** R-02 (narrative leakage) and R-01 (linkage) — both
have mandatory operational controls (sample audit; k policy) in addition to
the technical ones.
