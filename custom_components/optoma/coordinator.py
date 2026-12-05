"""Coordinator combining projector notifications with a slow poll."""

from collections.abc import Callable
from dataclasses import dataclass, replace
import logging
import time

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    COMMAND_TIMEOUT,
    CONF_PROJECTOR_ID,
    DOMAIN,
    OUTAGE_GRACE,
    POLL_INTERVAL,
    STALE_AFTER,
)
from .protocol import (
    FIRMWARE_QUERY,
    INFO_QUERY,
    INPUT_QUERY,
    LAMP_QUERY,
    MODEL_QUERY,
    POWER_QUERY,
    SERIAL_QUERY,
    Alert,
    ModelProfile,
    Notification,
    OptomaClient,
    OptomaCommandFailed,
    OptomaConnectionError,
    PowerState,
    parse_info,
    profile_for,
    tcp_connector,
)

_LOGGER = logging.getLogger(__name__)

# How long an announced power state outranks the polled on/off bit, as long as they agree.
NOTIFICATION_TRUST_SECONDS = 120

_POLLED_BIT = {
    PowerState.STANDBY: "0",
    PowerState.COOLING: "0",
    PowerState.WARMING: "1",
    PowerState.ON: "1",
}


@dataclass(frozen=True)
class Identity:
    """What the projector says it is."""

    model_code: str
    profile: ModelProfile
    firmware: str | None
    serial: str | None


@dataclass(frozen=True)
class OptomaState:
    """Latest known projector state."""

    power: PowerState | None
    source: int | None
    lamp_hours: int | None
    display_mode: int | None = None


async def _optional_query(client: OptomaClient, code: str) -> str | None:
    """Query that some models reject; None when rejected."""
    try:
        return (await client.query(code)).strip()
    except OptomaCommandFailed:
        return None


async def async_identify(client: OptomaClient) -> Identity:
    """Ask a connected projector for its model, firmware and serial number."""
    model_code = await _optional_query(client, MODEL_QUERY) or ""
    return Identity(
        model_code=model_code,
        profile=profile_for(model_code),
        firmware=await _optional_query(client, FIRMWARE_QUERY),
        serial=await _optional_query(client, SERIAL_QUERY),
    )


type OptomaConfigEntry = ConfigEntry[OptomaCoordinator]


class OptomaCoordinator(DataUpdateCoordinator[OptomaState]):
    """Owns the projector client and merges its notifications with polled state."""

    config_entry: OptomaConfigEntry
    identity: Identity

    def __init__(self, hass: HomeAssistant, entry: OptomaConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=POLL_INTERVAL
        )
        self.client = OptomaClient(
            tcp_connector(entry.data[CONF_HOST], entry.data[CONF_PORT]),
            entry.data[CONF_PROJECTOR_ID],
            on_notification=self._handle_notification,
            on_connection=self._handle_connection,
            outage_grace=OUTAGE_GRACE,
            command_timeout=COMMAND_TIMEOUT,
        )
        self._notified: tuple[PowerState, float] | None = None
        self._last_success = 0.0
        self._alert_listeners: list[Callable[[Alert], None]] = []

    async def _async_update_data(self) -> OptomaState:
        try:
            power_bit = (await self.client.query(POWER_QUERY)).strip()
            if power_bit not in ("0", "1"):
                return self._missed_poll(f"unexpected power reply {power_bit!r}")
            display_mode = None
            if power_bit == "1":
                source, lamp_hours, display_mode = await self._picture_info()
            else:
                # In standby the projector reports no input and a garbled or zero lamp count.
                source = None
                lamp_hours = self.data.lamp_hours if self.data else None
        except OptomaConnectionError as err:
            return self._missed_poll(f"projector not responding: {err}")
        except OptomaCommandFailed as err:
            raise UpdateFailed(f"Projector rejected the power query: {err}") from err
        self._last_success = time.monotonic()
        return OptomaState(
            power=self._merge_power(power_bit),
            source=source,
            lamp_hours=lamp_hours,
            display_mode=display_mode,
        )

    def _missed_poll(self, reason: str) -> OptomaState:
        """Keep the last state through a brief hiccup; fail once it's stale or the link is down."""
        fresh = time.monotonic() - self._last_success < STALE_AFTER
        if self.client.available and self.data is not None and fresh:
            _LOGGER.debug("Poll missed, keeping last state: %s", reason)
            return self.data
        raise UpdateFailed(reason)

    async def _picture_info(self) -> tuple[int | None, int | None, int | None]:
        """Read source, lamp hours and display mode, from the combined query when the model has it."""
        info = await _optional_query(self.client, INFO_QUERY)
        if info is not None:
            try:
                record = parse_info(info)
            except ValueError:
                _LOGGER.debug("Unexpected information reply %r", info)
            else:
                return record.source, record.lamp_hours, record.display_mode
        source = await _optional_query(self.client, INPUT_QUERY)
        lamp = await _optional_query(self.client, LAMP_QUERY)
        return (
            int(source) if source and source.isdigit() else None,
            int(lamp) if lamp and lamp.isdigit() else None,
            None,
        )

    def _merge_power(self, power_bit: str) -> PowerState:
        polled = PowerState.ON if power_bit == "1" else PowerState.STANDBY
        if self._notified is None:
            return polled
        announced, at = self._notified
        fresh = time.monotonic() - at < NOTIFICATION_TRUST_SECONDS
        if fresh and _POLLED_BIT[announced] == power_bit:
            return announced
        return polled

    @callback
    def async_add_alert_listener(self, listener: Callable[[Alert], None]) -> Callable[[], None]:
        """Call `listener` for every alert the projector announces; returns an unsubscribe."""
        self._alert_listeners.append(listener)
        return lambda: self._alert_listeners.remove(listener)

    @callback
    def _handle_notification(self, notification: Notification | Alert) -> None:
        if isinstance(notification, Alert):
            for listener in list(self._alert_listeners):
                listener(notification)
            return
        self._notified = (notification.power, time.monotonic())
        if self.data is not None:
            self.async_set_updated_data(replace(self.data, power=notification.power))

    @callback
    def _handle_connection(self, connected: bool) -> None:
        if not connected:
            self.async_set_update_error(OptomaConnectionError("projector disconnected"))
        elif self.data is not None:
            self.config_entry.async_create_background_task(
                self.hass, self.async_request_refresh(), "optoma-reconnect-refresh"
            )
