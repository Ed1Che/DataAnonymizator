"""SQLAlchemy schema for the RAW (pre-anonymization) participant store.

Everything in ``participants_raw`` is treated as personal data even though it
is synthetic: the table lives only in ``data/raw`` (gitignored) and is read
by the pipeline, never exported. ``dataset_metadata`` marks the database as
fictional so no one can mistake it for a real collection.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import Date, Engine, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Participant(Base):
    __tablename__ = "participants_raw"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_id: Mapped[str] = mapped_column(String(16), unique=True, index=True)

    # Direct identifiers
    full_name: Mapped[str] = mapped_column(String(120))
    phone_number: Mapped[str] = mapped_column(String(20))
    national_id: Mapped[str] = mapped_column(String(12))

    # Quasi-identifiers
    age: Mapped[int] = mapped_column(Integer)
    county: Mapped[str] = mapped_column(String(60))
    sub_county: Mapped[str] = mapped_column(String(60))
    ward: Mapped[str] = mapped_column(String(60))
    settlement: Mapped[str] = mapped_column(String(80))
    street: Mapped[str] = mapped_column(String(80))
    occupation: Mapped[str] = mapped_column(String(80))
    household_size: Mapped[int] = mapped_column(Integer)
    education: Mapped[str] = mapped_column(String(40))
    marital_status: Mapped[str] = mapped_column(String(30))
    children_count: Mapped[int] = mapped_column(Integer)

    # Sensitive financial & health attributes
    monthly_income: Mapped[float] = mapped_column(Float)
    savings_balance: Mapped[float] = mapped_column(Float)
    debt_balance: Mapped[float] = mapped_column(Float)
    loan_amount: Mapped[float] = mapped_column(Float)
    health_expenses: Mapped[float] = mapped_column(Float)
    chama_name: Mapped[str] = mapped_column(String(80))
    chama_contribution: Mapped[float] = mapped_column(Float)

    # Free text + provenance
    narrative: Mapped[str] = mapped_column(Text)
    collection_date: Mapped[date] = mapped_column(Date)


class DatasetMetadata(Base):
    __tablename__ = "dataset_metadata"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True)
    value: Mapped[str] = mapped_column(Text)


def get_engine(database_url: str) -> Engine:
    return create_engine(database_url)


def create_all(engine: Engine) -> None:
    Base.metadata.create_all(engine)
