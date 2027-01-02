<img src="https://raw.githubusercontent.com/CreavisionTechnology/creavision-ha/main/custom_components/creavision/brand/icon.png" alt="" width="96" align="right">

# Creavision for Home Assistant

A solar dashboard for a home with panels and a battery, by [Creavision Technology](https://creavisiontechnology.com).
It also shows what your heaters could do with spare sun, and can switch them for you.

**At first it only watches.** It switches nothing until you let it, device by device, and that needs the solar plan of a
Creavision account. The dashboard needs no account, and nothing leaves your home unless you connect one.

![The Now view: the sun gives 3.57 kW, which runs the house and charges the battery](pictures/now.png)

*All pictures are from a made-up house.*

## What you see

- **Now:** sun, grid, battery, house and up to four devices, with the power moving between them.
- **Today:** sun, house and battery over the day, when each device ran and when it would have run on spare sun. With an
  account, also the sun expected and the level to keep for the hours to come.
- **Energy:** where your energy came from and where it went today. The last 7 days, this month and this year come with
  the solar plan.

| Today | Energy |
|---|---|
| ![The Today view: sun, house and battery over the day, and when each device ran](pictures/today.png) | ![The Energy view: where the energy came from and where it went this year](pictures/energy.png) |

It is made for the phone too, in light and dark:

| Now | Today |
|---|---|
| ![The Now view on a phone, dark](pictures/phone-now.png) | ![The Today view on a phone, dark](pictures/phone-today.png) |

## What you need

- Home Assistant 2026.5 or later. The dashboard is in English and Romanian.
- Solar panels and a battery.
- Entities that show the battery percent, the solar power, the house power and the battery's power or current. It does
  not matter which integration brings them. Nothing is read from the inverter directly.

No Creavision device is needed. Watching is free; control and the older history come with the solar plan.

## Install

1. Open the Marketplace (HACS), choose *Custom repositories*, and add `https://github.com/CreavisionTechnology/creavision-ha`
   as an *Integration*.
2. Install **Creavision** and restart Home Assistant.
3. Under *Settings, Devices & services*, add **Creavision** and answer the questions.
   It then has its own page there:

   ![The page of the integration in Home Assistant](pictures/integration.png)

   Home Assistant writes "Requires Internet" there because of the optional account. The dashboard works without it.
4. Under *Settings, Dashboards*, choose *Add dashboard* and then **Creavision Solar**.

You can also copy `custom_components/creavision` into the `custom_components` folder of your configuration.

## What it asks

| | |
|---|---|
| Battery percent, solar power, house power | needed |
| Battery power, or the charging current with the voltage | needed |
| Grid power | optional; without it, it is worked out from the others |
| Battery size, UPS level, cautious level, inverter power, size of the panels | needed |
| Whether the sun that is left is sold to the grid | "not sold", unless you change it |
| Up to four plugs or climate devices, the most important first | optional |
| For a plug without an off timer: a tick that you know what happens at a crash | needed before it is controlled |
| The switch of another automation that controls the same device | optional; while it is on, the device is left alone |

It then says in words what it reads, such as "The battery is charging with 500 W". If that is the wrong way round, one
switch turns it. Everything can be changed later with *Configure*.

![The set-up says in words what it reads now](pictures/check.png)

## When a device runs

For each device the dashboard says what it does or would do now, and why. It starts when all of these hold:

- the battery is above the level to keep (the cautious level, unless a plan says otherwise) by at least 15 minutes of the device's energy;
- the sun charging the battery covers 90 % of the device's power;
- the house buys less than 100 W, and everything together stays under 80 % of the inverter's power;
- it is within the hours you allow.

It stops at the level to keep, or after a minute of buying, and always at the UPS level. A full battery can hide sun, so
then a device is tried for 2 minutes, a climate device for 10. What a device that is only watched would have used is
taken off the battery in its reckoning, until midnight.

### If you sell to the grid

Say so under *Configure, Your house*. It needs your grid power among the readings. A device then also starts when what
would be sold has covered its power for 2 minutes, whatever the level to keep. It stays on for at least 5 minutes. Then
it stops when the sun no longer carries it for a minute, unless the battery is above the level to keep.

- **Battery first:** the battery charges as fast as before, and the devices take the rest.
- **Devices first:** they also take what would charge the battery, but nothing out of it.

No more counts as sold than the sun gives beyond what the house uses, so a wrong grid reading cannot empty the battery.
The solar power among the readings must therefore be all of your panels, also those on a second inverter.

Full batteries hide no sun in such a home, so nothing is tried there.

The energy numbers begin when you set it up. They are counted from the power readings, so they differ a little from a
meter.

## Letting it control

With the solar plan, each device has a switch *may be controlled* on the page of the integration. It is off at first.

- **A plug** is on only while there is sun to spare. Otherwise it is off.
- **A climate device** gets the target you chose while there is sun to spare, and then its old target and mode back.
  Your own target always holds.
- **You come first.** What you change by hand is left alone until the next day, or until you press *Follow the sun*. A
  change by another automation of yours counts as by hand. A plug that comes on within 90 seconds after it was switched
  off here is switched off once more, because the first order may have been lost.
- **Run 1 hour** and **Stop until tomorrow** are on the dashboard. They work without internet. Nothing runs under the
  UPS level.
- **Turning the switch off** gives the device back as it was before.

**When Home Assistant stops properly,** it first switches off what it switched on and sets climate devices back.
**When it crashes or loses power,** a plug stays as it is until Home Assistant is back, and the heater runs on its own
thermostat. Then everything is put right. A plug that goes off by itself is safer: if it has a button named
*On for 5 minutes*, that button is used and pressed again every 2 minutes. [plugs](plugs/README.md) has a file that
gives an Athom plug this button.

**When the plan ends,** it goes back to watching. Home Assistant tells you 7 days before. A boiler on a plug that was
controlled then **stays off until you switch it on**. Nothing is deleted, and Home Assistant goes on storing the history.

## Entities

You can use these in your own dashboards and automations.

| | |
|---|---|
| Now | Sun, House, Battery, Battery power, Grid, Level to keep, Energy to spare |
| Energy counters | Sun, house, bought, sent to the grid, into and from the battery, sun and grid straight to the house, devices run by the sun |
| For each device | Its power, its energy, the decision (off, on, would run, would be tried), *may be controlled*, and the buttons to run, stop and follow the sun |
| For the integration itself | Reading missing, Last call to the account, Update now |

## With a Creavision account

This is optional. Without an account, choose *Go on without one*.

An account brings a plan for the coming days: how full to keep the battery, hour by hour, made from the weather forecast
and from what your own roof produces. The plan takes the place of the cautious level. Devices still never take the
battery under the UPS level.

To connect, choose *Connect an account* in the set-up or under *Configure*, open the page it shows, sign in and type the
code. This integration never sees your password. You can end the connection from either side at any time.

**What is sent,** to Creavision's server only, about every 15 minutes:

- 15-minute averages of the battery percent and of the battery, sun, house and grid power, the level that was kept, and
  the minutes when a full battery may have hidden sun.
  House power also shows when people are at home;
- for each device: plug or climate, its power, the minutes it ran and the energy it used;
- the sizes and levels you typed, and the program's version;
- the place of your home, rounded to about 5 km, for the forecast.

**Live values.** With the switch *Send live values every minute* on, once a minute it also sends the battery percent, the
battery, sun, house and grid power, the level that is kept and the power of each device. Your page in the account then
shows the house as it is now. House power by the minute shows more than the averages: also when a kettle or an oven goes
on. Creavision keeps the minutes for 7 days. You see the switch when you connect, where it is on. If your home was
connected before version 0.5.0, it is off, and Home Assistant asks you once under *Settings, Repairs*. Change it at any
time under *Configure, Live values*.

**What is never sent:** names of entities, rooms or devices, room temperatures, your exact address, or anything else in
Home Assistant.

Without an answer from the server, the house goes on with the last plan, and after that with the cautious level. What
could not be sent is kept for 7 days, except live values, which are never sent later. *Update now* on the device page
calls at once.

## Good to know

- **A number is missing.** The dashboard names the reading that has no value. Look at that entity in the integration it
  comes from.
- **A sensor keeps its last number.** When none of the readings has reported for 10 minutes, they count as missing, and
  what was switched on goes off. A battery percent that stands still while the battery fills or empties counts as missing too.
- **The battery charges when it should be in use, or the other way round.** Under *Configure, Readings*, go on to the
  next step and turn the switch.
- **Today or Energy is empty.** The first numbers come within a few minutes. There are none from before the set-up.
- **It is not a safety device.** A heater must have a thermostat and a safety valve of its own, and the plug must be made for
  its power.

**To remove it,** delete *Creavision* under *Settings, Devices & services*, then remove it in the Marketplace and
restart. Delete the dashboard under *Settings, Dashboards*.

**Found a fault?** [Open an issue](https://github.com/CreavisionTechnology/creavision-ha/issues). Leave out what is
private: keys, network addresses, and names or places from your home. For a security problem, see
[SECURITY.md](SECURITY.md).

## The cards

The dashboard is one card. To show one view on a dashboard of your own:

```yaml
type: custom:creavision-solar
view: now # or today, or energy
```

## Licence

[Apache-2.0](LICENSE). It covers the code here, not the Creavision name or logo.
