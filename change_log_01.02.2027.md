# Change log 01.02.2027

## Store Visit page + HQ Visits tab (draft, 2027-01-02.3)
- **Files:** new `hq/visit/index.html`; `hq/index.html`; `_tests/check_syntax.js` (checks the new page too); `index.html` only for the version number (`2027-01-02.2` → `2027-01-02.3`, `UPDATE_NOW = false`).
- **Store Visit page (`/hq/visit/`):** for Area Supervisors, HQ and Franchise Admin ("HQ visit") and franchisee owners ("Self-check"; the blind cash count E3 is hidden). Same login as HQ. 5 steps: pick a store (last HQ visit and last Self-check dates), check in (live front-camera selfie + GPS: "At the store" or "Location not confirmed", never blocks), checklist (sections A to E, ★ "Required to pass" and "Live photo required" marks, big OK / Not OK buttons, Not OK needs a note and a live photo, E2 0 to 3, E3 blind cash count up to ₱100,000, "What's going well" and "What needs help"), check out (time on site, live end selfie + end GPS, missing items), summary (score, Pass / Needs attention, time on site, start and end location, too-fast flag, issues opened). Live camera with a preview and Capture button; falls back to the phone camera if the preview is blocked (gallery photos older than 5 minutes are refused). Photos are JPEG, at most 1024 px, 290 KB or less. Each answer sends the tick time and the photo time. A failed submit keeps the same visit id, so trying again never saves it twice; photos already sent are kept. Never shows POS cash or POS attendance.
- **HQ Visits tab:** HQ (after Corrections), Franchise Admin (after Supplies), franchisee (after Crew). Filters by store and type (All / HQ visits / Self-checks) and a "Start a visit" / "Do a Self-check" button. Visits list (newest 50) with label, score, Pass/Fail, time on site and flags: Too fast, Start / End GPS not confirmed, and for HQ and Franchise Admin only: GPS distance, POS mismatch and cash short / over / balanced. Tap a visit for the details: selfies, cash check and POS attendance (HQ and Franchise Admin only), notes, and every answer with its note, times and photo. Open issues list with photos. Franchisees can't read `visit_open_issues` (it reads the HQ-only visits table), so their open issues are worked out from the visits they can see, using the same rule. HQ quietly deletes visit photos older than 180 days (once a day).
- **Supervisor on `/hq/`:** now sees "Store visits have their own page" with a link, instead of "This login is for a store tablet".
- **Database:** no change in this repo. Needs v36 (store visits generic checklist), which is released separately from the private repo. Until v36 is live, both pages show a plain message and no visit can be started.
- **Checked:** `check_release.py` (against `origin/main` and `origin/feat/hq-shift-correction`), `check_syntax.js`, update robot, crew tablet robot, and a headless Chrome run of both pages with a stubbed database, fake camera and fake GPS, made-up demo data only (supervisor, franchisee and HQ visits start to finish; offline submit then retry with the same visit id; payload fields and photo paths; every upload under 290 KB; HQ, Franchise Admin and franchisee Visits tab, flags, details and what each role can't see; supervisor message; v36-missing messages).
- **Undo:** restore `hq/index.html`, `index.html` and `_tests/check_syntax.js` from `b041075`, and delete `hq/visit/`.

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
