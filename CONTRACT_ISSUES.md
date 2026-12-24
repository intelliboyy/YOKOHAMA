# Contract issues

The spec rule: when frontend and the API contract disagree, document it here and fix both sides — never guess.

## 1. Restricted-zone intrusion config (open — frontend to change in Task 10)
Contract §A (`05 ALGORITHM UI AND CONFIGURATION CONTRACTS`) vs `lib/schemas/restricted-zone-intrusion.ts`:

| Topic | Contract §A (backend canonical) | Frontend today |
|---|---|---|
| polygon | `zones[].polygon: [[x, y], …]` | `zones[].points: [{x, y}, …]` |
| cut-outs | `zones[].exclusions` | `zones[].holes` |
| zone id | `zone_id` | `id` |
| classes | `target_classes` (COCO names) | `classes` incl. `vehicle`, `forklift` |
| dwell / cooldown / severity | per zone `dwell_time_s`, `realert_cooldown_s`, `severity` | global `dwellSeconds`, `cooldownSeconds`, `severity` |
| presence rule | `bottom_center` \| `bbox_center` \| `bbox_overlap` + `min_overlap_pct` | `foot-point` \| `bbox-center` \| `bbox-overlap` + `overlapPercent` |
| schedule | `{always, windows: [{days 0–6, from, to}]}` | `'always' \| 'weekdays'` |
| extra | `min_confidence`, `track_lost_grace_s`, `require_motion` (backend addition, see below) | `draftPoints` (UI state) |

**Interim:** the backend accepts both (`normalise_frontend_config()` in
`backend/app/analytics/algorithms_intrusion.py`): `vehicle` → car/truck/bus/motorcycle, `weekdays` → Mon–Fri all day.
`forklift` is rejected with a clear message (COCO has no forklift class; needs a custom-trained detector).
**Proposed fix (frontend, Task 10):** emit the contract shape from the editor and Zod schema; drop `forklift` from
the class list until a forklift model exists; move dwell/cooldown/severity to per-zone fields.

## 2. Backend addition: `zones[].require_motion` (proposed contract change)
Not in contract §A. Opt-in false-positive control (default `false`, contract-compatible): a track counts for the zone
only after its foot point has moved ≥ 0.5 box heights. Motivation (measured): yolox_nano detects a static signpost
in `vtest.avi` as a person (conf 0.53) for the whole clip; inside a zone that would re-alarm after every cooldown.
Proposal: add it to contract §A and to the zone sidebar in the editor ("Ignore objects that never move").

## 3. Line counting: `count_once_per_track` defaults to **false** (deviation from contract §B)
Contract §B shows `"count_once_per_track": true`. Measured on real footage (vtest.avi, PETS2009 plaza, a line across
the walkway, 28 crossings verified by slit-scan + frame crops — `backend/tests/fixtures/vtest_walkway_gt.json`):

| count_once_per_track | recall | precision |
|---|---|---|
| true  | 52 % | 100 % |
| false | 100 % | 100 % (2, 5 and 10 fps) |

"Once" drops every repeat crossing (people walking back and forth) and every person who inherits an already-counted
track ID in a group. Jitter on the line — the reason for "once" in the spec — is handled instead by a hysteresis band of
max(`debounce_px_norm`, 0.2 × box height) plus the segment rule (spec scenario `B_jitter_on_line` passes with false).
`true` stays available (UI: "Count each person/vehicle only once") for one-way gates.
**Proposal:** change the contract default to false and document the size-relative band.

## 4. Line counting additions (backend → frontend)
* No line drawn ⇒ `MID-LINE`, a horizontal line across the middle of the frame (IN = moving down unless
  `in_direction: right_to_left`). Top-level `classes / in_direction / count_mode / count_once_per_track` apply to every
  line that does not set them (same pattern as intrusion's shared zone settings).
* `overlay.lines[]` also carries `name, p1, p2, in_direction` so the overlay can draw default lines.
* `count_increment` events are batched per line and minute: created at the first crossing (snapshot of it), updated
  with `payload.{in, out, by_class, crossings, totals, ongoing}`; event-store kind `updated`.
* New `GET /api/v1/counts?session_id=&camera_id=&range=24h&bucket=60|3600` (per-minute aggregates, persisted).
* Session cameras carry `summary` (`{in, out, lines}` for counting; null otherwise).

## 5. Proximity (contract §C) — deviations
* `distance_mode` adds **`relative`** (default): distance ÷ hazard box width, so one threshold works near and far from the
  camera without calibration (defaults warning 2.0 / danger 1.0 widths). Contract `pixels_norm` is supported (÷ the longer
  frame side, aspect-corrected); **`metres` is rejected by validation** until the ground-plane calibration tool exists.
* Hazard distance is measured to the hazard's **footprint** (bottom 25 % strip of its box), not its centre.
* Extra fields: `persistence_s` (with `persistence_frames`), `clear_s`, `clear_margin` (hysteresis), `cooldown_s`.
* Episodes: one `proximity_warning` and one `proximity_danger` event at most per episode, sharing the episode key; the
  `ended` update carries `min_distance`, `max_level`, `duration_s`. Walkway `risk_zones` raise severity one step.
* COCO has no forklift: default hazards are truck / bus / car until a forklift-trained detector is installed.
* Overlay `links[]` carries `a, b, risk, distance` (configured unit) and `distance_norm` (pixels_norm) — contract keys plus
  `distance`.
**Proposal:** add `relative` and the extra fields to contract §C.

## 6. Fire / smoke (contract §F) — deviations
* Own model, as the spec allows (`app/inference/fire_smoke_model.py`, `VMS_FIRE_SMOKE_MODEL` or `models/fire_smoke.onnx`;
  optional `<model>.classes.json`). None ships with the demo, so a built-in colour + motion detector
  (`app/inference/fire_smoke_classic.py`, lower accuracy, stated in the descriptor `caveats`) is used until one is installed;
  the algorithm is always available. Recommended analysis rate 4 fps without a model (flame flicker), 1 fps with one.
* Contract names `fire/smoke.min_confidence` and `realert_cooldown_s` are accepted; the backend's own names are
  `enter_conf`/`keep_conf` (hysteresis) and `cooldown_s`. Extra fields: `min_hit_ratio`, `fast_conf`, `fast_hits`,
  `min_area`, `color_gate`, `clear_s`.
* Event types `fire_detected` / `smoke_detected`; `updated` when the region grows ≥ 50 %; `ended` with the same key.

## 7. Scope additions outside the spec's six algorithms
* **Animals** (`animals`: cat / dog / bird): `animal_detected` events, one key per presence episode (`created`,
  `updated` when the count rises, `ended`).
* **People away from desks** (`vacant_seats`): seats are LEARNED from where people sit (optional `area` polygon, no seat
  drawing). Event `people_away` when ≥ `min_people_away` (y) people have been away from their seats ≥ `away_after_min`
  (x) at once: `created` with `payload.away[{seat_id, left_at, away_s}]`, `updated` when more leave, `ended` when fewer
  than y remain away or working hours (`schedule`) end. Overlay `seats[{seat_id, bbox, state, since, away_s,
  established}]`; summary `{seats, occupied, away, away_over_limit, learning, longest_away_s}`.
Neither is in the contract; both follow the plugin interface and pass the cross-plugin contract test
(`tests/test_plugins_contract.py`).

## 8. Algorithm descriptors drive the settings form (contract §G)
`config_schema` fields carry UI annotations: `title`, `description`, `x-essential` (shown up front; the rest under
Advanced), `x-unit`, `x-order`, `x-labels` (enum value → text), `x-presets` (one-click values for list fields) and
`x-widget` (`schedule`, `time`). Only annotated fields are shown. Descriptors also carry `unavailable_reason` (e.g. no
fire/smoke model file). Shared top-level settings (intrusion `dwell_time_s`…, counting `classes`/`in_direction`…) are part
of `defaults`. The UI sends ONE config per camera: shared settings ← that camera's overrides ← its drawing.

## 9. Phone use (contract §D) and inactivity (contract §E) — deviations
* Phone: `roi` accepts the contract shape `[{zone_id, polygon}]` and plain polygons. Extra fields: `phone_confidence`
  (stage 2), `clear_s`, `stage2_interval_s`, `max_crops_per_frame`, `stage2_model` (`yolox_nano|yolox_tiny|yolox_s`),
  `schedule`. Hand/head proximity is approximated by the upper-body region (no pose model). Overlay `alerts[{kind:
  "phone", bbox}]`; summary `{phone_in_use}`.
* Inactivity: no pose model — motion energy of the person's image patch + box aspect (lying). Extra fields: `grace_s`,
  `min_confidence`, `require_prior_motion`. `post_areas[].expect_presence` enables `post_unattended`. Summary
  `{people, inactive, lying, unattended}`.
* Plugin interface addition: `infer_with_state(frame, cfg, state)` (engine calls it; default delegates to `infer`).

## 10. Profile endpoint (frontend addition)
`GET /api/v1/profile` → `{configured, admin_name, organization}`; `PUT` with `{admin_name, organization}`. Not in the
contract; replaces the hard-coded demo organisation and user names in the UI.

## 11. Detector runtime endpoints (backend addition)
`GET /api/v1/system/runtime` → `{state: pending|benchmarking|ready|error, progress, source: benchmark|cache|disabled,
model, map, device, device_key, ep, latency_ms, target_fps, budget_ms, meets_target, results[], fallbacks[],
configured_target_fps, target_range, onnxruntime, providers}`. `POST /api/v1/system/runtime/benchmark {target_fps?}` →
202 (409 `BENCHMARK_RUNNING`, 422 for a target outside 0.5–240). `/system/health` `inference.runtime` carries the short
form; `inference.models[].device` names the device. Not in the contract (it assumes a fixed model per deployment).

## 12. Authentication (security baseline) — backend additions
* Cookie sessions instead of `?token=` on every call: `POST /auth/login|setup` set HttpOnly cookies; `POST /auth/refresh`
  rotates them; `POST /auth/logout {everywhere?}`; `GET /auth/status` (public: `auth_enabled, setup_required,
  setup_allowed_here, user`); `GET|PUT /auth/me`; `POST /auth/stream-token` (WHEP). The contract's
  `GET /ws/v1?token=` still works (and `Authorization: Bearer` on REST) for non-browser clients.
* Admin: `GET|POST /users`, `PATCH|DELETE /users/{username}`, `GET /audit`, `GET /audit/export.csv`.
* Error codes: 401 `SETUP_REQUIRED`, `UNAUTHENTICATED`, `INVALID_CREDENTIALS`; 403 `FORBIDDEN` (`details.required_role`),
  `CSRF_ORIGIN`, `SETUP_LOCAL_ONLY`; 409 `ALREADY_SET_UP`, `USERNAME_TAKEN`, `LAST_ADMIN`; 422 `HOST_NOT_ALLOWED`
  (camera address outside the allowed networks); 429 `RATE_LIMITED` (+ `Retry-After`).

## 13. Evidence clips
`clip_status`: `pending | ready | failed | unavailable | expired` (contract: pending/ready), plus `clip_reason`. Clip
metadata in `payload.clip {start, duration_s, event_offset_s, requested_start}`; the box track in
`payload.track_path: [[seconds from clip start, [x1,y1,x2,y2]], …]`. 404 `CLIP_NOT_READY` (details.clip_status) while
no file exists. Settings: `GET|PUT /settings/evidence {clip_s, clips_days, events_days, min_free_gb}` (PUT: admin);
`/system/health.evidence {recording_cameras, disk_low, clip_s}`.
