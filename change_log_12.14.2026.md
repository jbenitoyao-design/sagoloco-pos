# Change log 12.14.2026

## Tablet 2026-12-14.2: new versions wait until no shift is open

**Why:** releases had to wait for after closing, so someone had to be awake late. Now any PR can be merged at any hour.

**Change (`index.html` only):**
- Self-update (C-24) still downloads a new version every 5 min, but switches only when the register is idle **and no shift is open** (after Close shift, or on the untouched Open-a-shift screen).
- New `UPDATE_NOW` flag (default `false`). A release with `UPDATE_NOW = true` keeps the old rule: switch at the next idle moment, even mid-shift. For urgent fixes only.
- Added `CLAUDE.md`: release rules for every session working in this repo.

**Note:** this version itself installs under the old rule (next idle moment), because tablets on 2026-12-14.1 don't know the new one yet.

**Database:** no change.

**Checked:** inline script syntax; demo robot: shift open + new version = no switch; after Close shift = switches; `UPDATE_NOW = true` = switches mid-shift when idle; never during an order.

## Tablet 2026-12-14.1: crew on break can still punch orders

**Reported:** Caruahan crew could not punch a customer's order while on break.

**Change (`index.html` only):**
- The C-29 Charge gate (`onDuty`) now allows crew who are timed in or on break (`status !== 'out'`). Timed out or not timed in still stops Charge.
- Removed the unused "on break" wording and "End break" button from the gate screen.
- Time clock untouched: start/end break, break timer, attendance.

**Version:** `APP_VERSION` 2026-12-14.1, layered on top of the live 2026-12-13.2 (C-34 cash boxes, KitKat off demo menu, B-03 delivery apps per store, change-fund wording). All of 2026-12-13.2 is kept.

**Database:** no change.

**Checked:** inline script syntax; Charge gate for six clock states (not timed in, in, on break, break ended, timed out, out after break).

12.14.2026
