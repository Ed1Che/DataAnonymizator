from __future__ import annotations

import pytest

from dataanonymizator.masking import mask_phone


class TestMaskPhone:
    def test_spec_example(self) -> None:
        assert mask_phone("0712345678") == "0712****78"

    def test_formatting_is_normalized(self) -> None:
        assert mask_phone("0712 345 678") == "0712****78"
        assert mask_phone("0712-345-678") == "0712****78"

    def test_international_prefix(self) -> None:
        assert mask_phone("+254712345678") == "+254*******78"

    def test_short_values_fully_masked_never_passed_through(self) -> None:
        assert mask_phone("071234") == "******"

    def test_empty_and_none(self) -> None:
        assert mask_phone("") == ""
        assert mask_phone(None) == ""

    def test_negative_keep_rejected(self) -> None:
        with pytest.raises(ValueError):
            mask_phone("0712345678", keep_prefix=-1)

    def test_custom_keep_lengths(self) -> None:
        assert mask_phone("0712345678", keep_prefix=2, keep_suffix=0) == "07********"
