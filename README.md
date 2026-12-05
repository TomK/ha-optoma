# Optoma Projector for Home Assistant

Control Optoma projectors from Home Assistant using Optoma's own control protocol (the RS-232
command set) over the projector's Telnet port. Local only, no cloud.

## What you get

- **Media player** (device class projector): on/off and the current input. Warming up shows as
  on, cooling down as off. Input selection appears only for models whose input codes have been
  verified (see below).
- **Power status** sensor: standby, warming, on, cooling. Warming, cooling and standby come from
  the projector's own announcements, so they show the moment they happen.
- **Lamp hours** sensor (diagnostic). The value is read while the projector is on and kept in
  standby, where projectors report it unreliably.
- **Alert** event: fires when the projector reports a fault or warning, such as over temperature,
  a stopped fan, lamp failure or lamp hours running out. Use it as an automation trigger.
- **Display mode**: a select for models whose display mode codes have been verified, otherwise a
  sensor showing the current mode.

## Projector setup

1. **Network > Control > Telnet: On.**
2. **Power Mode (Standby): Active.** In Eco standby the projector's network is off: Home
   Assistant shows it as unavailable and can't turn it on.
3. Note the **Projector ID** (Setup > Projector ID, 0 by default).

## Install

### Quick install

1. Open the repository in Home Assistant and install **Optoma Projector**:

   [![Open in the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TomK&repository=ha-optoma&category=integration)

   Still on HACS? Use this instead:

   [![Open in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=TomK&repository=ha-optoma&category=integration)

2. Restart Home Assistant.
3. Add the projector with its IP address, port 23 and projector ID:

   [![Add the Optoma integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=optoma)

### Manual install

Add `https://github.com/TomK/ha-optoma` as a custom repository (category: Integration), install
**Optoma Projector**, restart Home Assistant, then add the integration from
**Settings > Devices & services**.

## One session at a time

Optoma projectors serve a single Telnet session. The integration keeps that session open, so
while it runs nothing else (a manual telnet, another Home Assistant instance) can use the
projector's Telnet port. If the session drops, the integration reconnects at once and only
marks the projector unavailable if it can't reconnect within 30 seconds.

## Supported models

The power and lamp commands are common to Optoma projectors. Input numbers differ by model, so
each model needs its own table.

| Model | Power | Current input | Lamp hours | Input selection |
|---|---|---|---|---|
| UHD550X | on/off and warming/cooling/standby announcements verified | HDMI 2/MHL verified | verified | not yet |
| others | expected to work | shown as "Input n" | expected to work | not yet |

To add a model, open an issue with the model name, the reply to `~00151 1` and, for each input
you can feed a signal to, the reply to `~00121 1` while that input is showing.

## Development

Tests run in a Linux container (Home Assistant's `grpcio` has no macOS wheel for Python 3.14):

```sh
./scripts/test
```

The protocol code in `custom_components/optoma/protocol/` has no Home Assistant imports and takes
any asyncio stream, so it can drive a serial connection as well as Telnet.

## Trademark

Optoma and the Optoma logo are trademarks of Optoma Corporation. This project is not affiliated
with or endorsed by Optoma; the logo in `custom_components/optoma/brand/` identifies the devices it
works with.
