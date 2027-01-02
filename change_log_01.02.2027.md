# Change log 01.02.2027

## HQ Corrections screen for closed shifts (draft)
- **Files:** `hq/index.html`; `index.html` only for the version number (`2027-01-02.1` → `2027-01-02.2`, `UPDATE_NOW = false`).
- **What:** new **Corrections** tab, shown only to the HQ role. Pick a store and a date, see that day's closed shifts, and correct starting cash, counted cash, opening time and closing time (Manila time). **Review changes** shows Before / After, including expected cash and the drawer difference (over / short) recalculated. **Save correction** writes only the changed fields. The correction history for the shift is listed from `shift_corrections`.
- **Errors:** plain messages when the database update (v35) isn't live yet, when permission is denied, when the database refuses (reopen, negative cash, closing before opening), or when there is no internet. Nothing is saved in those cases.
- **Reason:** v35 has no reason column, so no reason is asked. A required reason would need a database change.
- **Database:** no change in this repo. The screen needs v35 (HQ-only update of closed shifts + `shift_corrections`), which is released separately.
- **Checked:** `check_release.py`, `check_syntax.js`, update robot, crew tablet robot, and a headless browser run of the HQ page with a stubbed database and made-up demo data (HQ sees the tab; franchisee and Franchise Admin don't; before/after; save sends only changed fields; history; v35-missing and permission-denied messages).
- **Undo:** restore `hq/index.html` and `index.html` from `1094af7`.

## POS bug pass: sync safety, tablet check-in, storage errors, HQ offline alerts, Manila day bucketing, attendance hours
- **Files:** `index.html` (`2026-12-28.3` → `2027-01-02.1`, `UPDATE_NOW = false`), `hq/index.html`.
- **Tablet (`index.html`):**
  - Creates a missing `deviceId` on boot (and during setup / check-in) so older tablets start checking in with HQ, and records check-in errors in `last_error` instead of silently swallowing them.
  - Treats shift close and sale void updates that match 0 rows on HQ as failed and moves them to Sync problems instead of dropping them (void still succeeds silently if HQ already voided that sale).
  - Blocks tablet sign-out while Sync problems (`S.failed`) still holds any record.
  - Stops a sale (and rolls back the local state) with a clear plain-English error if saving to tablet storage (`localStorage`) fails; also guards shift close, void, and time punches against full storage.
  - Protects local sales, shifts, and time logs that are still in the outbox or Sync problems from being pruned after 2 days.
  - Buckets tablet days, "today" time-ins, and selfie folder dates in Asia/Manila time (UTC+8) to match HQ.
  - Adds a short reminder on the Time in / out screen that Time out does not close the shift.
- **HQ (`hq/index.html`):**
  - Treats no check-in or a stale check-in on an open shift as offline, shows "tablet has not checked in" before "shift still open", and includes the tablet's waiting queue count when offline.
  - Sorts blank `last_seen` values safely without crashing and displays "Never checked in".
  - Counts attendance hours even when time-out is missing (up to now for today's open punch, or up to the store's shift close / end of Manila day for past days), marked with `~` and keeping the `Still on shift` / `No time-out` flag.
- **Database:** no.
- **Checked:** `check_release.py`, `check_syntax.js`, focused unit tests for all 9 fixes, and headless Chromium demo-mode checks (boot without `deviceId`, full-storage sale error, sign-out blocked by Sync problems, and 0-row close mocked).
- **Undo:** restore `index.html` and `hq/index.html` from `d1ee0a2`.
