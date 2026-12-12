# Frontend

## Default Path

- Use `studioNavigation.ts` for navigation and search, `projectHref` for project links and `episodeWorkspaceHref` for editing links. Keep compatibility routes thin.
- Both the dashboard and the character library open `/virtual-ip/[id]`. The former images route targets `#ip-images`. Character memory has its own review view.
- `/stories?create=video&role=<id>` opens the project creation form with the selected character. Consume the creation intent once. A series opens at `/stories/[id]`.
- A single video resumes in `/episodes/[id]/workspace`. Use the script tab while generating and resume on the timeline when a script exists. Preserve the selected script and clip when changing tabs. The storyboard supplies candidate media.
- Keep task links on the same routes. Never dispatch a generation request just because a user followed a link or refreshed a page.

## Structure Rules

- Pages should stay below 200 lines where practical.
- Feature state should move into hooks before pages grow further.
- Shared API access goes through `src/utils/api/client.ts`, `src/hooks/useApi.ts`, or endpoint barrels.

## Harness Notes

- API clients attach `X-Harness-Run-ID` and `X-Client-Request-ID`.
- Browser scenarios are defined in `scripts/harness/scenarios.py`.
- Browser artifact contracts include `browser_flow.json`, `console.json`, `network.json`, `dom_snapshot.json`, and `screenshot.png`.
- Frontend validation minimum is `npm run lint`; add `npm run test` for behavior changes and `npm run build` for route/layout/auth changes.
- Next checks application code and generated route types via `tsconfig.build.json`. Run `npx tsc --noEmit -p tsconfig.json` separately to include test fixtures.
- The [IP-01 checklist](tasks.md) covers cross-entry browser validation at desktop and phone widths.

## Active Debt

- Storyboard now lives under the episode workspace as a support view; keep new entry points on `Episode -> Timeline` first.
- Some shared modals still exceed the preferred size limit.
- Browser scenario coverage is foundational, not complete; see `QUALITY_SCORE.md`.
