# CLAUDE.md — Sago Loco POS (live)

Rules for any Claude (or person) changing this repo. Read before you edit. This repo is **public**: never put passwords, keys other than the publishable one, personal emails, phone numbers or money amounts from the business in it.

## What this repo is

- **`main` is live.** GitHub Pages serves `main` at pos.sagoloco.com within minutes of a merge. Merging = releasing.
- `index.html` — crew tablet app (one file: HTML, CSS, JS). Real stores use it all day.
- `hq/index.html` — HQ, Franchise Admin and franchisee (Partner Portal) back office.
- `sw.js` — offline copy. It must keep skipping `/hq` paths.
- `CNAME` — domain. Never touch.
- Database: Supabase (project URL + publishable key are in `index.html`; safe to be public). **No schema SQL lives here** yet. The owner's main Claude session runs database changes separately.

## Before you start

1. `git pull` and look at open PRs and branches: another session may be working on the same file.
2. Read the live version: `curl -s https://pos.sagoloco.com/ | grep -o "APP_VERSION = '[^']*'"`.
3. One change per branch and PR. Small is better.

## Version number (most common mistake)

- Every change to `index.html` bumps `APP_VERSION` to `YYYY-MM-DD.N`, **higher than both the live version and anything on `main`** (today's date, next N). Never reuse a number: tablets only update when the number changes, and HQ shows which version each tablet runs.
- If `main` moved while you worked: rebase, then bump above it again.
- `hq/index.html` has no tablet version; say in the PR which file changed.

## When tablets update (since 2026-12-14.2)

- Tablets download a new version anytime but **switch only when no shift is open** (after Close shift, or before Open shift). So a normal PR can be merged at any hour.
- `UPDATE_NOW = true` only for an urgent fix (wrong money, can't sell): tablets then switch at the next idle moment, even mid-shift (never during an order). Set it back to `false` in the next release.
- HQ keeps showing the old version for a store until that store closes its shift. That is expected.
- A tablet that is closed and reopened mid-shift loads the newest version anyway.

## Safety rules

- **Never interrupt or lose a sale.** Sales sit in the device outbox until synced; don't change outbox, sync, totals, void or cash-count logic without a test that proves totals still match.
- **Database must keep old tablets working.** Code can only use columns/functions that already exist live. Database changes are additive (new column with a default, new function), never rename/drop something an older tablet still uses.
- Cash boxes accept plain amounts up to ₱100,000 ("Check the amount" otherwise). Keep that.
- Crew screens: plain short English, big buttons, same layout. Restyle only; don't move things crew already know.
- No new libraries, build steps or frameworks. One file stays one file.

## Pull request checklist (put it in the PR body)

- **What changed and why** (who reported it, in plain words).
- **Version**: old → new `APP_VERSION`; `UPDATE_NOW` true/false.
- **Crew-visible?** yes/no. If yes, the crew guide and quick card need an update (the owner's main session does that).
- **Database change needed?** yes/no. If yes, don't merge: stop and say what's needed.
- **Tests run**: at least syntax-check every inline `<script>` (`node` `vm.Script`), plus a demo-mode run of the changed flow (Demo saves nothing to the database).
- **Undo**: the commit to restore (the `main` commit before yours).
- **Roadmap ID** if known (e.g. C-35). Unknown is fine; the main session assigns one.

## Change log

Add an entry to `change_log_MM.DD.YYYY.md` (today's date; create it if missing): version, what changed, database yes/no, what was checked. Same-day changes go in the same file, newest on top.

## After merging

Check the live file matches `main`:
`curl -s https://pos.sagoloco.com/ | diff - index.html && echo LIVE`. If it doesn't match after 10 minutes, say plainly it is **not live**.
