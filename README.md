# Creavision for Home Assistant

A solar dashboard for a home with panels and a battery, by [Creavision Technology](https://creavisiontechnology.com).
It also shows what your heaters could do with spare sun.

**This version only watches.** It switches nothing. It needs no account, and nothing leaves your home unless you
connect one.

- **Now:** sun, grid, battery, house and up to four devices, with the power moving between them.
- **Today:** sun, house and battery over the day, when each device ran and when it would have run on spare sun. With an
  account, also the sun expected and the level to keep for the hours to come.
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

- the battery is above the level to keep (the cautious level, unless a plan says otherwise) by at least 15 minutes of the device's energy;
- the sun charging the battery covers 90 % of the device's power;
- the house buys less than 100 W, and everything together stays under 80 % of the inverter's power;
- it is within the hours you allow.

It would stop at the level to keep, or after a minute of buying. A full battery can hide sun, so then a device "would be
tried". What the devices would have used is taken off the battery in this reckoning, until midnight.

The energy numbers begin when you set it up. They are counted from the power readings, so they differ a little from a
meter.

## With a Creavision account

This is optional, and the server for it is not open yet: until it is, choose *Continue without an account*.

An account brings a plan for the coming days: how full to keep the battery, hour by hour, made from the weather forecast
and from what your own roof produces. The plan takes the place of the cautious level. Devices still never take the
battery under the UPS level.

To connect, choose *Connect an account* in the set-up or under *Configure*, open the page it shows, sign in and type the
code. This integration never sees your password. You can end the connection from either side at any time.

**What is sent,** about every 3 hours, to Creavision's server only:

- 15-minute averages of the battery percent and of the battery, sun, house and grid power, the level that was kept, and
  the minutes when a full battery may have hidden sun.
  House power also shows when people are at home;
- for each device: plug or climate, its power, the minutes it ran and the energy it used;
- the sizes and levels you typed, and the program's version;
- the place of your home, rounded to about 5 km, for the forecast.

**What is never sent:** names of entities, rooms or devices, room temperatures, your exact address, or anything else in
Home Assistant.

Without an answer from the server, the house goes on with the last plan, and after that with the cautious level. What
could not be sent is kept for 7 days. *Update now* on the device page calls at once.

## The cards

The dashboard is one card. To show one view on a dashboard of your own:

```yaml
type: custom:creavision-solar
view: now # or today, or energy
```

## Licence

[Apache-2.0](LICENSE). It covers the code here, not the Creavision name or logo.
