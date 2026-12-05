"""Optoma control protocol: framing, messages, models and client. No Home Assistant imports."""

from .client import OptomaClient, OptomaCommandFailed, OptomaConnectionError, OptomaError
from .framing import PROMPT, LineSplitter
from .messages import (
    AV_MUTE_SET,
    FIRMWARE_QUERY,
    INFO_QUERY,
    INPUT_QUERY,
    INPUT_SET,
    LAMP_QUERY,
    MODEL_QUERY,
    POWER_QUERY,
    POWER_SET,
    SERIAL_QUERY,
    InfoRecord,
    Notification,
    PowerState,
    Reply,
    classify,
    encode,
    parse_info,
)
from .models import GENERIC, PROFILES, ModelProfile, profile_for
from .transport import Connector, tcp_connector

__all__ = [
    "AV_MUTE_SET",
    "FIRMWARE_QUERY",
    "GENERIC",
    "INFO_QUERY",
    "INPUT_QUERY",
    "INPUT_SET",
    "LAMP_QUERY",
    "MODEL_QUERY",
    "POWER_QUERY",
    "POWER_SET",
    "PROFILES",
    "PROMPT",
    "SERIAL_QUERY",
    "Connector",
    "InfoRecord",
    "LineSplitter",
    "ModelProfile",
    "Notification",
    "OptomaClient",
    "OptomaCommandFailed",
    "OptomaConnectionError",
    "OptomaError",
    "PowerState",
    "Reply",
    "classify",
    "encode",
    "parse_info",
    "profile_for",
    "tcp_connector",
]
