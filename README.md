# Creavision for Home Assistant

A solar dashboard for a home with panels and a battery, by [Creavision Technology](https://creavisiontechnology.com).
It also shows what your heaters could do with spare sun.

**This first version only watches.** It switches nothing, needs no account and sends nothing out of your home.

- **Now:** sun, grid, battery, house and up to four devices, with the power moving between them.
- **Today:** sun, house and battery over the day, when each device ran and when it would have run on spare sun.
- **Energy:** where your energy came from and where it went, today, this week, this month and this year.

It reads entities you already have, whichever integration brings them. It works with Home Assistant 2026.5 and later,
in English and Romanian.

## Install

1. Open the Marketplace (HACS), choose *Custom repositories*, and add `https://github.com/CreavisionTechnology/creavision-ha`
   as an *Integration*.
2. Install **Creavision** and restart Home Assistant.
3. Under *Settings, Devices & services*, add **Creavision** and answer the questions.
4. Under *Settings, Dashboards*, choose *Add dashboard* and then **Creavision Solar**.

You can also copy `custom_components/creavision` into the `custom_components` folder of your configuration.

## What it asks

| | |
|---|---|
| Battery percent, solar power, house power | needed |
| Battery power, or the charging current with the voltage | needed |
| Grid power | optional; without it, it is worked out from the others |
| Battery size, UPS level, cautious level, inverter power, size of the panels | needed |
| Up to four plugs or climate devices, the most important first | optional |

It then says in words what it reads, such as "The battery is charging with 500 W". If that is the wrong way round, one
switch turns it. Everything can be changed later with *Configure*.

## When a device would run

- the battery is above the cautious level by at least 15 minutes of the device's energy;
- the sun charging the battery covers 90 % of the device's power;
- the house buys less than 100 W, and everything together stays under 80 % of the inverter's power;
- it is within the hours you allow.

It would stop at the cautious level, or after a minute of buying. A full battery can hide sun, so then a device "would be
tried". What the devices would have used is taken off the battery in this reckoning, until midnight.

The energy numbers begin when you set it up. They are counted from the power readings, so they differ a little from a
meter.

## The cards

The dashboard is one card. To show one view on a dashboard of your own:

```yaml
type: custom:creavision-solar
view: now # or today, or energy
```

## Licence

[Apache-2.0](LICENSE). It covers the code here, not the Creavision name or logo.
