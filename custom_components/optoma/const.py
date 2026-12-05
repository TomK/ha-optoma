"""Constants for the Optoma integration."""

from datetime import timedelta

DOMAIN = "optoma"
DEFAULT_PORT = 23
DEFAULT_PROJECTOR_ID = 0
POLL_INTERVAL = timedelta(seconds=30)

# Seconds a dropped session may take to reconnect before entities go unavailable.
OUTAGE_GRACE = 30.0

# Seconds to wait for a reply; the UHD550X sometimes takes 5-7 s.
COMMAND_TIMEOUT = 8.0

# Seconds after the last good poll before cached state stops being shown.
STALE_AFTER = 90.0

CONF_PROJECTOR_ID = "projector_id"
