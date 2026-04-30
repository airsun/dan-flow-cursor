"""Tests for danflow.timefmt."""

from datetime import datetime, timezone

import pytest

from danflow.timefmt import iso_from_datetime, iso_from_unix, normalize_message_ts


def test_iso_from_datetime_utc_naive():
    dt = datetime(2026, 4, 2, 12, 30, 45)
    assert iso_from_datetime(dt) == "2026-04-02T12:30:45Z"


def test_iso_from_datetime_z_suffix():
    dt = datetime(2026, 4, 2, 12, 30, 45, tzinfo=timezone.utc)
    assert iso_from_datetime(dt) == "2026-04-02T12:30:45Z"


def test_iso_from_unix():
    assert iso_from_unix(0) is None
    assert iso_from_unix(1_727_000_000) == "2024-09-22T10:13:20Z"


def test_normalize_message_ts_z():
    assert normalize_message_ts("2026-04-01T13:06:58.516Z") == "2026-04-01T13:06:58.516000Z"


def test_normalize_message_ts_unix_float_string():
    assert normalize_message_ts("1727000000") == "2024-09-22T10:13:20Z"


def test_normalize_message_ts_empty():
    assert normalize_message_ts(None) is None
    assert normalize_message_ts("") is None
    assert normalize_message_ts("   ") is None


def test_normalize_message_ts_garbage():
    assert normalize_message_ts("not-a-date") is None


@pytest.mark.parametrize(
    "raw, expect_substr",
    [
        ("2026-04-01T13:06:58+09:00", "2026-04-01T04:06:58"),  # → UTC
    ],
)
def test_normalize_message_ts_offset(raw, expect_substr):
    out = normalize_message_ts(raw)
    assert out is not None
    assert expect_substr in out
