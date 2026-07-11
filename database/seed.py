"""Synthetic participant generator.

Creates ≥500 completely fictional records that *look* like a community
financial-diaries survey of women in Kenyan informal settlements: Kenyan
names, real administrative geography, KES amounts, and Swahili/Sheng/English
narratives with the messiness of real survey text (embedded phone numbers,
ID numbers, chama names, hospitals, schools, landmarks).

Every value is generated — no real person is described. The database is
stamped with a SYNTHETIC marker in ``dataset_metadata``.

Usage:
    python database/seed.py [--count 550] [--seed 42]
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parent))  # allow `python database/seed.py`
from schema import Base, DatasetMetadata, Participant, get_engine

from dataanonymizator.config import Settings
from dataanonymizator.utils.dictionaries import (
    load_geography,
    load_names,
    load_occupation_categories,
    load_organizations,
)
from dataanonymizator.utils.logging_utils import get_logger
from dataanonymizator.utils.paths import ensure_data_dirs

logger = get_logger(__name__)

EDUCATION_LEVELS = [
    ("None", 0.08),
    ("Primary incomplete", 0.17),
    ("Primary complete", 0.28),
    ("Secondary incomplete", 0.17),
    ("Secondary complete", 0.20),
    ("Tertiary/College", 0.10),
]
MARITAL_STATUSES = [
    ("Married", 0.46),
    ("Single", 0.22),
    ("Widowed", 0.12),
    ("Separated", 0.12),
    ("Divorced", 0.08),
]

# Narrative templates. Slots are filled from the shared dictionaries so the
# redaction engine can be measured against known ground truth.
NARRATIVE_TEMPLATES = [
    "Nilipewa loan ya {amount} na {chama} huko {place}. Nalipa kila wiki lakini riba iko juu.",
    "Mtoto wangu aliugua malaria, nikampeleka {hospital}. Nililipa {amount} na ikabidi nikope kwa {name}.",
    "Kila Jumamosi nachanga {amount} kwenye {chama} yetu. Merry-go-round imenisaidia kununua jiko.",
    "Nauza mboga pale {landmark} kila asubuhi. Siku poa napata {amount}, lakini kanjo wanatusumbua.",
    "School fees ya {school} ni {amount} kwa term. Nimelipa nusu, deni inabaki.",
    "Nilianza kuweka akiba na {chama} tangu {date}. Sasa niko na savings kidogo.",
    "Deni la shylock bado {amount}. Alishika kitambulisho changu ID namba {id} kama dhamana.",
    "Rent ya nyumba yetu {place} ni {amount} kwa mwezi. Landlord akiniona ananidai.",
    "Mume wangu {name} alipoteza kazi {date}, sasa mimi ndiye breadwinner wa nyumba.",
    "Nilijiunga na {chama} kupitia {name}. Tunaweka {amount} kila mwezi na tunakopeshana.",
    "Bill ya {hospital} ilikuwa {amount}. NHIF haikucover kila kitu, tulichangiwa na majirani.",
    "Doo ya chama ilinisaidia kufungua biashara yangu, {business}. Sasa nasave {amount} kwa wiki.",
    "Mtoi wangu alizaliwa {hospital} tarehe {date}. Bado tunalipa deni ya {amount}.",
    "Ukitaka kuni-order piga simu {phone}. Nauza mitumba {place} karibu na {landmark}.",
    "Fare ya kwenda job ni {amount} kila siku, inakula karibu nusu ya kipato changu.",
    "Tulianzisha {chama} sisi akina mama wa {place}. Tumefika wanachama arobaini sasa.",
    "Nilikopa {amount} kwa M-Shwari kulipia dawa ya pressure. Deadline imefika sina kitu.",
    "Baba watoto hatumi support. Naendesha nyumba na kibanda changu cha chapati hapa {place}.",
    "Savings zangu za {chama} zilinisaidia wakati wa emergency ya {hospital}.",
    "{name} alinisaidia kuandika business plan. Nataka kukuza duka langu, {business}.",
    "Elfu tano nililipa advance ya uniform pale {school}. Watoto watatu wote wako shule.",
    "Napenda table banking ya {chama} juu hakuna riba mingi kama ya bank.",
    "Simu yangu ni {phone}, ID namba {id}. Niliandikishwa kwenye mradi na {name} wa {chama}.",
    "Corona ilimaliza biashara yangu. Naanza tena polepole na loan ya {amount} kutoka {chama}.",
    "Nachangia {amount} kila mwezi kwa welfare ya mtaa hapa {place}. Msiba ukitokea tunasaidiana.",
    "Niliuza kuku wangu wote kulipia matibabu ya mama pale {hospital}. Ilikuwa {amount} kwa jumla.",
    "Stock ya biashara nilinunua {landmark} kwa {amount}. Faida ni kidogo lakini inasukuma siku.",
    "Nimeweka mtoto {school} ingawa fees inanilemea. Sitaki akose masomo kama mimi.",
]


def _amount_text(rng: random.Random) -> str:
    """KES amounts the way people actually write them."""
    value = rng.choice([250, 500, 750, 1200, 1500, 2000, 3500, 4750, 5000, 7350, 10000, 15000])
    style = rng.random()
    if style < 0.45:
        return f"KES {value:,}"
    if style < 0.75:
        return f"Ksh {value:,}"
    if style < 0.9:
        return f"{value:,} bob"
    return f"{value}/="


def _phone(rng: random.Random) -> str:
    prefix = rng.choice(["0712", "0722", "0733", "0745", "0768", "0790", "0110", "0111"])
    return prefix + "".join(str(rng.randint(0, 9)) for _ in range(6))


def _weighted(rng: random.Random, options: list[tuple[str, float]]) -> str:
    return rng.choices([o for o, _ in options], weights=[w for _, w in options], k=1)[0]


def build_narrative(rng: random.Random, own_phone: str, own_id: str, slots: dict[str, str]) -> str:
    """Compose 1–2 templates; sometimes the woman quotes her own phone/ID."""
    chosen = rng.sample(NARRATIVE_TEMPLATES, k=rng.choice([1, 1, 2]))
    filled = []
    for template in chosen:
        filled.append(
            template.format(
                amount=_amount_text(rng),
                phone=own_phone if rng.random() < 0.6 else _phone(rng),
                id=own_id,
                date=rng.choice(
                    ["Januari 2025", "Machi", "mwezi wa tano 2025", "12/02/2025", "Desemba 2024"]
                ),
                **slots,
            )
        )
    return " ".join(filled)


def generate_participants(count: int, rng_seed: int) -> list[Participant]:
    rng = random.Random(rng_seed)
    faker = Faker()
    Faker.seed(rng_seed)

    names = load_names()
    geography = load_geography()
    organizations = load_organizations()
    occupations = list(load_occupation_categories().keys())

    participants: list[Participant] = []
    used_ids: set[str] = set()
    used_phones: set[str] = set()
    start_date = date(2025, 1, 1)

    for index in range(1, count + 1):
        county = rng.choice(list(geography["counties"].keys()))
        sub_county = rng.choice(list(geography["counties"][county].keys()))
        ward = rng.choice(geography["counties"][county][sub_county])

        while (national_id := str(rng.randint(10_000_000, 39_999_999))) in used_ids:
            pass
        used_ids.add(national_id)
        while (phone := _phone(rng)) in used_phones:
            pass
        used_phones.add(phone)

        monthly_income = round(rng.lognormvariate(9.2, 0.55), -1)  # median ≈ KES 10k
        full_name = f"{rng.choice(names['female_first_names'])} {rng.choice(names['surnames'])}"
        slots = {
            "chama": rng.choice(organizations["chamas"]),
            "hospital": rng.choice(organizations["hospitals"]),
            "school": rng.choice(organizations["schools"]),
            "business": rng.choice(organizations["businesses"]),
            "landmark": rng.choice(geography["landmarks"]),
            "place": rng.choice(geography["settlements"] + [ward, sub_county]),
            "name": rng.choice(
                [
                    f"Mama {rng.choice(names['female_first_names'])}",
                    f"{rng.choice(names['male_first_names'])} {rng.choice(names['surnames'])}",
                    f"{rng.choice(names['female_first_names'])} {rng.choice(names['surnames'])}",
                ]
            ),
        }

        participants.append(
            Participant(
                participant_id=f"P-{index:04d}",
                full_name=full_name,
                age=min(78, max(18, int(rng.gauss(34, 10)))),
                phone_number=phone,
                national_id=national_id,
                county=county,
                sub_county=sub_county,
                ward=ward,
                settlement=rng.choice(geography["settlements"]),
                street=rng.choice(geography["streets"]),
                occupation=rng.choice(occupations),
                monthly_income=monthly_income,
                household_size=rng.randint(1, 9),
                education=_weighted(rng, EDUCATION_LEVELS),
                marital_status=_weighted(rng, MARITAL_STATUSES),
                savings_balance=round(max(0.0, rng.gauss(monthly_income * 1.5, 8000)), -1),
                debt_balance=round(max(0.0, rng.gauss(6000, 5000)), -1),
                loan_amount=round(rng.choice([0, 0, 2000, 5000, 7350, 10000, 15000, 20000]), -1),
                health_expenses=round(max(0.0, rng.gauss(2500, 2200)), -1),
                chama_name=slots["chama"],
                chama_contribution=float(rng.choice([200, 300, 500, 800, 1000, 1500, 2000])),
                children_count=rng.randint(0, 6),
                narrative=build_narrative(rng, phone, national_id, slots),
                collection_date=start_date + timedelta(days=rng.randint(0, 540)),
            )
        )
    # faker anchors the synthetic provenance even though fields come from
    # curated Kenyan dictionaries; keep it referenced for future extension.
    _ = faker
    return participants


def seed_database(count: int = 1500, rng_seed: int = 42, database_url: str | None = None) -> int:
    """(Re)create and populate the raw database; returns the record count."""
    ensure_data_dirs()
    settings = Settings.from_env(allow_insecure_salt=True)
    url = database_url or settings.database_url
    engine = get_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    participants = generate_participants(count, rng_seed)
    with Session(engine) as session:
        session.add_all(participants)
        session.add_all(
            [
                DatasetMetadata(key="provenance", value="SYNTHETIC — entirely fictional data"),
                DatasetMetadata(key="generator", value=f"database/seed.py seed={rng_seed}"),
                DatasetMetadata(key="record_count", value=str(count)),
            ]
        )
        session.commit()
    logger.info("Seeded %d synthetic participants into %s", count, url.split("///")[0])
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=1500, help="records to generate (>=500)")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for reproducibility")
    args = parser.parse_args()
    if args.count < 500:
        parser.error("--count must be at least 500 (project requirement)")
    seed_database(count=args.count, rng_seed=args.seed)


if __name__ == "__main__":
    main()
