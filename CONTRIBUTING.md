# Contributing to DataAnonymizator

Thank you for your interest in improving DataAnonymizator. Because this
project's purpose is privacy protection, contributions are held to a higher
bar than typical feature work: **a change that weakens an anonymization
guarantee is a bug, even if it improves everything else.**

## Ground rules

1. **No real personal data — ever.** All fixtures, examples, screenshots and
   test data must be synthetic (Faker or equivalent) and clearly marked as
   fictional. PRs containing anything that looks like real PII are closed on
   sight.
2. **Privacy by design.** New fields or transforms must state, in the PR
   description, which anonymization technique applies and update
   `config/anonymization_rules.yaml` and `docs/anonymization-policy.md`.
3. **No PII in logs.** Log counts, categories, and hashes of run configs —
   never values. The audit-log tests enforce this; do not weaken them.
4. **Tests are mandatory.** Every transform needs unit tests, and the
   end-to-end leak test (`tests/test_pipeline.py::test_no_seeded_pii_leaks`)
   must pass. Coverage must stay ≥90%.

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
cp .env.example .env   # then set a real HASH_SALT
pre-commit install
```

## Workflow

1. Fork, branch from `main` (`feat/…`, `fix/…`, `docs/…`).
2. Write tests first where practical.
3. Run the quality gate locally:
   ```bash
   ruff check src tests && black --check src tests && mypy && pytest
   ```
4. Open a PR describing the privacy impact of the change (or "none").

## Reporting privacy weaknesses

If you find a way to re-identify records from the pipeline's output, please
open a **private** security advisory rather than a public issue, and include
the attack steps and affected configuration.
