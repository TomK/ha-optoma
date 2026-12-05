"""Optoma ASCII command encoding and reply decoding."""

from dataclasses import dataclass
from enum import StrEnum

# Commands: "~" + two-digit projector ID + code + " " + value + CR.
POWER_SET = "00"
AV_MUTE_SET = "02"
INPUT_SET = "12"
DISPLAY_MODE_SET = "20"

# Queries take the value "1".
LAMP_QUERY = "108"
INPUT_QUERY = "121"
FIRMWARE_QUERY = "122"
POWER_QUERY = "124"
INFO_QUERY = "150"
MODEL_QUERY = "151"
SERIAL_QUERY = "353"

# The Telnet server accepts commands shorter than 26 bytes.
MAX_COMMAND_BYTES = 25


class PowerState(StrEnum):
    """Power state of the projector."""

    STANDBY = "standby"
    WARMING = "warming"
    ON = "on"
    COOLING = "cooling"


@dataclass(frozen=True)
class Reply:
    """Reply to a command: `ok` with its data (`OK…`, or `P` for pass), or a failure (`F`)."""

    ok: bool
    data: str


@dataclass(frozen=True)
class Notification:
    """A power-state change the projector announced unprompted (`INFOn`)."""

    power: PowerState


@dataclass(frozen=True)
class Alert:
    """A fault or warning the projector announced unprompted (`INFOn`, n >= 3)."""

    code: int


@dataclass(frozen=True)
class InfoRecord:
    """Decoded reply to the combined information query."""

    power_on: bool
    lamp_hours: int
    source: int
    firmware: str
    display_mode: int


_NOTIFICATIONS = {
    "INFO0": PowerState.STANDBY,
    "INFO1": PowerState.WARMING,
    "INFO2": PowerState.COOLING,
}

# Alert codes from Optoma's protocol lists. 3, 6 and 7 mean the same on every model; 4 and 8
# name the light source (lamp, LED or laser) for the model.
_ALERT_TYPES = {
    3: "out_of_range",
    4: "light_source_failure",
    5: "thermal_switch_error",
    6: "fan_lock",
    7: "over_temperature",
    8: "light_source_hours_running_out",
    9: "cover_open",
    10: "lamp_ignite_failure",
    11: "format_board_failure",
    12: "color_wheel_stopped",
    13: "over_temperature",
    14: "fan_lock",
    15: "fan_lock",
    16: "fan_lock",
    17: "fan_lock",
    18: "fan_lock",
    19: "network_restart",
    20: "light_source_degraded",
    21: "over_temperature",
    22: "over_temperature",
    23: "high_ambient_temperature",
    26: "fan_lock",
    27: "fan_lock",
}
ALERT_TYPES = sorted({*_ALERT_TYPES.values(), "other"})

# INFO24 ("system ready") reports nothing wrong.
_NOT_ALERTS = {24}

# Field widths of the information reply: power, lamp hours, source, firmware, display mode.
_INFO_LENGTH = 1 + 5 + 2 + 4 + 2


def encode(projector_id: int, code: str, value: str) -> bytes:
    """Build the bytes for one command."""
    if not 0 <= projector_id <= 99:
        raise ValueError(f"projector ID must be 0-99, got {projector_id}")
    command = f"~{projector_id:02d}{code} {value}\r".encode("ascii")
    if len(command) > MAX_COMMAND_BYTES:
        raise ValueError(f"command is {len(command)} bytes; the limit is {MAX_COMMAND_BYTES}")
    return command


def classify(line: str) -> Reply | Notification | Alert | None:
    """Decode one line from the projector; None for lines that carry nothing usable."""
    if line[:2].upper() == "OK":
        return Reply(True, line[2:])
    if line == "P":  # set commands answer P (pass) on many models
        return Reply(True, "")
    if line == "F":
        return Reply(False, "")
    if line in _NOTIFICATIONS:
        return Notification(_NOTIFICATIONS[line])
    suffix = line[4:]
    if line.startswith("INFO") and 0 < len(suffix) <= 3 and suffix.isascii() and suffix.isdigit():
        code = int(suffix)
        return None if code in _NOT_ALERTS else Alert(code)
    return None


def alert_type(code: int) -> str:
    """Event type for an alert code; `other` for codes not in Optoma's lists."""
    return _ALERT_TYPES.get(code, "other")


def parse_info(data: str) -> InfoRecord:
    """Decode the data of an information query reply, e.g. `10480508C00803`."""
    if len(data) != _INFO_LENGTH:
        raise ValueError(f"information reply must be {_INFO_LENGTH} characters, got {data!r}")
    return InfoRecord(
        power_on=data[0] == "1",
        lamp_hours=int(data[1:6]),
        source=int(data[6:8]),
        firmware=data[8:12],
        display_mode=int(data[12:14]),
    )
