/**
 * The property allowlist of every event the backoffice sends. Anything else is removed
 * before it leaves the browser. Same keys as docs/telemetry/event-schemas.json:
 * __tests__/telemetry.test.ts fails if the two ever differ.
 */
const MATERIAL = ["office", "product_id", "product_category", "programme_id", "quantity", "currency"];

export const EVENT_PROPERTIES: Record<string, readonly string[]> = {
  // Mandatory (telemetry BRIEFING). The fifth one, direct_stock_edit_rejected, is recorded by the API.
  inbound_order_created: [...MATERIAL, "order_id", "unit_cost"],
  outbound_order_created: [...MATERIAL, "order_id", "exit_type"],
  stock_threshold_triggered: [...MATERIAL, "minimum_stock"],
  kit_cost_variance_detected: [...MATERIAL, "order_id", "unit_cost", "previous_unit_cost", "variance_pct"],
  // Identified opportunities. permission_denied is also recorded by the API.
  outbound_order_rejected: [...MATERIAL, "available", "warning_shown"],
  form_validation_failed: ["form", "fields", "error_source", "product_id"],
  form_abandoned: ["form", "fields_completed", "seconds_open", "had_error"],
  supplier_rate_changed: ["supplier_id", "change_pct"],
  supplier_status_changed: ["supplier_id", "new_status"],
  incident_status_changed: ["incident_id", "from_status", "to_status", "category", "branch", "hours_in_previous_status"],
  incident_file_analyzed: ["outcome", "total_records", "invalid_records", "duration_ms"],
  candidate_search_performed: ["filters_used", "results_count"],
  user_login_succeeded: ["after_expiry"],
  user_login_failed: ["reason", "attempt"],
  session_expired: ["route", "had_unsaved_form"],
  user_registered: ["profile_completed"],
  password_reset_requested: [],
  password_reset_failed: ["reason"],
  api_latency_recorded: ["endpoint", "method", "status", "duration_ms", "sample_rate"],
  web_vital_recorded: ["route", "metric", "value", "rating"],
  frontend_error_captured: ["route", "error_name", "fingerprint", "source", "kind"],
  api_request_failed: ["endpoint", "method", "status", "duration_ms"],
  page_viewed: ["route", "previous_route"],
  telemetry_batch_dropped: ["events_lost", "reason"],
};
