# Change log 12.28.2026

## Sizes in Regular, Tall, Grande order (roadmap C-39), 2026-12-28.3
- **File:** `index.html`, two lines. The database returns sizes as G, R, T; drink tiles and size buttons now always list R, T, G. Demo mode hid this.
- **Crew see:** the size buttons move (Grande is now last). Prices unchanged.
- **Database:** no change.
- **Checked:** every drink on Walk-in, Grab and Foodpanda with the database menu; crew robot 20/20 on 5 screen sizes; 400 random taps, 0 problems.
- **Undo:** `index.html` from 214023a with a higher APP_VERSION.

## Cleaner register look (roadmap C-38), 2026-12-28.2
- **File:** `index.html`, styles and version number only. No logic, text or button order changed.
- One orange main button; navy = chosen; categories are text tabs; flat order list; header badges are plain text; corners 8/12 px.
- **Database:** no change.
- **Checked:** crew robot 20/20 on 5 screen sizes, 162 screens looked at, 1,500 random taps with 0 problems (private copy, test data).
- **Undo:** `index.html` from 04133bb with a higher APP_VERSION.

## Crew tablet polish and SOS name (roadmap C-37), version 2026-12-28.1
- **File:** `index.html` only. `UPDATE_NOW` stays false: tablets switch when no shift is open.
- Two stacked style layers rebuilt as one stylesheet: 7 text sizes (was 17), 3 corners (was 10), colors listed once per theme. Style rule: edit the rule, never add a layer below.
- Logo and "SOS · Store Operating System" in the top bar and on tablet set-up. The logo is inside the file, so it shows offline.
- Clearer green / red labels, drawn icons for close, change, back and delete, prices no longer split from their size letter, sales list says Cash / GCash / Grab / Foodpanda.
- **Not changed:** button order, selling, discounts, cash, voids, shifts, sync, home-screen icon and name.
- **Database:** no change.
- **Undo:** put back `index.html` from `f86fd27` with a higher APP_VERSION.

## Franchisee guide v1.3 (`hq/franchisee-guide.pdf`)
New photos matching the polished portal, the SOS name, and the swipe hint on tables. Sample names and prices only. No app or database change.

## HQ / Partner Portal polish and SOS name (roadmap B-40)
- **File:** `hq/index.html` only. Crew tablet not changed (no new APP_VERSION).
- Three stacked style layers rebuilt as one stylesheet: 6 text sizes, 3 corners, one icon set. Style rule: edit the rule, never add a layer below.
- Browser pop-ups replaced by in-page messages; an order payment that differs from the total needs a second tap.
- Shorter helper text, clearer reds in dark mode, breakdown table fits phones.
- Sign-in shows "Sago Loco SOS / Store Operating System"; page title and link preview too.
- **Database:** no change.
- **Checked:** private copy with test data: 194 screens (3 roles, phone + laptop, light + dark), random-tap runs for 3 roles, supply-order journey 41/41.

## HQ page: supply prices per store + menu on tablets

**Why:** older franchisees pay a different supply price list; the order form had only one. On an upright tablet the Partner Portal's top menu was cut off (Supplies half hidden, Crew not visible).

**Change (`hq/index.html` only, no tablet version change):**
- Each store is on the New or Legacy supply list (Stores & people → Edit details). The order form shows that store's prices; the database applies the same rule when the order is placed.
- Supplies → Price list has two price columns. A blank legacy price shows "price to follow", never the other list's price.
- Screens up to 1180 px wide use the bottom menu (was 760 px), so every tab is reachable on tablets.

**Database:** yes, v32, released first from the private repo.

**Checked:** supply ordering journey 40/40; price lists per role 16/16; every tab reachable at 10 screen sizes for franchisee and HQ.

**Undo:** restore the `main` commit before this one.

## Franchisee guide v1.2 (`hq/franchisee-guide.pdf`)
Nightly report email at 11 PM, tablet layout, the time-out question. Supplies photo uses sample prices only.

## HQ and Partner Portal match the register look (B-41)
- `hq/index.html`: orange main button, white outlined buttons, squarer corners, grey period switch with a white chosen button, thin outlines. Styles only; no behaviour change.
- 16 one-off spacings moved into the style sheet.
- Tested on a private copy: 194 screens, supply-order journey 41/41, 750 random taps across 3 roles, 0 problems.
- Undo: restore `hq/index.html` from 0c0e999.

## Franchisee guide v1.4 (`hq/franchisee-guide.pdf`)
Photos in the new look, tablet photos retaken, setup links expire after 1 hour, SOS name. Sample data only.
