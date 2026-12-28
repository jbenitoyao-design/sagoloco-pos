# Change log 12.28.2026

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
