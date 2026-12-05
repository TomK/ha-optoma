"""Optoma ASCII command encoding and reply decoding."""

from dataclasses import dataclass
from enum import StrEnum

# Commands: "~" + two-digit projector ID + code + " " + value + CR.
POWER_SET = "00"
AV_MUTE_SET = "02"
INPUT_SET = "12"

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


def classify(line: str) -> Reply | Notification | None:
    """Decode one line from the projector; None for lines that carry nothing usable."""
    if line[:2].upper() == "OK":
        return Reply(True, line[2:])
    if line == "P":  # set commands answer P (pass) on many models
        return Reply(True, "")
    if line == "F":
        return Reply(False, "")
    if line in _NOTIFICATIONS:
        return Notification(_NOTIFICATIONS[line])
    return None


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
