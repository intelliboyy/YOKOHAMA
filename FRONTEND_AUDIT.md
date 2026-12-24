# Frontend audit — Visio-IT VMS web UI

Scope: the Next.js operator UI (`app/`, `components/`, `lib/`). The FastAPI backend, the Flutter and Expo apps and the
desktop packaging are out of scope. No API contract changed.

Method: read the source, ran build / typecheck / unit tests / the end-to-end suite on the untouched code, then
exercised the real stack in a browser (12 file cameras, 2 running analyses) at phone, tablet, laptop and desktop widths.
The same was repeated on the changed code.

## 1. Findings and what was done

### Critical

| # | Issue (before) | Resolution |
|---|---|---|
| C1 | Editing any camera silently cleared its group on the server | Fixed: the editor starts from the camera's real group. Verified by renaming a camera and re-reading it from the API |
| C2 | Live wall: no camera names on tiles; footer (pagination, pause, fullscreen) covered | Fixed: the colliding `.tile-meta` rule is scoped to the dashboard |
| C3 | System health, Reports, Audit log, Users, Departments had no URL; Back and refresh lost them | Fixed: real routes `/system`, `/reports`, `/audit`, `/users`, `/departments` |
| C4 | Every module had its own shell; Cameras and Analytics had no navigation | Fixed: one persistent app shell (top bar, sidebar, status bar) on every page |
| C5 | "Wall setup" and "Monitor settings" buttons did nothing | Fixed: "Wall setup" opens the live-stream budget control (the duplicate button is gone) |
| C6 | On Windows every screen failed with "Invalid time zone specified: UTC+05:30" in 1.2.2 (reported after release). The clock passed the backend's offset zone to the browser; earlier versions did so on the dashboard only, the shared shell spread it to all screens. Testing on macOS never produced such a name | Fixed after 1.2.2: the clock formats offset zones itself; unit tests cover them, and the end-to-end suite was also run with a Windows-style zone |

### High

| # | Issue (before) | Resolution |
|---|---|---|
| H1 | Pages looked different depending on which page was visited first (10 colliding class names) | Fixed: styles scoped to their page |
| H2 | Live mode showed 8 invented camera groups; real server groups were ignored | Fixed: groups come from the cameras; unused invented groups are removed from saved browser data |
| H3 | Site map could show no cameras at all | Fixed: the site list and default come from the cameras |
| H4 | Light theme ignored by Cameras, camera editor, Live wall | Fixed: hard-coded colours replaced by design tokens (video surfaces stay dark) |
| H5 | Theme, accent, density, mute applied only after the dashboard mounted; dark flash on load | Fixed: one preferences store, applied before first paint |
| H6 | Unusable on phones | Fixed: navigation drawer; wall, tables, dashboard and analytics rows reflow |
| H7 | Whole live wall re-rendered every second | Fixed: the clock is its own component |
| H8 | Every tile and list re-rendered every 5 s | Fixed: unchanged cameras keep their identity |
| H9 | One stream-token request per tile | Fixed: shared request |
| H10 | Each snapshot downloaded twice (found by reading the code) | Fixed: preloader and image use the same request mode |
| H11 | Invented telemetry shown as real (sparklines, "3 locations", "NORTH CAMPUS", chart hour labels) | Fixed: demo-only, or computed from real data |
| H12 | Dead controls: wall Record and bell, "View all", "Open event center", "Last 24 hours", help button, camera pagination | Fixed or removed (see section 5) |
| H13 | A rendering error blanked the app; unknown URLs showed the framework default | Fixed: error screens and a 404 inside the shell |
| H14 | Links that did nothing: "Camera details" (`?camera=`) and "Configure analytics" (`?cameraIds=`) | Fixed: the target pages read them |
| H15 | "New analysis" / "Open session" in the wall focus view reloaded the whole app | Fixed: client-side links |
| H16 | Leaving a starting live wall froze the next screen for up to 8 s: throw-away snapshot requests held every browser connection | Fixed: tiles no longer request them, and abandoned images are cancelled |
| H17 | Wall "Select" mode: every checkbox sat in the same spot over the toolbar | Fixed |

### Medium

| # | Issue (before) | Resolution |
|---|---|---|
| M1 | Viewers saw controls the server refuses | Fixed: hidden by role; deep links show "access needed" |
| M2 | `t` and `[` fired while typing and with modifier keys | Fixed |
| M3 | Dialogs ignored Escape / lost focus | Fixed for the camera editor, import, delete, new group, zone drawers, layout builder, evidence, settings, search |
| M4 | Search advertised arrow keys and "commands" that did not exist | Fixed: arrows work; pages are searchable |
| M5 | "Default algorithm", "Snapshot refresh", "Minimum alert severity" had no effect | Fixed: all three now apply |
| M6 | Evidence player re-rendered up to 60 times a second | Fixed: at most about 10 |
| M7 | Snapshot polling continued in hidden tabs | Fixed |
| M8 | Settings, evidence, camera editor, layout builder, search shipped in the first load | Fixed: loaded on demand |
| M9 | Two separate live-stream budgets | Fixed: one value |
| M10 | Type errors could ship (`ignoreBuildErrors`) | Fixed: the build type-checks |
| M11 | The default saved wall view was never applied | Fixed |
| M12 | Site time zone panel existed but was not reachable | Fixed: Settings → Time & region |
| M13 | Loading spinners only animated after the Cameras page had been opened (found by reading the code) | Fixed |
| M14 | Disabled buttons looked enabled, and first-time setup did not say what was missing (found after the audit) | Fixed: dimmed, and the form lists the missing fields. Verified on a throwaway stack; `out/` needs a rebuild to include it |

### Low

| # | Issue | Resolution |
|---|---|---|
| L1 | 18 unreachable source files | 16 removed, the time zone panel wired in (M12), `lib/analytics/ppe.ts` kept (it has tests) |
| L2 | Unused dependencies and placeholder images | Imports and images removed; `package.json` entries remain (section 5) |
| L3 | 84 KB logo drawn at 19–64 px | Not changed (the same file is used elsewhere in packaging) |
| L4 | Navigation items were buttons | Fixed: links |
| L5 | Version differed between status bar and About | Fixed: one constant |

## 2. Routing and navigation verification

* All sidebar destinations: correct URL, heading, active item and breadcrumb; no full reload.
* Back / Forward across System pages; wall focus view opens, closes on Back, reopens on Forward.
* Deep links: `/cameras?camera=`, `/analytics/new?cameraIds=`, `/analytics/session?id=`, unknown URL.
* Roles (viewer account): admin items and "New analysis" hidden; `/users` and `/analytics/new` refuse; camera rows open the
  live view instead of the editor; sign-out and session loss return to sign-in.
* Leaving the live wall releases every WebRTC connection (0 left open).

## 3. Responsive verification

No horizontal page overflow at 375, 768, 1280 and 1440 px on the main routes (the audit-log toolbar overflow found at
375 px was fixed and re-measured). Checked in a Chromium-based browser's device emulation, not on physical devices.
The analysis session page and most dialogs were not checked at phone width.

## 4. Performance measurements

Same machine, same backend, 12 file cameras, headless Chromium (Brave), static export. Single machine and few samples:
treat differences of a few tens of milliseconds as noise.

### Bundle size per route (gzip KB, modern-browser scripts)

| Route | JS before → after | CSS before → after |
|---|---|---|
| `/` | 239 → 206 | 16 → 14 |
| `/monitor` | 217 → 213 | 23 → 22 |
| `/cameras` | 211 → 203 | 21 → 20 |
| `/map` | 197 → 198 | 20 → 20 |
| `/groups` | 196 → 198 | 20 → 20 |
| `/analytics/new` | 210 → 213 | 20 → 19 |
| `/analytics/session` | 209 → 208 | 20 → 19 |

All scripts together: 1212 KB → 1146 KB (uncompressed). The dashboard gained most; other routes are about level
because every page now carries the shared shell.

### While a page sits idle for 20 s (average of 2 runs)

| Route | Component renders | Main-thread time (ms) | Requests |
|---|---|---|---|
| `/` | 1042 → 180 | 206 → 213 | 14 → 14 |
| `/monitor` | 2324 → 827 | 237 → 230 | 14 → 8 |
| `/cameras` | 402 → 143 | 64 → 97 | 14 → 8 |
| `/groups` | 228 → 70 | 42 → 130 | 4 → 8 |
| `/map` | 124 → 73 | 47 → 137 | 4 → 8 |

Groups and Site map now do more idle work than before: they gained the live clock, health indicators and
notifications of the shared shell. It stays under 1 % of one core (health polling is 5 s there, 2 s on the dashboard
and System health). Dashboard and wall main-thread time is unchanged despite far fewer renders.

### Navigation and loading

| Measure | Before | After |
|---|---|---|
| Live wall → Cameras while streams are still starting | 2.6–8.3 s | 0.04–0.36 s (7 samples) |
| Other in-app navigation (median) | 16–27 ms | 20–26 ms |
| Cold load, `/map` and `/cameras` (median of 6) | 75 ms, 71 ms | 87 ms, 89 ms |
| Stream-token requests when the wall opens | 12 | 1 |
| Requests during first load: `/`, `/monitor`, `/cameras`, `/groups` ¹ | 38, 61, 36, 20 | 52, 58, 46, 33 |
| All 12 wall streams playing | 8.2 s | 8.3 s (the media server starts streams on demand) |

¹ The extra requests are the shell's data and code, now on every page. Measured before the H16 fix, which removes
requests from the wall. Sidebar pages are fetched on hover, not all at start.

No memory leak was found before or after: over 10 wall ↔ dashboard round trips the heap moved by under 0.5 MB,
event-listener counts stayed constant, and no WebRTC connection stayed open.

## 5. Verification

| Check | Before | After |
|---|---|---|
| Typecheck | passes (errors would not fail the build) | passes, enforced by the build |
| Unit tests | 122 / 122 | 133 / 133 |
| End-to-end suite (real backend) | 8 / 8 | 8 / 8 |
| Static export and normal web build | export built | both build |
| Interaction checks (wall, layouts, saved views, groups, map, cameras, shortcuts, phone drawer) | not run | 14 / 14 |
| Development mode, all routes, demo and live mode | not run | no React errors or warnings |

Test edits: the sidebar entries are now links, so the end-to-end selectors for them changed from `button` to `link`;
the brand-logo test lists the shared top bar instead of the removed per-page headers. The interaction and performance
scripts were temporary and are not in the repository.

## 6. Behaviour changes to know about

* Removed because they did nothing: wall **Record**, wall top-bar bell, **Desktop notifications** and the account
  **Email notifications** toggle.
* Removed because the shell replaces them: per-page headers, "Back to dashboard" / "Overview" buttons, the duplicate
  wall "Monitor settings" button.
* Viewers who click a camera row now get its live view; the editor is for administrators.
* Browsers that stored the invented demo groups lose the ones no camera was assigned to.
* "Settings → Alerts, Analytics defaults, Snapshot refresh" now take effect; their old stored values are reset once.

## 7. Remaining issues

* Not tested: physical phones and tablets, Safari and Firefox, the Windows desktop app, real RTSP / USB cameras, bulk
  CSV import, sending e-mail / WhatsApp / remote pairing, the Flutter and Expo apps.
* `package.json` still lists six packages the code no longer imports (removal needs registry access):
  `pnpm remove @base-ui/react class-variance-authority clsx tailwind-merge shadcn tw-animate-css`
* Accessibility is only partly covered: much text is 11 px, the wall context menu has no arrow-key support, contrast
  was not measured, no screen-reader pass.
* Camera groups, map positions and floor plans are stored per browser (no backend API). The built-in floor plan is an
  illustration.
* Code quality debt: large component files (live wall, camera pages), minified one-line stylesheets, inline styles on
  Reports and Departments.
* Browser console, server side: 404 when closing a video session the media server already dropped; 503 for
  thumbnails while a stream wakes. Demo mode logs 404s for host metrics (no backend). `next dev` does not proxy the
  WebSocket.
* Backend, noticed while testing on macOS: stopping the desktop launcher from the end-to-end suite leaves MediaMTX
  running.

## 8. Assessment

The routing, layout and data-loss problems are fixed and covered by the checks above. The main routes fit from 375 px
to 1440 px; light theme was checked by eye on the Cameras page, the camera editor and the Live wall. Before calling it production-ready, run it on the target
Windows build with real cameras, on real phones, and do an accessibility pass.

