"""Generalization: replacing precise values with coarser truthful ones."""

from dataanonymizator.generalization.age import age_band, widen_age_band
from dataanonymizator.generalization.currency import bucket_amount
from dataanonymizator.generalization.dates import generalize_date
from dataanonymizator.generalization.location import LocationGeneralizer

__all__ = ["LocationGeneralizer", "age_band", "bucket_amount", "generalize_date", "widen_age_band"]
