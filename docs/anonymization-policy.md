# Anonymization Policy

This document defines the techniques the pipeline uses, when each applies,
and — critically — what each one does *not* achieve. The machine-readable
version of this policy is `config/anonymization_rules.yaml`; changes to
either require governance review (see `governance-protocol.md`).

## 1. Technique definitions (and how they differ)

| Technique | What it does | Reversible? | Legal effect |
|---|---|---|---|
| **Pseudonymization** | Replaces an identifier with a stable token (`Participant_00042`); a separately held key can re-link | Yes, by the key holder | Data **remains personal data** under Kenya DPA §2 and GDPR Recital 26; it is a safeguard, not an exit from the law |
| **Anonymization** | Transforms data so no individual is identifiable by any means reasonably likely to be used | No (by definition) | Data falls outside data-protection law — a *high bar* this project treats as a direction of travel, not a claimed status |
| **Encryption** | Makes data unreadable without a secret key | Yes, with the key | A confidentiality control; does nothing about re-identification once decrypted |
| **Masking** | Irreversibly obscures part of a value (`0712****78`) | No | Reduces identifiability while preserving format and partial utility |
| **Generalization** | Replaces a precise value with a truthful coarser one (26 → 25–29; KES 4,750 → KES 4,000–5,000) | No | Reduces distinguishability; the workhorse of k-anonymity |
| **Suppression** | Removes a value or an entire record | No | Last resort when generalization cannot reach the privacy target |
| **Hashing (salted)** | One-way digest of a value with an installation secret | Not directly; the salt holder can re-compute candidates | A *pseudonymization* technique for low-entropy inputs like national IDs — never call a salted hash "anonymous" |

**The distinction that matters most:** pseudonymized data + retained key =
personal data. This project keeps the pseudonym key (`linkage_store.json`)
and the hash salt (`HASH_SALT`) in the restricted raw zone precisely because
their existence keeps re-linkage possible for authorized purposes — and
keeps the corresponding legal obligations alive.

## 2. Field-by-field policy

| Field | Classification | Technique | Rationale |
|---|---|---|---|
| Full name | Direct identifier | **Drop** (pseudonym replaces it) | No research value; highest risk |
| Participant ID | Direct identifier | **Pseudonymize** | Longitudinal linkage without identity |
| National ID | Direct identifier | **Salted HMAC-SHA-256** | Deduplication across waves without storing the ID |
| Phone number | Direct identifier | **Mask** (keep prefix 4 / suffix 2) | Network-prefix analytics survive; dialing does not |
| GPS coordinates | Direct identifier (location) | **Drop at ingestion** | Point locations are near-unique in settlements |
| Street, settlement | Strong quasi-identifier | **Drop** | Small-area geography singles people out |
| Ward | Quasi-identifier | Keep; k-anonymity ladder may generalize to sub-county → county | Balance of utility and risk |
| Age | Quasi-identifier | **Generalize** to 5-year bands (ladder may widen to 10/20) | Standard practice |
| Occupation, education, household size | Quasi-identifiers | Keep; ladder maps to broad categories or collapses | Managed by k-anonymity |
| Income, savings, debt, loan, health expenses, chama contribution | Sensitive + quasi-identifying | **Bucket** to fixed ranges | Exact amounts can single out individuals |
| Chama name | Group membership | **Drop** from structured data; **redact** in text | Small-group membership identifies members |
| Narrative | Free text (all of the above may appear) | **Redact** entities to placeholders | See text-redaction policy below |
| Collection date | Contextual identifier | **Generalize** to month | Visit dates link to enumeration logs |

## 3. Text redaction policy

Detected and replaced: person names, place names, phone numbers, national
IDs, money amounts, dates, hospital names, school names, business names,
chama names, landmarks, and family references via honorifics
(`Mama Njeri` → `[NAME]`).

Placeholders are semantic (`[AMOUNT]`, `[CHAMA]`, `[LOCATION]`, …) so the
redacted narratives remain useful for NLP research on financial behaviour
while carrying no entity content.

**Bias: fail closed.** The recognizers prefer over-redaction (an amount
occasionally redacted as `[ID]`) to under-redaction. Residual risk from
novel spellings is handled by sample audits (PIA §6), not by weakening
patterns.

## 4. Data minimization & purpose limitation

- Fields with no research purpose are dropped, not "kept just in case".
- The pipeline exports exactly one dataset per run; ad-hoc extracts from
  the raw zone are prohibited by protocol.
- k-anonymity `k` defaults to 5; releases to wider audiences should use
  k=10 (see `risk-register.md` R-01).

## 5. Non-goals

This policy does **not** claim: differential-privacy guarantees, protection
against an attacker who already holds the raw data, or l-diversity /
t-closeness of sensitive attributes within groups (documented as future
work in the README).
