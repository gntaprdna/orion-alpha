"""Unit tests — custom FA screener parsing/filtering."""
from telegram_bot.handlers.screener import _parse_filter_token, _apply_op


def test_parse_simple_lt():
    assert _parse_filter_token("pe<15") == ("pe", "<", 15.0)


def test_parse_with_spaces():
    assert _parse_filter_token("roe > 20") == ("roe", ">", 20.0)


def test_parse_gte_lte_eq():
    assert _parse_filter_token("pe<=15") == ("pe", "<=", 15.0)
    assert _parse_filter_token("roe>=20") == ("roe", ">=", 20.0)
    assert _parse_filter_token("score=60") == ("score", "=", 60.0)


def test_parse_decimal():
    assert _parse_filter_token("pb<1.5") == ("pb", "<", 1.5)


def test_parse_junk_returns_none():
    assert _parse_filter_token("pe15") is None
    assert _parse_filter_token("pe<<15") is None
    assert _parse_filter_token("") is None
    assert _parse_filter_token("abc") is None


def test_apply_op_all_operators():
    assert _apply_op(10, "<", 15) is True
    assert _apply_op(10, ">", 15) is False
    assert _apply_op(15, "<=", 15) is True
    assert _apply_op(15, ">=", 15) is True
    assert _apply_op(15, "=", 15) is True
    assert _apply_op(15.0001, "=", 15) is False


def test_apply_op_none_returns_false():
    assert _apply_op(None, "<", 15) is False


def test_apply_op_handles_string_numerics():
    assert _apply_op("12.5", "<", 15) is True


def test_apply_op_handles_non_numeric_string():
    assert _apply_op("abc", "<", 15) is False
