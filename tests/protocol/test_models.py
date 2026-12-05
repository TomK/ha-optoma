"""Tests for per-model source tables."""

from custom_components.optoma.protocol.models import GENERIC, profile_for


def test_uhd550x_hdmi2():
    assert profile_for("6").source_label(8) == "HDMI 2/MHL"


def test_uhd550x_name():
    assert profile_for("6").name == "UHD550X"


def test_no_signal_is_none():
    assert profile_for("6").source_label(0) is None


def test_unknown_model_is_generic():
    assert profile_for("99") is GENERIC


def test_unknown_source_label():
    assert profile_for("99").source_label(5) == "Input 5"


def test_uhd550x_has_no_unverified_selectable_inputs():
    assert profile_for("6").selectable_sources == {}


def test_uhd550x_hdmi1():
    assert profile_for("6").source_label(7) == "HDMI 1"


def test_uhd550x_display_mode():
    assert profile_for("6").display_mode_label(3) == "Cinema"


def test_display_mode_none_is_none():
    assert profile_for("6").display_mode_label(0) is None


def test_unknown_display_mode():
    assert profile_for("6").display_mode_label(77) == "Mode 77"


def test_generic_display_mode_unlabelled():
    assert profile_for("99").display_mode_label(3) == "Mode 3"


def test_uhd550x_has_no_unverified_display_modes():
    assert profile_for("6").selectable_display_modes == {}
