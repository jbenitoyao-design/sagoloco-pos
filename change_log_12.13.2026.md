# Change log 12.13.2026

## Tablet 2026-12-13.1: crew on break can still punch orders

**Reported:** Caruahan crew could not punch a customer's order while on break.

**Root cause:** the C-29 "who is selling" gate (`onDuty` / `askWhoSells` / `renderWhoSells` in `index.html`) only let Charge through when the seller's clock status was `in`. `break` was treated like timed out and showed the "is on break" screen.

**Change (`index.html` only):**
- `onDuty` is now `status !== 'out'`, so `in` and `break` can charge. Timed out or not timed in still stops Charge (C-29 intent kept).
- Removed the dead "on break" wording and "End break" button from the gate screen.
- Bumped `APP_VERSION` to 2026-12-13.1.
- Time clock untouched: start/end break, one break per day, break badge and timer, attendance logging.

**Database:** no change. The gate is client side only and the repo has no migrations or edge functions.

**Checked:** inline script syntax; gate behavior for six clock states (not in, in, on break, break ended, timed out, out after break). Only on break changed.

**Status:** on branch `fix/allow-orders-on-break`, not pushed, not deployed.

12.13.2026

