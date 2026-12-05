"""Constants for the Optoma integration."""

from datetime import timedelta

DOMAIN = "optoma"
DEFAULT_PORT = 23
DEFAULT_PROJECTOR_ID = 0
POLL_INTERVAL = timedelta(seconds=30)

# Seconds a dropped session may take to reconnect before entities go unavailable.
OUTAGE_GRACE = 30.0

CONF_PROJECTOR_ID = "projector_id"
