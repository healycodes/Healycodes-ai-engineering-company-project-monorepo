/**
 * Client for the inventory API (services/api /inventory). Every call goes through
 * authJson(), which adds the token, handles 401 and turns API errors into messages.
 *
 * Names follow services/api/inventory/nexova-BRIEFING.md: an Asset, an AssetEntry
 * (a delivery received) and an AssetExit (an allocation or a consumption).
 */
import { API_URL, authJson } from "./auth";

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
}

export interface Asset extends AssetSummary {
  current_stock: number;
}

export interface NewAssetEntry {
  asset_id: number;
  quantity: number;
  supplier: string;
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

export const createEntry = (body: NewAssetEntry) => post<{ id: number }>("/inventory/orders/inbound", body);

export const createExit = (body: NewAssetExit) => post<{ id: number }>("/inventory/orders/outbound", body);

export const listOrders = () => authJson<Order[]>("/inventory/orders", {}, INVENTORY_API_URL);

/** Email of each user by uuid, so the history can say who created an order. */
export async function listCreators(): Promise<Record<string, string>> {
  const users = await authJson<{ uuid: string; email: string }[]>("/users");
  return Object.fromEntries(users.map((user) => [user.uuid, user.email]));
}

/* ------------------------------------------------------------------ rules */

/**
 * Stock levels. At or below the number, an asset counts as "low":
 *
 * - Hardware and peripherals: 5. They are handed out one by one, and 5 covers a
 *   small group of new employees while a new order arrives.
 * - Office supplies: 20. They are used every day, several at a time.
 * - Training materials: 10. One workshop needs about that many.
 *
 * Zero is always "out". These are starting values: change them here.
 */
export const LOW_STOCK: Record<Category, number> = {
  hardware: 5,
  peripherals: 5,
  office_supplies: 20,
  training_materials: 10,
};

export type StockLevel = "healthy" | "low" | "out";

export function stockLevel(asset: Pick<Asset, "category" | "current_stock">): StockLevel {
  if (asset.current_stock <= 0) return "out";
  return asset.current_stock <= LOW_STOCK[asset.category] ? "low" : "healthy";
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
