/** lib/inventory.ts: stock levels, form checks and requests. */
import { setToken, TOKEN_KEY } from "@/lib/auth";
import {
  LOW_STOCK, assetLabel, checkEntry, checkExit, createEntry, createExit, getAsset, listAssets,
  listCreators, listOrders, overStockWarning, parseQuantity, stockLevel, type AssetSummary,
} from "@/lib/inventory";

const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body }) as Response;
const calls = () => (global.fetch as jest.Mock).mock.calls;

beforeEach(() => {
  window.localStorage.clear();
  setToken("tok");
  global.fetch = jest.fn().mockResolvedValue(reply(200, []));
});

describe("stockLevel", () => {
  test("happy: above the limit is healthy", () => {
    expect(stockLevel({ category: "hardware", current_stock: LOW_STOCK.hardware + 1 })).toBe("healthy");
  });
  test("edge: exactly at the limit is low, and zero is out", () => {
    expect(stockLevel({ category: "office_supplies", current_stock: LOW_STOCK.office_supplies })).toBe("low");
    expect(stockLevel({ category: "peripherals", current_stock: 1 })).toBe("low");
    expect(stockLevel({ category: "hardware", current_stock: 0 })).toBe("out");
  });
});

describe("quantity", () => {
  test("happy: whole numbers above zero", () => expect(parseQuantity(" 12 ")).toBe(12));
  test.each(["", "0", "-1", "1.5", "abc", "1e3"])("failure: %p is not a quantity", (value) => {
    expect(parseQuantity(value)).toBeNull();
  });
  test("warns only when it is over the stock", () => {
    expect(overStockWarning("14", 13)).toBe("Only 13 available. This exit asks for 14.");
    expect(overStockWarning("13", 13)).toBeNull();
    expect(overStockWarning("14", null)).toBeNull(); // stock not loaded yet
  });
});

describe("form checks", () => {
  test("happy: complete forms have no errors", () => {
    expect(checkEntry({ asset_id: "1", quantity: "2", supplier: "TechDistrib", office: "Miami" })).toEqual({});
    expect(checkExit({ asset_id: "1", quantity: "2", exit_type: "consumption", assigned_to: "", office: "Miami" })).toEqual({});
  });
  test("failure: every empty field gets a message", () => {
    expect(Object.keys(checkEntry({ asset_id: "", quantity: "", supplier: " ", office: "" }))).toEqual(["asset_id", "quantity", "office", "supplier"]);
    expect(checkExit({ asset_id: "", quantity: "", exit_type: "", assigned_to: "", office: "" }).exit_type).toBeTruthy();
  });
  test("edge: an allocation needs a person", () => {
    const form = { asset_id: "1", quantity: "1", exit_type: "allocation", assigned_to: " ", office: "Miami" } as const;
    expect(checkExit(form)).toEqual({ assigned_to: "Enter who receives the asset." });
  });
});

describe("requests", () => {
  test("happy: every call sends the token", async () => {
    await Promise.all([
      listAssets(), getAsset(3), listOrders(),
      createEntry({ asset_id: 1, quantity: 1, supplier: "X", office: "Miami" }),
      createExit({ asset_id: 1, quantity: 1, exit_type: "consumption", assigned_to: null, office: "Miami" }),
    ]);
    expect(calls().map(([url]) => new URL(url).pathname)).toEqual([
      "/inventory/products", "/inventory/products/3", "/inventory/orders", "/inventory/orders/inbound", "/inventory/orders/outbound",
    ]);
    for (const [, init] of calls()) expect(init.headers.get("Authorization")).toBe("Bearer tok");
  });

  test("failure: a 400 keeps the API's own message", async () => {
    const detail = "Insufficient stock for asset 'USB-C Hub'. Available: 17, requested: 20.";
    (global.fetch as jest.Mock).mockResolvedValue(reply(400, { detail }));
    await expect(createExit({ asset_id: 4, quantity: 20, exit_type: "consumption", assigned_to: null, office: "Miami" }))
      .rejects.toMatchObject({ status: 400, message: detail });
  });

  test("failure: without a session nothing is sent", async () => {
    window.localStorage.removeItem(TOKEN_KEY);
    await expect(listAssets()).rejects.toMatchObject({ status: 401 });
    expect(global.fetch).not.toHaveBeenCalled();
  });

  test("happy: creators are looked up by uuid", async () => {
    (global.fetch as jest.Mock).mockResolvedValue(reply(200, [{ uuid: "u-1", email: "ana@nexova.dev" }]));
    expect(await listCreators()).toEqual({ "u-1": "ana@nexova.dev" });
  });
});

test("assetLabel tells apart assets with the same name", () => {
  const asset: AssetSummary = { id: 1, name: "Laptop", sku: "NXV-IT-001", category: "hardware", office: "Valencia" };
  expect(assetLabel(asset)).toBe("Laptop — NXV-IT-001 (Valencia)");
});
