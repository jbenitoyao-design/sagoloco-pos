# Change log 12.14.2026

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
