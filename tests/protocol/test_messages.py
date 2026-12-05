"""Tests for encoding commands and decoding projector lines."""

import pytest

from custom_components.optoma.protocol.messages import (
    Alert,
    InfoRecord,
    Notification,
    PowerState,
    Reply,
    alert_type,
    classify,
    encode,
    parse_info,
)


def test_encode():
    assert encode(0, "124", "1") == b"~00124 1\r"


def test_encode_projector_id_is_two_digits():
    assert encode(7, "00", "1") == b"~0700 1\r"


def test_encode_id_range():
    with pytest.raises(ValueError):
        encode(100, "00", "1")


def test_encode_too_long():
    with pytest.raises(ValueError):
        encode(0, "12", "x" * 30)


def test_classify_ok():
    assert classify("OK1") == Reply(True, "1")


def test_classify_ok_mixed_case():
    assert classify("Ok0") == Reply(True, "0")


def test_classify_fail():
    assert classify("F") == Reply(False, "")


def test_classify_standby():
    assert classify("INFO0") == Notification(PowerState.STANDBY)


def test_classify_warming():
    assert classify("INFO1") == Notification(PowerState.WARMING)


def test_classify_cooling():
    assert classify("INFO2") == Notification(PowerState.COOLING)


def test_classify_out_of_range_alert():
    assert classify("INFO3") == Alert(3)


def test_classify_noise():
    assert classify("garbage") is None


def test_parse_info_live():
    assert parse_info("10480508C00803") == InfoRecord(True, 4805, 8, "C008", 3)


def test_parse_info_no_signal():
    assert parse_info("10480500C00800").source == 0


def test_parse_info_standby():
    assert parse_info("00480500C00800").power_on is False


def test_parse_info_bad_length():
    with pytest.raises(ValueError):
        parse_info("1048")


def test_classify_pass():
    assert classify("P") == Reply(True, "")


def test_classify_alert():
    assert classify("INFO7") == Alert(7)


def test_classify_unknown_alert_kept():
    assert classify("INFO42") == Alert(42)


def test_classify_system_ready_ignored():
    assert classify("INFO24") is None


def test_alert_type_names():
    assert alert_type(3) == "out_of_range"
    assert alert_type(4) == "light_source_failure"
    assert alert_type(6) == "fan_lock"
    assert alert_type(15) == "fan_lock"
    assert alert_type(7) == "over_temperature"
    assert alert_type(22) == "over_temperature"
    assert alert_type(8) == "light_source_hours_running_out"
    assert alert_type(42) == "other"


def test_classify_overlong_info_ignored():
    assert classify("INFO" + "9" * 5000) is None
