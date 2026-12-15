# Dashboard: what needs you, what is running, how it goes

**UI:** `/`, the first page. **Code:** `frontend/src/features/dashboard`, one file per tile. It has no API of its own: it reads the same queries as the other pages.

## Tiles
Ready for review (the picture), Needs you, Next post (the slate), In production, Views, Next earning goal, Series, Claude use, Connections.

## Rules
- Size means importance. A new number belongs in an existing tile unless it changes what the owner does next.
- Places are named in `.bento` in `index.css`, for 1, 2 and 4 columns. They follow the width of the page area, because the sidebar can be open or closed.
- All tiles appear together, so nothing moves while data loads.
- The topic box only opens the Studio with that topic (`/studio?topic=`). Nothing is made from here.

## Traps
- Views are running totals. A post the platform did not report on a day is missing from that day.
- The next post is shown in the schedule's timezone, not the browser's.
