"""Config flow for the Optoma integration."""

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import CONF_PROJECTOR_ID, DEFAULT_PORT, DEFAULT_PROJECTOR_ID, DOMAIN
from .coordinator import Identity, async_identify
from .protocol import OptomaClient, OptomaError, tcp_connector

# Seconds to wait for the projector's prompt when validating the form.
PROBE_TIMEOUT = 10.0

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(int, vol.Range(1, 65535)),
        vol.Required(CONF_PROJECTOR_ID, default=DEFAULT_PROJECTOR_ID): vol.All(
            int, vol.Range(0, 99)
        ),
    }
)


async def _probe(host: str, port: int, projector_id: int) -> Identity:
    """Open a session, identify the projector and close the session again."""
    client = OptomaClient(tcp_connector(host, port), projector_id)
    await client.start()
    try:
        await client.wait_connected(PROBE_TIMEOUT)
        return await async_identify(client)
    finally:
        await client.stop()


class OptomaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up an Optoma projector by host."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the projector's address and check it answers."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host, port = user_input[CONF_HOST], user_input[CONF_PORT]
            try:
                identity = await _probe(host, port, user_input[CONF_PROJECTOR_ID])
            except OptomaError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(identity.serial or f"{host}:{port}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Optoma {identity.profile.name}", data=user_input
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_SCHEMA, user_input),
            errors=errors,
        )
