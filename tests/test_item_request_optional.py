import pytest
from pydantic import ValidationError
from aftercare.item_request import ItemRequest


def test_unused_nulls_do_not_turn_consultation_into_a_write():
    parsed = ItemRequest.model_validate(
        {
            "intent": "consult",
            "reason": None,
            "reason_code": None,
            "service_category": None,
        }
    )
    assert parsed.intent == "consult" and parsed.reason == ""
    assert parsed.service_category == "GENERAL"


def test_required_service_category_and_draft_reason_code_still_reject_null():
    for data in (
        {"intent": "service", "service_category": None},
        {"intent": "draft", "reason": "买重复了", "reason_code": None},
    ):
        with pytest.raises(ValidationError):
            ItemRequest.model_validate(data)
