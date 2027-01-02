# A plug that goes off by itself

A heater on a smart plug stays on when Home Assistant crashes or the Wi-Fi is down. The file here gives the plug an off
timer of its own: Home Assistant presses the button **On for 5 minutes** again every 2 minutes, and when the presses stop
coming, the plug goes off. The Creavision integration finds the button by its name and uses it by itself. Your own
automations can use it too.

| File | Plug |
|---|---|
| [athom-v2-eu.yaml](athom-v2-eu.yaml) | Athom plug V2 with ESPHome, EU shape (PG01V2-EU16A) |

**Not tried on a real plug yet.** The file passes ESPHome's own check, and the pins come from the
[list of ESPHome devices](https://devices.esphome.io/devices/Athom-Smart-Plug-PG01V2-EU16A/).

## What it does

- **On for 5 minutes:** each press starts the 5 minutes again. The plug counts them itself, without Home Assistant or
  Wi-Fi.
- **Plug:** an ordinary switch. Switched on this way, it stays on.
- **After a power cut** it is off.
- **Over 13 A** it goes off, and *Too much current* shows it. The button does nothing then, until you switch the plug on
  by hand.
- It measures power, current, voltage and energy. Choose its power in the set-up of the integration.

## Install it

1. In the ESPHome Device Builder, make a new device and put the text of the file in place of what is there.
2. Fill `wifi_ssid`, `wifi_password`, `plug_ota_password` and `plug_api_key` in your own `secrets.yaml`. ESPHome's page on
   the [native API](https://esphome.io/components/api.html) makes a key for you. Share none of them.
3. Download the built file and load it with *OTA Update* on the plug's own web page, or send it over Wi-Fi.
4. Add the plug in Home Assistant, and choose it in the set-up of the integration.

Keep a copy of the plug's first firmware from its maker, so that you can go back.

## Before you plug in a heater

- Whether your plug may carry your heater for hours is for its maker to say. Look at the label of both.
- Keep the heater's own thermostat and safety valve. This is not a safety device.
- Try it first with a lamp: press the button, switch the Wi-Fi off, and see that the plug goes off within 5 minutes.
