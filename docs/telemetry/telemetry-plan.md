# Nexova telemetry plan

Answer to the management team's RFI: can the system tell us what is happening inside it?

**Yes.** This plan defines **26 events**: **5 mandatory** ones from the telemetry BRIEFING and **21 opportunities** found by going through the backoffice. By category: inventory 6, forms 2, suppliers 2, incidents 2, candidates 1, authentication 7, performance 2, errors 2, navigation 1, telemetry 1.

The backoffice and the API send these events since `feature/telemetry-capture` (`uis/backoffice/lib/telemetry.ts` and `services/api/telemetry/`). The API checks each one and saves it in Supabase (table `telemetry_events`, section 5). The exact rules for each event are in [`event-schemas.json`](./event-schemas.json) (JSON Schema draft-07). If the two files ever disagree, the JSON wins.

Contents: [1. Questions](#1-the-questions-and-the-event-that-answers-each-one) · [2. Inventory flow](#2-the-inventory-flow) · [3. Gaps that were closed](#3-gaps-that-were-closed) · [4. Catalogue](#4-catalogue) · [5. Envelope](#5-event-envelope) · [6. Events in detail](#6-events-in-detail) · [7. Delivery](#7-delivery) · [8. Privacy](#8-privacy) · [9. Risks and exclusions](#9-risks-and-exclusions) · [10. Open decisions](#10-open-decisions)

## 1. The questions, and the event that answers each one

| Question from the team | Event |
| --- | --- |
| How many outbound orders per day? | `outbound_order_created` |
| Which products accumulate the most validation errors? | `form_validation_failed`, grouped by `product_id` |
| Is anyone trying to modify stock directly? | `direct_stock_edit_rejected` |
| When do minimum stock alerts fire the most? | `stock_threshold_triggered` |
| How many failed logins per day? | `user_login_failed`, compared with `user_login_succeeded` |
| Which sections do operators visit most? | `page_viewed` |
| Which flows are abandoned halfway? | `form_abandoned`, compared with the orders created |

## 2. The inventory flow

```mermaid
flowchart TD
  A["Log in"] -->|1| B["Assets page"]
  A -.->|2| A
  B -->|3| C["Entry or exit form"]
  C -.->|4| C
  C -.->|5| X["Leaves without saving"]
  C --> D{"API checks the order"}
  D -.->|6| C
  D -->|7| E["Order saved"]
  E -->|8| F["Stock below minimum"]
  E -->|9| G["Unusual unit cost"]
  H["Direct stock change"] -.->|10| I["Refused by the API"]
```

| Point | Where in the code | Event |
| --- | --- | --- |
| 1 | `login()` in `uis/backoffice/lib/auth.ts` | `user_login_succeeded` |
| 2 | `login()`, on error | `user_login_failed` |
| 3 | Any route change inside `app/(app)/` | `page_viewed` |
| 4 | `submit()` in `EntryForm.tsx` and `ExitForm.tsx`, when a check fails | `form_validation_failed` |
| 5 | The same forms, when the page is left | `form_abandoned` |
| 6 | `createExit()` in `lib/inventory.ts` gets a `400` | `outbound_order_rejected` |
| 7 | `createEntry()` and `createExit()` get a `201` | `inbound_order_created`, `outbound_order_created` |
| 8 | After point 7 on an exit | `stock_threshold_triggered` |
| 9 | After point 7 on an entry | `kit_cost_variance_detected` |
| 10 | `services/api`, on the refused request | `direct_stock_edit_rejected` |

Point 10 is the only one in this flow that the backoffice can't see. It has no control to edit stock, so an attempt can only come from another tool that calls the API.

How to calculate points 8 and 9:

- **Point 8.** After the `201`, call `GET /inventory/products/{id}`. That is the stock now. Stock before is that number plus the quantity of the order. Fire only if before ≥ `minimum_stock` and now < `minimum_stock`, so a product that stays low does not fire on every order.
- **Point 9.** The response of `POST /inventory/orders/inbound` includes `previous_unit_cost` (section 3). `variance_pct = (unit_cost - previous_unit_cost) / previous_unit_cost * 100`, rounded to 2 decimals. Fire if it is above 10 or below -10. If `previous_unit_cost` is `null` or 0, do nothing.

## 3. Gaps that were closed

The telemetry BRIEFING and the inventory built in NXV-0201 didn't use the same fields. The BRIEFING's names are the ones sent, and these changes made them available:

| The BRIEFING needs | Before | Change made |
| --- | --- | --- |
| `product_category`: `training_kit`, `certification`, `onboarding_equipment` | `asset.category` has other values: `hardware`, `peripherals`, `office_supplies`, `training_materials` | New column `asset.product_category`, which can be empty. `category` stays as it is |
| `programme_id` | Does not exist | New column `asset.programme_id`, in lowercase with hyphens, such as `b2b-sales`. Equipment for new hires uses `onboarding` |
| Unit cost | Does not exist | New column `asset_entry.unit_cost`, a new field in the entry form, and `previous_unit_cost` in the answer of `POST /inventory/orders/inbound` |
| Configured minimum | A constant per category, `LOW_STOCK` in `lib/inventory.ts` | New column `asset.minimum_stock`. The screen and the event use the same rule: low means **below** the minimum |
| `office`: `valencia`, `miami` | `Valencia`, `Miami` | No change. Send it in lowercase |
| `currency` | Does not exist | No change. `valencia` is `EUR` and `miami` is `USD` |
| `product_id` | `asset.id` | No change. The same number with another name |
| `sessionId`, `requestId` in the API | Not sent | `authFetch()` adds the headers `X-Session-ID` and `X-Request-ID`. The API allows both in CORS and uses them in its own events |

Values for the current assets:

| SKU | `product_category` | `programme_id` |
| --- | --- | --- |
| `NXV-IT-001`, `NXV-IT-002`, `NXV-PER-001`, `NXV-PER-002` | `onboarding_equipment` | `onboarding` |
| `NXV-TRN-001` | `training_kit` | `basic-leadership` |
| `NXV-OFF-001` (paper) | empty | empty |

An asset without `product_category` is not training or onboarding material, so it sends **no inventory events**. Its orders are still in Supabase. No current asset is a `certification`: `uv run seed-materials` in `services/api` adds sample ones.

## 4. Catalogue

### Mandatory (from the BRIEFING)

| Event | Category | We need to know... | Decision |
| --- | --- | --- | --- |
| `inbound_order_created` | Inventory | How much material is produced or purchased, for which programme, and at what cost | Plan material production based on expected enrolment demand (Elena) |
| `outbound_order_created` | Inventory | Which programmes consume the most material, and at what rate | Anticipate restocking needs before a large enrolment wave (Elena) |
| `stock_threshold_triggered` | Inventory | How often a programme runs out of available material | Adjust the minimum threshold or speed up reprinting or reproduction of that material |
| `direct_stock_edit_rejected` | Inventory | If staff are attempting to bypass material traceability controls | Reinforce training or permissions at the office where this happens most (Patricia) |
| `kit_cost_variance_detected` | Inventory | When a material supplier raises prices abnormally | Alert Elena and Laura to renegotiate or find an alternate supplier |

### Identified opportunities

| Event | Category | We need to know... | Decision |
| --- | --- | --- | --- |
| `outbound_order_rejected` | Inventory | How much demand we could not serve, and if the warning on screen is ignored | Raise the minimum stock of that asset, or redesign the warning |
| `form_validation_failed` | Forms | Which forms, fields and products cause the most mistakes | Rewrite the label or change the input of the worst field |
| `form_abandoned` | Forms | Which flows are started and not finished | Simplify that form, or split it |
| `supplier_rate_changed` | Suppliers | How often and how much supplier rates move, because the database only keeps the latest one | Choose which contracts to renegotiate first (Patricia) |
| `supplier_status_changed` | Suppliers | How often suppliers are suspended and reactivated, because the database only keeps the current status | Remove a supplier that is suspended again and again (Patricia) |
| `incident_status_changed` | Incidents | How long incidents wait in each status, because the database only keeps the last change | Move people to the branch or category where incidents wait longest |
| `incident_file_analyzed` | Incidents | If the helpdesk export is getting better or worse | Fix the export at its source instead of cleaning each file |
| `candidate_search_performed` | Candidates | Which filters consultants really use, and which searches find nobody | Keep, remove or improve filters in the next release |
| `user_login_succeeded` | Authentication | How many people use the backoffice, and what share of logins fail | Decide if low use needs training, and set the normal level for failed logins |
| `user_login_failed` | Authentication | If someone is guessing passwords, or if login is broken for everybody | Block the source, disable the account, or fix the service |
| `session_expired` | Authentication | If sessions end while people are working | Change `ACCESS_TOKEN_EXPIRE_MINUTES` |
| `user_registered` | Authentication | How fast staff adopt the backoffice, and if accounts appear when nobody was hired | Plan training, or close public registration |
| `password_reset_requested` | Authentication | How many people forget their password | Decide if single sign-on is worth its cost |
| `password_reset_failed` | Authentication | If reset links expire before people use them | Change `RESET_TOKEN_EXPIRE_MINUTES`, or the email text |
| `permission_denied` | Authentication | If people need access they don't have, or are looking at data that isn't theirs | Change a role, or talk to the person |
| `api_latency_recorded` | Performance | Which endpoints are slow for real users | Choose what to optimise first |
| `web_vital_recorded` | Performance | Which pages feel slow or jump while loading | Choose which page to improve first |
| `frontend_error_captured` | Errors | Which errors users hit that nobody reports | Fix it now or roll back the release |
| `api_request_failed` | Errors | When the API or Supabase is down for users | Restart or roll back the service, and tell the offices |
| `page_viewed` | Navigation | Which sections operators visit most, and in what order | Decide what goes first in the menu, and what to stop maintaining |
| `telemetry_batch_dropped` | Telemetry | How much data is missing | Decide if a report can be trusted, and if the retry settings are enough |

## 5. Event envelope

Every event has these eight fields, all required. The code that calls `track()` only gives the `event_type` and the `properties`. The telemetry service fills in the other six.

| Field | Type | Rule |
| --- | --- | --- |
| `eventId` | UUID | Created when the event happens. A retry keeps it, so a repeated event can be removed |
| `timestamp` | ISO 8601, UTC, ending in `Z` | When it happened, not when it was sent |
| `sessionId` | UUID, or `api-direct` | Created when the tab opens, and replaced after each successful login. `api-direct` means the API was called without `X-Session-ID`, so not from the backoffice |
| `userId` | UUID, or `anonymous` | `uuid` of the TinyDB user, from `GET /auth/me`. `anonymous` before login |
| `event_type` | string | `entity_action`, in lowercase, with the verb in the past |
| `schemaVersion` | `1.0.0` | See below |
| `requestId` | UUID | One per user action. The same value goes to the API in `X-Request-ID`, which joins the event, the API log and other events of the same action |
| `properties` | object | Only the keys in the event's allowlist |

```json
{
  "eventId": "3f1c9a52-7f0e-4d5b-9c44-0a6f3a1e8b21",
  "timestamp": "2026-12-30T14:05:09.214Z",
  "sessionId": "b7e0c2d4-11aa-4c3e-8f57-6d2b9e40c7f3",
  "userId": "5c7e7173-7192-520c-90f7-cc3c2596d92a",
  "event_type": "outbound_order_created",
  "schemaVersion": "1.0.0",
  "requestId": "e2a5d0b8-6c1f-4f7a-a3de-94b1c07f5e60",
  "properties": {
    "office": "miami",
    "product_id": 4,
    "product_category": "onboarding_equipment",
    "programme_id": "onboarding",
    "quantity": 2,
    "currency": "USD",
    "order_id": 4,
    "exit_type": "allocation"
  }
}
```

**Versions.** A new optional property raises the second number (`1.1.0`). Removing, renaming or changing the meaning of a property raises the first (`2.0.0`), and the server accepts both versions until every open tab has reloaded.

**In the database.** Table `telemetry_events`, one row per event:

- `timestamp` and `event_type` come from the envelope. `service` is the "Emitted by" of each event.
- `tags` holds the `properties`, plus `eventId`, `sessionId`, `userId`, `requestId` and `schemaVersion`. None of the allowlists use those five names, so they can't collide.
- `level` and `value` follow this table. `message` stays empty.
- `id` is the `eventId`. A batch that is sent twice is saved once.
- What it looks like: [events](./screenshots/telemetry-events-table.png) and [tags](./screenshots/telemetry-events-tags.png).

| Event | `level` | `value` |
| --- | --- | --- |
| `inbound_order_created` | `info` | `quantity` |
| `outbound_order_created` | `info` | `quantity` |
| `stock_threshold_triggered` | `warn` | `quantity` |
| `direct_stock_edit_rejected` | `warn` | empty |
| `kit_cost_variance_detected` | `warn` | `variance_pct` |
| `outbound_order_rejected` | `warn` | `quantity` |
| `form_validation_failed` | `info` | empty |
| `form_abandoned` | `info` | `seconds_open` |
| `supplier_rate_changed` | `info` | `change_pct` |
| `supplier_status_changed` | `info` | empty |
| `incident_status_changed` | `info` | `hours_in_previous_status` |
| `incident_file_analyzed` | `info` | `invalid_records` |
| `candidate_search_performed` | `info` | `results_count` |
| `user_login_succeeded` | `info` | empty |
| `user_login_failed` | `warn` | empty |
| `session_expired` | `info` | empty |
| `user_registered` | `info` | empty |
| `password_reset_requested` | `info` | empty |
| `password_reset_failed` | `warn` | empty |
| `permission_denied` | `warn` | empty |
| `api_latency_recorded` | `info` | `duration_ms` |
| `web_vital_recorded` | `info` | `value` |
| `frontend_error_captured` | `error` | empty |
| `api_request_failed` | `error` | empty |
| `page_viewed` | `info` | empty |
| `telemetry_batch_dropped` | `warn` | `events_lost` |

## 6. Events in detail

Each table is the full **allowlist** of the event. Any other key makes the event invalid (`additionalProperties: false`).

### Inventory

#### `inbound_order_created`

We capture `inbound_order_created` because we need to know how much material is produced or purchased, for which programme, and at what cost, which allows us to plan material production based on expected enrolment demand (Elena).

- **Fires when:** `POST /inventory/orders/inbound` returns `201`.
- **Group:** mandatory. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` | yes | Office of the asset, in lowercase |
| `product_id` | integer | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` | yes | Material category from the BRIEFING |
| `programme_id` | string | yes | Programme or area the material belongs to |
| `quantity` | integer | yes | Units received |
| `currency` | `EUR` / `USD` | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `order_id` | integer | yes | `asset_entry.id`, to look up the supplier in Supabase |
| `unit_cost` | number | yes | Cost of one unit, in `currency` |

#### `outbound_order_created`

We capture `outbound_order_created` because we need to know which programmes consume the most material, and at what rate, which allows us to anticipate restocking needs before a large enrolment wave (Elena).

- **Fires when:** `POST /inventory/orders/outbound` returns `201`.
- **Group:** mandatory. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None. `assigned_to` is never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` | yes | Office of the asset, in lowercase |
| `product_id` | integer | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` | yes | Material category from the BRIEFING |
| `programme_id` | string | yes | Programme or area the material belongs to |
| `quantity` | integer | yes | Units delivered |
| `currency` | `EUR` / `USD` | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `order_id` | integer | yes | `asset_exit.id` |
| `exit_type` | `allocation` / `consumption` | yes | Why the units left |

#### `stock_threshold_triggered`

We capture `stock_threshold_triggered` because we need to know how often a programme runs out of available material, which allows us to adjust the minimum threshold or speed up reprinting or reproduction of that material.

- **Fires when:** After an outbound order: stock before was at or above `minimum_stock`, and stock now is below it.
- **Group:** mandatory. **Emitted by:** `backoffice`. **Delivery:** stream. **Level:** `warn`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` | yes | Office of the asset, in lowercase |
| `product_id` | integer | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` | yes | Material category from the BRIEFING |
| `programme_id` | string | yes | Programme or area the material belongs to |
| `quantity` | integer | yes | Units left after the order |
| `currency` | `EUR` / `USD` | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `minimum_stock` | integer | yes | Configured minimum of the asset at that moment |

#### `direct_stock_edit_rejected`

We capture `direct_stock_edit_rejected` because we need to know if staff are attempting to bypass material traceability controls, which allows us to reinforce training or permissions at the office where this happens most (Patricia).

- **Fires when:** The API refuses a stock change outside an order: `PUT`, `PATCH` or `DELETE` on `/inventory/products/{id}` (`405`), or `current_stock` sent to `POST /inventory/products` (`422`).
- **Group:** mandatory. **Emitted by:** `api`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** None in `properties`. `userId` identifies an employee: only totals by office are reported.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` or null | yes | Office of the asset, in lowercase |
| `product_id` | integer or null | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` or null | yes | Material category from the BRIEFING |
| `programme_id` | string or null | yes | Programme or area the material belongs to |
| `quantity` | integer or null | yes | Stock value the user tried to set |
| `currency` | `EUR` / `USD` or null | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `method` | `GET` / `POST` / `PUT` / `PATCH` / `DELETE` | yes | HTTP method |
| `status` | `405` / `422` | yes | Status returned |

#### `kit_cost_variance_detected`

We capture `kit_cost_variance_detected` because we need to know when a material supplier raises prices abnormally, which allows us to alert Elena and Laura to renegotiate or find an alternate supplier.

- **Fires when:** After an inbound order: `unit_cost` differs by more than 10% from the average of earlier entries of the same asset and supplier. Never on the first entry.
- **Group:** mandatory. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** None. The supplier is looked up with `order_id`.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` | yes | Office of the asset, in lowercase |
| `product_id` | integer | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` | yes | Material category from the BRIEFING |
| `programme_id` | string | yes | Programme or area the material belongs to |
| `quantity` | integer | yes | Units received |
| `currency` | `EUR` / `USD` | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `order_id` | integer | yes | `asset_entry.id` |
| `unit_cost` | number | yes | Cost of one unit in this order |
| `previous_unit_cost` | number | yes | Average cost of the earlier entries |
| `variance_pct` | number | yes | Change in %, positive when the price went up |

#### `outbound_order_rejected`

We capture `outbound_order_rejected` because we need to know how much demand we could not serve, and if the warning on screen is ignored, which allows us to raise the minimum stock of that asset, or redesign the warning.

- **Fires when:** `POST /inventory/orders/outbound` returns `400` (insufficient stock).
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `office` | `valencia` / `miami` | yes | Office of the asset, in lowercase |
| `product_id` | integer | yes | Asset id in Supabase (`asset.id`) |
| `product_category` | `training_kit` / `certification` / `onboarding_equipment` | yes | Material category from the BRIEFING |
| `programme_id` | string | yes | Programme or area the material belongs to |
| `quantity` | integer | yes | Units requested |
| `currency` | `EUR` / `USD` | yes | Currency of the office: EUR for Valencia, USD for Miami. Never converted |
| `available` | integer | yes | Units available, according to the API |
| `warning_shown` | boolean | yes | True if the form was already showing the over-stock warning |

### Forms

#### `form_validation_failed`

We capture `form_validation_failed` because we need to know which forms, fields and products cause the most mistakes, which allows us to rewrite the label or change the input of the worst field.

- **Fires when:** The user submits a form and at least one field has an error, from the browser or a `422`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** Field names only, never what was typed.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `form` | `inbound_order` / `outbound_order` / `incident` / `supplier` / `register` / `profile` | yes | Which form |
| `fields` | list of string | yes | Names of the fields with an error |
| `error_source` | `browser` / `api` | yes | Who found the error |
| `product_id` | integer | no | Selected asset, in the two order forms |

#### `form_abandoned`

We capture `form_abandoned` because we need to know which flows are started and not finished, which allows us to simplify that form, or split it.

- **Fires when:** The user changed at least one field and left the page without a successful submit.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `form` | `inbound_order` / `outbound_order` / `incident` / `supplier` / `register` / `profile` | yes | Which form |
| `fields_completed` | integer | yes | Fields with a value on leaving |
| `seconds_open` | integer | yes | Seconds since the first change |
| `had_error` | boolean | yes | True if an error was visible on leaving |

### Suppliers

#### `supplier_rate_changed`

We capture `supplier_rate_changed` because we need to know how often and how much supplier rates move, because the database only keeps the latest one, which allows us to choose which contracts to renegotiate first (Patricia).

- **Fires when:** `PATCH /suppliers/{id}/rate` returns `200`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None. The rate is commercial data, so only the % is sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `supplier_id` | integer | yes | Id in the supplier directory |
| `change_pct` | number | yes | Change in %, positive when the rate went up |

#### `supplier_status_changed`

We capture `supplier_status_changed` because we need to know how often suppliers are suspended and reactivated, because the database only keeps the current status, which allows us to remove a supplier that is suspended again and again (Patricia).

- **Fires when:** `PATCH /suppliers/{id}/status` returns `200`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `supplier_id` | integer | yes | Id in the supplier directory |
| `new_status` | `active` / `suspended` | yes | Status after the change |

### Incidents

#### `incident_status_changed`

We capture `incident_status_changed` because we need to know how long incidents wait in each status, because the database only keeps the last change, which allows us to move people to the branch or category where incidents wait longest.

- **Fires when:** `PATCH /api/incidents/{id}/status` returns `200`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None. Title and description are never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `incident_id` | integer | yes | Incident id |
| `from_status` | `open` / `in_progress` | yes | Status before |
| `to_status` | `in_progress` / `resolved` / `discarded` | yes | Status after |
| `category` | `technical_failure` / `process_error` / `client_complaint` / `candidate_issue` / `staff_issue` / `sla_breach` / `data_quality` / `other` | yes | Incident category |
| `branch` | `central` / `valencia_operations` / `miami_office` / `remote` | yes | Office of the incident |
| `hours_in_previous_status` | number | yes | Hours since the previous change |

#### `incident_file_analyzed`

We capture `incident_file_analyzed` because we need to know if the helpdesk export is getting better or worse, which allows us to fix the export at its source instead of cleaning each file.

- **Fires when:** `POST /api/incidents/analyze` finishes, with or without success.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None. The file name and its rows are never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `outcome` | `analyzed` / `rejected` | yes | Result |
| `total_records` | integer | yes | Rows in the file. 0 if rejected |
| `invalid_records` | integer | yes | Rows with at least one broken rule |
| `duration_ms` | integer | yes | Time until the answer |

### Candidates

#### `candidate_search_performed`

We capture `candidate_search_performed` because we need to know which filters consultants really use, and which searches find nobody, which allows us to keep, remove or improve filters in the next release.

- **Fires when:** The candidate list settles after a filter, lookup or sort changes.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** Candidates are people: IDs, emails and typed text are never sent, only which filters were used.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `filters_used` | list of `id` / `email` / `status` / `seniority` / `availability` / `skills` / `sort` | yes | Filters with a value. Names only |
| `results_count` | integer | yes | Candidates shown |

### Authentication

#### `user_login_succeeded`

We capture `user_login_succeeded` because we need to know how many people use the backoffice, and what share of logins fail, which allows us to decide if low use needs training, and set the normal level for failed logins.

- **Fires when:** `POST /auth/login` returns `200`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** `userId` is a pseudonym. No email.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `after_expiry` | boolean | yes | True if the previous session had expired |

#### `user_login_failed`

We capture `user_login_failed` because we need to know if someone is guessing passwords, or if login is broken for everybody, which allows us to block the source, disable the account, or fix the service.

- **Fires when:** `POST /auth/login` fails, or does not answer.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** stream. **Level:** `warn`.
- **Personal or sensitive data:** The email and password typed are never sent. `userId` is `anonymous`.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `reason` | `invalid_credentials` / `account_disabled` / `invalid_format` / `network_error` / `server_error` | yes | Why it failed |
| `attempt` | integer | yes | Failed attempts in this tab since the last success |

#### `session_expired`

We capture `session_expired` because we need to know if sessions end while people are working, which allows us to change `ACCESS_TOKEN_EXPIRE_MINUTES`.

- **Fires when:** A request returns `401` and the user is sent to `/login`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `route` | string | yes | Page address as a pattern, without the part after `?` |
| `had_unsaved_form` | boolean | yes | True if a form had changes that were lost |

#### `user_registered`

We capture `user_registered` because we need to know how fast staff adopt the backoffice, and if accounts appear when nobody was hired, which allows us to plan training, or close public registration.

- **Fires when:** `POST /users` returns `201`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None. Email, name, phone and address are never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `profile_completed` | boolean | yes | True if name, phone and address were filled in |

#### `password_reset_requested`

We capture `password_reset_requested` because we need to know how many people forget their password, which allows us to decide if single sign-on is worth its cost.

- **Fires when:** `POST /auth/forgot-password` returns `200`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** The email is never sent. The event is the same whether or not it is registered.

Allowlist: empty. `properties` is `{}`.

#### `password_reset_failed`

We capture `password_reset_failed` because we need to know if reset links expire before people use them, which allows us to change `RESET_TOKEN_EXPIRE_MINUTES`, or the email text.

- **Fires when:** `POST /auth/reset-password` returns `400`.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** The token in the link is never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `reason` | `expired` / `already_used` / `invalid` | yes | Why it failed |

#### `permission_denied`

We capture `permission_denied` because we need to know if people need access they don't have, or are looking at data that isn't theirs, which allows us to change a role, or talk to the person.

- **Fires when:** The API returns `403` to a logged-in user.
- **Group:** opportunity. **Emitted by:** `api`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** `userId` identifies an employee: read only by the technology team.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `endpoint` | string | yes | API path as a pattern, such as `/inventory/products/{id}` |
| `method` | `GET` / `POST` / `PUT` / `PATCH` / `DELETE` | yes | HTTP method |

### Performance

#### `api_latency_recorded`

We capture `api_latency_recorded` because we need to know which endpoints are slow for real users, which allows us to choose what to optimise first.

- **Fires when:** The backoffice gets an answer from the API. Sampled, see section 7.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `endpoint` | string | yes | API path as a pattern, such as `/inventory/products/{id}` |
| `method` | `GET` / `POST` / `PUT` / `PATCH` / `DELETE` | yes | HTTP method |
| `status` | integer | yes | HTTP status |
| `duration_ms` | integer | yes | From the request until the answer starts to arrive |
| `sample_rate` | number | yes | Share of calls recorded, to scale totals |

#### `web_vital_recorded`

We capture `web_vital_recorded` because we need to know which pages feel slow or jump while loading, which allows us to choose which page to improve first.

- **Fires when:** Next.js reports a Web Vital for a page.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `route` | string | yes | Page address as a pattern, without the part after `?` |
| `metric` | `LCP` / `INP` / `CLS` / `TTFB` / `FCP` | yes | Web Vital |
| `value` | number | yes | Milliseconds, except CLS, which has no unit |
| `rating` | `good` / `needs-improvement` / `poor` | yes | Google's rating |

### Errors

#### `frontend_error_captured`

We capture `frontend_error_captured` because we need to know which errors users hit that nobody reports, which allows us to fix it now or roll back the release.

- **Fires when:** `window.onerror`, `unhandledrejection`, or an error boundary.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** stream. **Level:** `error`.
- **Personal or sensitive data:** Error messages can contain names or emails, so the message is replaced by a fingerprint.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `route` | string | yes | Page address as a pattern, without the part after `?` |
| `error_name` | string | yes | Error class, such as `TypeError` |
| `fingerprint` | string | yes | Short code calculated from the error name and the file, line and column where it happened |
| `source` | string | yes | File, line and column of the first stack line, without the domain |
| `kind` | `error` / `unhandled_rejection` / `error_boundary` | yes | Where it was caught |

#### `api_request_failed`

We capture `api_request_failed` because we need to know when the API or Supabase is down for users, which allows us to restart or roll back the service, and tell the offices.

- **Fires when:** A request gets a `5xx`, or no answer.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** stream. **Level:** `error`.
- **Personal or sensitive data:** None. The answer's body is never sent.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `endpoint` | string | yes | API path as a pattern, such as `/inventory/products/{id}` |
| `method` | `GET` / `POST` / `PUT` / `PATCH` / `DELETE` | yes | HTTP method |
| `status` | integer or null | yes | HTTP status. `null` if there was no answer |
| `duration_ms` | integer | yes | Time until it failed |

### Navigation

#### `page_viewed`

We capture `page_viewed` because we need to know which sections operators visit most, and in what order, which allows us to decide what goes first in the menu, and what to stop maintaining.

- **Fires when:** The route changes inside the backoffice, or a page loads.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `info`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `route` | string | yes | Page address as a pattern, without the part after `?` |
| `previous_route` | string or null | yes | Page address as a pattern, without the part after `?` |

### Telemetry

#### `telemetry_batch_dropped`

We capture `telemetry_batch_dropped` because we need to know how much data is missing, which allows us to decide if a report can be trusted, and if the retry settings are enough.

- **Fires when:** A batch is discarded after its last retry. Sent after the next batch that works, or when the page closes.
- **Group:** opportunity. **Emitted by:** `backoffice`. **Delivery:** batch. **Level:** `warn`.
- **Personal or sensitive data:** None.

| Allowed property | Type | Required | Description |
| --- | --- | --- | --- |
| `events_lost` | integer | yes | Events in the discarded batch |
| `reason` | `network_error` / `http_error` | yes | Last failure |

## 7. Delivery

**Stream** means the event is processed when it reaches the server, which is at most about 10 seconds after it happens. **Batch** means a job reads the stored events once a day. The question is always the same: does the decision get worse if it waits until tomorrow?

### Stream

| Event | Why it can't wait |
| --- | --- |
| `stock_threshold_triggered` | The next delivery can fail the same day. Reprinting has to start before the stock reaches zero. |
| `user_login_failed` | An attack or a broken login has to be stopped while it is happening. |
| `frontend_error_captured` | A bad release breaks the page for everyone until someone acts. |
| `api_request_failed` | Nobody can register orders while it lasts. |

Suggested alerts, to adjust after two weeks of real data:

| Alert | Rule | Who |
| --- | --- | --- |
| Material running out | Every `stock_threshold_triggered` | Elena for `training_kit` and `certification`, Patricia for `onboarding_equipment` |
| Possible attack | 10 `user_login_failed` with `invalid_credentials` in 5 minutes | Technology |
| Login broken | 3 `user_login_failed` with `network_error` or `server_error` in 5 minutes | Technology |
| API down | 5 `api_request_failed` in 1 minute | Technology |
| Bad release | The same `fingerprint` in 3 sessions in 10 minutes | Technology |

### Batch

| Event | Why it can wait |
| --- | --- |
| `inbound_order_created` | Production is planned by week. Nobody acts on one delivery within minutes. |
| `outbound_order_created` | A consumption rate only makes sense over days. The urgent case, running out, has its own stream event. |
| `direct_stock_edit_rejected` | The attempt already failed, so nothing is at risk. Training is decided from a weekly pattern. |
| `kit_cost_variance_detected` | Renegotiating takes days. A daily summary reaches Elena and Laura in time, without interrupting them for each delivery. |
| `outbound_order_rejected` | The person already saw the error. The minimum is reviewed weekly. |
| `form_validation_failed` | Forms are improved in the next release, not in minutes. |
| `form_abandoned` | Abandonment is a rate. It needs days of data to mean something. |
| `supplier_rate_changed` | Contracts are reviewed monthly. |
| `supplier_status_changed` | It is a pattern over months. |
| `incident_status_changed` | Staffing is reviewed weekly. |
| `incident_file_analyzed` | Files are uploaded a few times a week. |
| `candidate_search_performed` | It feeds product decisions, not daily work. |
| `user_login_succeeded` | It is the baseline of a daily rate. |
| `session_expired` | It is one setting, reviewed with a week of data. |
| `user_registered` | Accounts are compared with new hires once a week. |
| `password_reset_requested` | It supports a yearly decision. |
| `password_reset_failed` | It is one setting, reviewed with weeks of data. |
| `permission_denied` | Access was already refused. The pattern is reviewed daily. |
| `api_latency_recorded` | Optimisation is planned work. A complete outage is covered by `api_request_failed`. |
| `web_vital_recorded` | It feeds planned work. |
| `page_viewed` | It is a monthly picture. |
| `telemetry_batch_dropped` | It explains a gap in a report. It does not stop anyone's work. |

### Sending

- Events wait in a queue in memory. It is sent every 10 seconds, or when it reaches 20 events.
- When the tab is hidden or closed, what is left goes out with `navigator.sendBeacon`.
- A failed batch is tried again 3 times, after 1, 2 and 4 seconds. Then it is discarded. `telemetry_batch_dropped` reports it after the next batch that works, or when the page closes.
- Telemetry never blocks or breaks a screen. An error inside it is ignored.
- Calls to the telemetry endpoint don't create `api_latency_recorded` or `api_request_failed`. Otherwise each batch would create the next one.

### Frequent events

| Event | Limit |
| --- | --- |
| `api_latency_recorded` | All answers of 1 second or more (`sample_rate` 1), and 10% of the rest (`sample_rate` 0.1). Each event counts as `1 / sample_rate` calls |
| `candidate_search_performed` | Debounce: 1 second without changes |
| `page_viewed` | The same route twice within 1 second counts once |
| `web_vital_recorded` | Once per metric and page load |
| `frontend_error_captured` | At most 5 per minute with the same `fingerprint` in a tab |
| `api_request_failed` | At most 10 per minute per `endpoint` in a tab |
| `form_validation_failed` | Once per submit, with all its fields, not once per key press |
| `form_abandoned` | Once per visit to a form |

The mandatory events are never sampled or limited.

## 8. Privacy

1. **Names, emails, phone numbers and addresses are never sent**, nor passwords, tokens or text typed by a person. This covers candidates, clients, consultants and employees.
2. **Who receives a kit is never sent.** `assigned_to` stays in Supabase.
3. **`userId` is a pseudonym, not anonymous data.** With access to TinyDB it leads to a person, so it is still personal data under the GDPR. Reports group by office, programme or page, never by person. The one exception is `permission_denied`: the technology team can look up who it was, to fix their access.
4. **Addresses are sent as patterns, without the part after `?`.** `/reset-password?token=...` would send a working password reset link, and `/users/42` would name a user.
5. **Error messages are replaced by a fingerprint**, because a message can include what a person typed.
6. **Supplier rates are sent only as a percentage.** Unit costs of material are sent, because the BRIEFING asks for them. They are commercial data, so the table is for internal use only.
7. **The allowlist is checked twice:** in the backoffice before queueing, and in the API before saving (`services/api/telemetry/contract.py`). The API refuses an event with a key that is not listed, or a wrong value. The rest of the batch is saved.

## 9. Risks and exclusions

### Considered and discarded

| Event | Why not |
| --- | --- |
| `form_started` | `form_abandoned` plus the successful events already give the rate. It would double the volume for the same answer |
| `stock_warning_shown` | On its own it leads to no decision. It is now `warning_shown` inside `outbound_order_rejected`, where it shows if the warning is ignored |
| `button_clicked`, mouse movement, session recording | No question needs them. They are expensive, and recordings would capture candidate data |
| `field_changed` | It would send what people type, letter by letter |
| `asset_created` | Rare, and Supabase already keeps every asset |
| `vacancy_match_viewed` | `page_viewed` on `/matching` answers the same question. The vacancy and the candidates would add sensitive data |
| `candidate_profile_viewed` | It would build a record of who looked at which person. If it is ever needed, it is an access log with its own legal basis, not telemetry |
| `user_logged_out` | Most people close the tab, so session length would be wrong. No decision depends on it |
| `password_reset_completed` | The number of requests and of failures is enough |
| Forecasts and other scripts | They run by hand, a few times a year. Their results are already saved in files |

### Not captured, on purpose

- IP address, browser details and location: no question needs them.
- The interface language: it is independent of the office, and nobody asked for it.
- Currency conversions: the BRIEFING asks for local currency. A report can convert later, with the rate it chooses.
- The public website: visitors have not agreed to be measured.

### Risks

| Risk | What we do |
| --- | --- |
| Events are lost when a tab closes or the network fails | Supabase is the source of truth for orders. Telemetry is for trends. `telemetry_batch_dropped` shows how much is missing |
| A user can send false events from the browser | Never use telemetry for billing, stock or sanctions |
| Two people order at once, and point 8 calculates a wrong "stock before" | Accepted: at worst an alert is missed or repeated. The stock itself is always right |
| Staff feel watched | Tell them what is measured and why before switching it on. No reports by person, with the one exception in section 8 |
| Too many alerts, so nobody reads them | Only 4 of 26 events are stream. Review the rules after two weeks |
| The table grows without limit | Sampling and the limits in section 7, and a retention period (section 10) |

## 10. Open decisions

None of these blocks the instrumentation. They need an answer before real staff use it.

| Decision | Proposal | Who decides |
| --- | --- | --- |
| How long to keep events | 13 months, to compare a month with the same one last year. The application never deletes events, so this would be a separate scheduled job | Sergio (CTO) |
| How to inform staff in Valencia and Miami | A short notice in the backoffice before it goes live | Patricia (HR), with legal advice |
| Minimum stock of each asset | Start with 5 for equipment and 10 for training material | Elena and Patricia |
| Limit for an unusual cost | 10%, the example in the BRIEFING | Elena and Laura |
