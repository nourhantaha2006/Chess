# Power

Confirmed / on hand:

- 3x 18650 cells (Murata US18650VTC6, 3000 mAh) purchased from
  electronicsegypt.com; wired in series in a holder with a rocker switch
  (bench wiring in progress, result unconfirmed).
- 18650 charger purchased (receipt 2026-11-24).

Team design draft (UNVERIFIED):

- 3S Li-ion (10.8 V nominal) + BMS -> fuse -> switch.
- One buck converter to 5 V for ESP32 / ULN2003; separate VMOT line for
  the 3x DRV8825.

Safety: bare 18650 cells without protection are a hazard. Do not charge
in-circuit; keep away from metal; prefer a protected pack or BMS before
regular use.
