import pytest

from cyberwave.services.posting_logic import should_autopost_after_category_create
from cyberwave.services.reactions import normalize_reaction, reaction_unique_key
from cyberwave.services.start_payload import parse_start_payload


def test_parse_start_payload_variants() -> None:
    assert parse_start_payload('u_abc').kind == 'u'
    assert parse_start_payload('c_xyz').kind == 'c'
    assert parse_start_payload('web_nonce').kind == 'web'
    assert parse_start_payload('bad') is None


def test_draft_flow_keeps_autopost_flag() -> None:
    assert should_autopost_after_category_create('hello') is True
    assert should_autopost_after_category_create('   ') is False
    assert should_autopost_after_category_create(None) is False


def test_reaction_unique_per_post_user() -> None:
    assert reaction_unique_key(10, 20) == (10, 20)
    assert normalize_reaction('👍') == '👍'
    with pytest.raises(ValueError):
        normalize_reaction('👎')
