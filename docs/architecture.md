# Architecture

DataAnonymizator is a staged, policy-driven anonymization pipeline. Three
ideas organize everything:

1. **Policy as code.** *What* happens to each field lives in
   `config/anonymization_rules.yaml`; *how* it happens lives in
   `src/dataanonymizator/`. Governance staff review the YAML; engineers
   review the Python. Every run records the policy file's SHA-256 so any
   output can be traced to the exact rules that produced it.
2. **One-way data flow with a trust boundary.** Data moves from
   `data/raw/` (personal data, access-restricted, never committed) through
   in-memory stages to `data/output/` (anonymized, read-only). Nothing ever
   flows backwards, and no stage after pseudonymization can see a direct
   identifier.
3. **Small, testable stages.** Each stage is a class with a single `run()`
   method and one privacy responsibility. Stages communicate only through
   the DataFrame and a shared context (config, audit trail, statistics).

## Component view

```mermaid
flowchart LR
    subgraph config["Policy & secrets"]
        YAML[anonymization_rules.yaml]
        ENV[".env (HASH_SALT, DATABASE_URL)"]
    end

    subgraph pkg["src/dataanonymizator"]
        PIPE[pipeline.py<br/>orchestrator]
        MASK[masking/]
        PSEUDO[pseudonymization/]
        GEN[generalization/]
        TEXT[text_processing/]
        KANON[kanonymity/]
        REPORT[reporting/]
        UTIL[utils/<br/>audit · logging · dictionaries]
    end

    DICT[data/dictionaries/*.json]

    YAML --> PIPE
    ENV --> PIPE
    DICT --> TEXT
    DICT --> KANON
    PIPE --> MASK & PSEUDO & GEN & TEXT & KANON & REPORT
    MASK & PSEUDO & GEN & TEXT & KANON --> UTIL
```

## Data flow / pipeline stages

```mermaid
flowchart TD
    RAW[("data/raw/femdiginomics.db<br/>(synthetic personal data)")]
    V[1 · Validation<br/>schema, uniqueness, plausibility]
    D[2 · PII detection<br/>inventory identifiers, remember them<br/>for the final leak scan]
    P[3 · Pseudonymization<br/>participant_id → Participant_NNNNN<br/>national_id → salted SHA-256<br/>full_name → dropped]
    M[4 · Masking<br/>0712345678 → 0712****78]
    T[5 · Text redaction<br/>names, places, phones, IDs, amounts,<br/>dates, chamas, hospitals, schools → placeholders]
    G[6 · Generalization<br/>age → 5-yr bands · KES → buckets<br/>date → month · street/settlement → dropped]
    K[7 · k-anonymity<br/>generalization ladder + suppression]
    R[8 · Risk assessment<br/>group-size floor + direct-identifier leak scan]
    E[9 · Export<br/>CSV / JSON / SQLite, chmod read-only]
    OUT[("data/output/<br/>research_dataset.* + risk_report.*")]
    LINK[("data/raw/linkage_store.json<br/>pseudonym key — never exported")]
    AUDIT[("logs/audit.log<br/>append-only JSONL, no PII")]

    RAW --> V --> D --> P --> M --> T --> G --> K --> R --> E --> OUT
    P -.-> LINK
    V & D & P & M & T & G & K & R & E -.-> AUDIT
```

Stage contracts worth knowing:

- **Validation** fails the run (rather than warning) on structural problems —
  anonymizing malformed data produces false confidence.
- **PII detection** memorizes every direct-identifier *value* in memory only;
  stage 8 greps the outgoing dataset for all of them. If even one survives,
  the run aborts and nothing is exported.
- **Pseudonymization** writes the id→pseudonym mapping to a linkage store
  under `data/raw/` with `0600` permissions. Holding that key is what makes
  the output *pseudonymized* rather than *anonymized* with respect to
  participant IDs; the k-anonymity and generalization stages are what push
  the released dataset toward anonymity.
- **k-anonymity** climbs a configured generalization ladder only as far as
  needed: it stops once the remaining violators fit within the suppression
  budget (`max_suppression_rate`), trading a few suppressed outliers for
  much better utility on everything else.
- **Export** writes outputs and *then* removes write permission, so a
  downstream process cannot quietly edit the published dataset.

## Text redaction engine

```mermaid
flowchart LR
    IN[narrative] --> REC1[regex recognizers<br/>phone · id · amount · date]
    IN --> REC2[dictionary recognizers<br/>person · location · chama · hospital<br/>school · business · landmark]
    IN --> REC3[rule recognizers<br/>honorific+Name · 'huko X' cue ·<br/>chama shape patterns]
    IN -.optional.-> REC4[spaCy NER adapter]
    REC1 & REC2 & REC3 & REC4 --> RES[span resolution<br/>priority → length → position]
    RES --> SUB[right-to-left substitution<br/>with policy placeholders]
    SUB --> OUTT["[AMOUNT] na [CHAMA] huko [LOCATION]"]
```

The same dictionaries that *generate* the synthetic data *recognize*
entities during redaction, which gives measurable recall on seeded entities;
regex and rule patterns cover novel ones. Statistical NER (spaCy) is an
optional supplement because no Swahili model exists — a deliberate,
documented trade-off (see `text_processing/recognizers.py`).

## Key modules

| Module | Responsibility |
|---|---|
| `config.py` | Load `.env` (secrets) + YAML rules (policy); hash the policy |
| `masking/phone.py` | Partial masking of phone numbers |
| `pseudonymization/` | Stable pseudonyms + salted HMAC-SHA-256 of IDs |
| `generalization/` | Age bands, currency buckets, date coarsening, admin-hierarchy mapping |
| `text_processing/` | Recognizers, span resolution, redaction |
| `kanonymity/` | Ladder-based global recoding + suppression, before/after report |
| `reporting/` | Markdown + JSON risk reports |
| `utils/audit.py` | Append-only JSONL audit trail that refuses value-like keys |
| `utils/logging_utils.py` | Logger filter that scrubs identifier-shaped strings |
| `pipeline.py` | Stage orchestration |
| `cli.py` | `seed` / `run` / `examples` / `report` commands |

## Storage zones & permissions

| Zone | Contents | Controls |
|---|---|---|
| `data/raw/` | Raw DB, linkage store | gitignored; linkage store `0600`; pre-commit hook blocks accidental commits |
| `data/processed/` | Intermediate artifacts (e.g. per-k comparison runs) | gitignored |
| `data/output/` | Research dataset + risk reports | files set read-only after export |
| `logs/` | Append-only audit trail | aggregate-only content enforced in code |

## Extension points

- **New field** → add a row to the YAML `fields:` section; if it needs a new
  technique, implement it in `generalization/` and map it in
  `GeneralizationStage`.
- **New entity type** → add a dictionary file + one line in
  `TextRedactor`'s label map, or a regex in `recognizers.py`.
- **New NER backend** (e.g. Presidio) → implement the 3-line `Recognizer`
  protocol and pass it as `extra_recognizers`.
- **PostgreSQL** → set `DATABASE_URL`; nothing else changes.
