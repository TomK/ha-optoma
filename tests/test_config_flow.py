"""Tests for the config flow."""

import asyncio
from unittest.mock import patch

import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.optoma.const import DOMAIN
from tests.conftest import SERIAL


@pytest.fixture(autouse=True)
def skip_entry_setup():
    """Test the flow alone; entry setup has its own tests."""
    with patch("custom_components.optoma.async_setup_entry", return_value=True):
        yield


async def _submit(hass, port: int):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": "127.0.0.1", "port": port, "projector_id": 0}
    )


async def test_flow_creates_entry(hass, fake):
    result = await _submit(hass, fake.port)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Optoma UHD550X"
    assert result["result"].unique_id == SERIAL
    assert result["data"] == {"host": "127.0.0.1", "port": fake.port, "projector_id": 0}


async def test_flow_releases_session(hass, fake):
    await _submit(hass, fake.port)
    _reader, writer = await asyncio.open_connection("127.0.0.1", fake.port)
    try:
        await asyncio.sleep(0.1)
        assert fake.connections == 2
    finally:
        writer.close()


async def test_flow_cannot_connect(hass, fake):
    port = fake.port
    await fake.stop()
    result = await _submit(hass, port)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_flow_session_busy(hass, fake):
    _reader, holder = await asyncio.open_connection("127.0.0.1", fake.port)
    try:
        result = await _submit(hass, fake.port)
    finally:
        holder.close()
    assert result["errors"] == {"base": "cannot_connect"}


async def test_flow_already_configured(hass, fake, entry):
    result = await _submit(hass, fake.port)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_flow_generic_model_title(hass, fake):
    fake.replies["151"] = "OK42"
    result = await _submit(hass, fake.port)
    assert result["title"] == "Optoma projector"


async def test_flow_in_standby_uses_address(hass, fake):
    fake.replies["353"] = "F"
    result = await _submit(hass, fake.port)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == f"127.0.0.1:{fake.port}"
