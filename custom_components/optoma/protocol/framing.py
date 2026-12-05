"""Split the projector's byte stream into lines."""

import re

PROMPT = b"Optoma_PJ> "

_LINE_END = re.compile(rb"[\r\n]")


class LineSplitter:
    """Turn received bytes into complete lines.

    The Telnet server prints its prompt before and after replies, pads some replies with NUL
    bytes and ends lines with any mix of CR and LF. Prompts, NULs and empty lines are dropped;
    a partial line stays buffered until its terminator arrives.
    """

    def __init__(self) -> None:
        self._buffer = b""

    def feed(self, data: bytes) -> list[str]:
        """Add received bytes and return the lines they complete."""
        # Strip the prompt from the whole buffer: it can arrive split across reads.
        self._buffer = (self._buffer + data.replace(b"\x00", b"")).replace(PROMPT, b"\n")
        *complete, self._buffer = _LINE_END.split(self._buffer)
        return [line.decode("ascii", "replace").strip() for line in complete if line.strip()]
