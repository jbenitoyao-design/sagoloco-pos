# Change log 12.31.2026

## Buy 1 Take 1 counts as 2 cups in HQ reports
- **File:** `hq/index.html` only. The tablet app and its version number are unchanged.
- Cups sold, Grande share, top drinks, breakdown and downloads count the cups served per menu item (`menu_items.cups`, 1 when missing). The downloaded Items sheet has a new last column, Cups.
- Shift reports (Z) still show Qty = buttons sold, the same as the tablet.
- **Database:** yes, additive column, released separately before this page. The page also works without it (1 cup each).
- **Checked:** script syntax, release check, report totals with mixed normal and Buy 1 Take 1 sales, nightly report on a throwaway database.
- **Undo:** `hq/index.html` from 983605a.
