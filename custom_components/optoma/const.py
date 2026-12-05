"""Constants for the Optoma integration."""

from datetime import timedelta

DOMAIN = "optoma"
DEFAULT_PORT = 23
DEFAULT_PROJECTOR_ID = 0
POLL_INTERVAL = timedelta(seconds=30)

CONF_PROJECTOR_ID = "projector_id"
