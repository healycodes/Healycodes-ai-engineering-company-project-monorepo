/**
 * Client for the inventory API (services/api /inventory). Every call goes through
 * authJson(), which adds the token, handles 401 and turns API errors into messages.
 *
 * Names follow services/api/inventory/nexova-BRIEFING.md: an Asset, an AssetEntry
 * (a delivery received) and an AssetExit (an allocation or a consumption).
 */
import { API_URL, ApiError, authJson } from "./auth";
import { percentChange, track } from "./telemetry";

/** Same API as the rest of the backoffice, unless this variable points somewhere else. */
const INVENTORY_API_URL = (process.env.NEXT_PUBLIC_INVENTORY_API_URL || API_URL).replace(/\/$/, "");

export const CATEGORIES = ["hardware", "peripherals", "office_supplies", "training_materials"] as const;
export const OFFICES = ["Valencia", "Miami"] as const;
export const EXIT_TYPES = ["allocation", "consumption"] as const;

export type Category = (typeof CATEGORIES)[number];
export type Office = (typeof OFFICES)[number];
export type ExitType = (typeof EXIT_TYPES)[number];

export const CATEGORY_LABELS: Record<Category, string> = {
  hardware: "Hardware",
  peripherals: "Peripherals",
  office_supplies: "Office supplies",
  training_materials: "Training materials",
};
export const EXIT_TYPE_LABELS: Record<ExitType, string> = {
  allocation: "Allocation",
  consumption: "Consumption",
};

export interface AssetSummary {
  id: number;
  name: string;
  sku: string;
  category: Category;
  office: Office;
  /** Empty for assets that are not training or onboarding material, such as paper. */
  product_category: string | null;
  programme_id: string | null;
  minimum_stock: number;
}

export interface Asset extends AssetSummary {
  current_stock: number;
}

export interface NewAssetEntry {
  asset_id: number;
  quantity: number;
  supplier: string;
  unit_cost: number;
  office: Office;
}

export interface NewAssetExit {
  asset_id: number;
  quantity: number;
  exit_type: ExitType;
  assigned_to: string | null;
  office: Office;
}

interface OrderBase {
  id: number;
  asset_id: number;
  asset: AssetSummary;
  quantity: number;
  office: Office;
  created_at: string;
  user_uuid: string;
}
export type Order =
  | (OrderBase & { order_type: "inbound"; supplier: string })
  | (OrderBase & { order_type: "outbound"; exit_type: ExitType; assigned_to: string | null });

/* ------------------------------------------------------------------ requests */

const post = <T>(path: string, body: unknown) =>
  authJson<T>(path, { method: "POST", body: JSON.stringify(body) }, INVENTORY_API_URL);

export const listAssets = () => authJson<Asset[]>("/inventory/products", {}, INVENTORY_API_URL);

export const getAsset = (id: number) => authJson<Asset>(`/inventory/products/${id}`, {}, INVENTORY_API_URL);

/** Registers an entry, and records it (and an unusual cost) in telemetry. */
export async function createEntry(body: NewAssetEntry, asset: AssetSummary): Promise<{ id: number }> {
  const entry = await post<{ id: number; previous_unit_cost: number | null }>("/inventory/orders/inbound", body);
  const material = materialProperties(asset, body.quantity);
  if (material) {
    const cost = { ...material, order_id: entry.id, unit_cost: body.unit_cost };
    track("inbound_order_created", cost);
    if (entry.previous_unit_cost) {
      const variance_pct = percentChange(entry.previous_unit_cost, body.unit_cost);
      if (Math.abs(variance_pct) > COST_VARIANCE_LIMIT) {
        track("kit_cost_variance_detected", { ...cost, previous_unit_cost: entry.previous_unit_cost, variance_pct });
      }
    }
  }
  return entry;
}

/** Registers an exit. Records it, a refusal for lack of stock, and the stock falling below its minimum. */
export async function createExit(body: NewAssetExit, asset: AssetSummary, warningShown = false): Promise<{ id: number }> {
  const material = materialProperties(asset, body.quantity);
  let exit: { id: number };
  try {
    exit = await post<{ id: number }>("/inventory/orders/outbound", body);
  } catch (error) {
    if (material && error instanceof ApiError && error.status === 400) {
      void withFreshStock(asset, (fresh) =>
        track("outbound_order_rejected", { ...material, available: fresh.current_stock, warning_shown: warningShown }));
    }
    throw error;
  }
  if (material) {
    track("outbound_order_created", { ...material, order_id: exit.id, exit_type: body.exit_type });
    void withFreshStock(asset, (fresh) => {
      const before = fresh.current_stock + body.quantity;
      // Only when this order crossed the line, not on every order of an asset that is already low.
      if (before >= fresh.minimum_stock && fresh.current_stock < fresh.minimum_stock) {
        track("stock_threshold_triggered", {
          ...material, quantity: fresh.current_stock, minimum_stock: fresh.minimum_stock,
        });
      }
    });
  }
  return exit;
}

export const listOrders = () => authJson<Order[]>("/inventory/orders", {}, INVENTORY_API_URL);

/** Email of each user by uuid, so the history can say who created an order. */
export async function listCreators(): Promise<Record<string, string>> {
  const users = await authJson<{ uuid: string; email: string }[]>("/users");
  return Object.fromEntries(users.map((user) => [user.uuid, user.email]));
}

/* ------------------------------------------------------------------ telemetry */

/** A unit cost that changes more than this, in %, is unusual (telemetry BRIEFING). */
export const COST_VARIANCE_LIMIT = 10;

export const CURRENCY: Record<Office, "EUR" | "USD"> = { Valencia: "EUR", Miami: "USD" };

/** The fields that every inventory event needs, or null if the asset is not training or onboarding material. */
function materialProperties(asset: AssetSummary, quantity: number): Record<string, unknown> | null {
  if (!asset.product_category || !asset.programme_id) return null;
  return {
    office: asset.office.toLowerCase(),
    product_id: asset.id,
    product_category: asset.product_category,
    programme_id: asset.programme_id,
    quantity,
    currency: CURRENCY[asset.office],
  };
}

/** Runs after the order is finished, so a failure here changes nothing on the screen. */
async function withFreshStock(asset: AssetSummary, record: (fresh: Asset) => void): Promise<void> {
  try {
    record(await getAsset(asset.id));
  } catch {
    /* the event is lost, the order is not */
  }
}

/* ------------------------------------------------------------------ rules */

/**
 * Stock levels. Each asset has its own `minimum_stock` in the database, so the limits can
 * change without a new release:
 *
 * - out: nothing left
 * - low: below the minimum. The same rule fires the stock_threshold_triggered event
 * - healthy: at the minimum or above
 *
 * The first values are 5 for equipment (handed out one by one), 10 for training material
 * (about one workshop) and 20 for office supplies (used every day).
 */
export type StockLevel = "healthy" | "low" | "out";

export function stockLevel(asset: Pick<Asset, "current_stock" | "minimum_stock">): StockLevel {
  if (asset.current_stock <= 0) return "out";
  return asset.current_stock < asset.minimum_stock ? "low" : "healthy";
}

/** Two assets can share a name (one per office), so the SKU and office tell them apart. */
export const assetLabel = (asset: AssetSummary) => `${asset.name} — ${asset.sku} (${asset.office})`;

/** A whole number above zero, or null. */
export function parseQuantity(value: string): number | null {
  if (!/^\d+$/.test(value.trim())) return null;
  const quantity = Number(value);
  return quantity > 0 ? quantity : null;
}

/** Warning for the exit form. The API enforces the real rule. */
export function overStockWarning(quantity: string, available: number | null): string | null {
  const units = parseQuantity(quantity);
  if (units === null || available === null || units <= available) return null;
  return `Only ${available} available. This exit asks for ${units}.`;
}

export interface EntryFields {
  asset_id: string;
  quantity: string;
  supplier: string;
  unit_cost: string;
  office: Office | "";
}

export interface ExitFields {
  asset_id: string;
  quantity: string;
  exit_type: ExitType | "";
  assigned_to: string;
  office: Office | "";
}

export type FieldErrors = Record<string, string>;

function checkCommon(form: { asset_id: string; quantity: string; office: string }): FieldErrors {
  const errors: FieldErrors = {};
  if (!form.asset_id) errors.asset_id = "Choose an asset.";
  if (parseQuantity(form.quantity) === null) errors.quantity = "Enter a whole number of units, 1 or more.";
  if (!form.office) errors.office = "Choose an office.";
  return errors;
}

export function checkEntry(form: EntryFields): FieldErrors {
  const errors = checkCommon(form);
  if (!form.supplier.trim()) errors.supplier = "Enter the supplier.";
  if (!/^\d+([.,]\d+)?$/.test(form.unit_cost.trim())) errors.unit_cost = "Enter the cost of one unit, 0 or more.";
  return errors;
}

export function checkExit(form: ExitFields): FieldErrors {
  const errors = checkCommon(form);
  if (!form.exit_type) errors.exit_type = "Choose allocation or consumption.";
  if (form.exit_type === "allocation" && !form.assigned_to.trim()) {
    errors.assigned_to = "Enter who receives the asset.";
  }
  return errors;
}
