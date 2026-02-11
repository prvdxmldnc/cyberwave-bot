import pytest

from cyberwave.services.rules import compute_recipient_ids
from cyberwave.services.start_payload import parse_start_payload


def test_parse_start_payload_variants() -> None:
    assert parse_start_payload('u_abc').kind == 'u'
    assert parse_start_payload('c_xyz').kind == 'c'
    assert parse_start_payload('web_nonce') is None


def test_recipients_offtopic_and_category_enabled() -> None:
    active = [1, 2, 3]
    category_rows = [(1, True), (2, False), (3, True)]
    assert compute_recipient_ids(True, active, category_rows) == [1, 2, 3]
    assert compute_recipient_ids(False, active, category_rows) == [1, 3]


def test_access_request_flow_rule() -> None:
    from cyberwave.services.rules import can_create_access_request

    assert can_create_access_request(None) is True
    assert can_create_access_request('rejected') is True
    assert can_create_access_request('approved') is True
    assert can_create_access_request('pending') is False
