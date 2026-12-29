/**
 * lib/auth.ts: the frontend half of the login contract.
 * Token storage, safe redirects, password rules and how API errors become messages.
 */
import {
  ApiError,
  TOKEN_KEY,
  authJson,
  clearToken,
  getToken,
  login,
  onAuthChange,
  passwordProblem,
  register,
  safeNext,
  setToken,
} from "@/lib/auth";

function answer(status: number, body: unknown): Response {
  return {
    ok: status < 400,
    status,
    json: async () => {
      if (body === undefined) throw new Error("not JSON");
      return body;
    },
  } as Response;
}

beforeEach(() => {
  window.localStorage.clear();
  global.fetch = jest.fn();
});

describe("token storage", () => {
  test("happy: a stored token can be read back", () => {
    setToken("abc.def.ghi");
    expect(getToken()).toBe("abc.def.ghi");
    expect(window.localStorage.getItem(TOKEN_KEY)).toBe("abc.def.ghi");
  });

  test("happy: clearing removes it and tells the app", () => {
    const listener = jest.fn();
    window.addEventListener("nexova-auth-change", listener);
    setToken("abc");
    clearToken();
    expect(getToken()).toBeNull();
    expect(listener).toHaveBeenCalledTimes(2);
  });

  test("failure: blocked storage reads as no token instead of crashing", () => {
    const spy = jest.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("SecurityError");
    });
    expect(getToken()).toBeNull();
    spy.mockRestore();
  });
});

describe("safeNext (where to go after login)", () => {
  test("happy: an internal page is kept", () => {
    expect(safeNext("/suppliers?country=Spain")).toBe("/suppliers?country=Spain");
  });

  test("edge: empty, missing or auth pages go to the dashboard", () => {
    expect(safeNext(null)).toBe("/");
    expect(safeNext("")).toBe("/");
    expect(safeNext("/login?next=/x")).toBe("/");
    expect(safeNext("/register")).toBe("/");
  });

  test("failure: other sites are never a redirect target", () => {
    expect(safeNext("https://evil.example")).toBe("/");
    expect(safeNext("//evil.example/path")).toBe("/");
  });
});

describe("passwordProblem (same rules as the API)", () => {
  test("happy: 8 to 72 characters is fine", () => {
    expect(passwordProblem("correct-horse-1")).toBeUndefined();
    expect(passwordProblem("x".repeat(72))).toBeUndefined();
  });

  test("edge: spaces count as characters and are allowed", () => {
    expect(passwordProblem("  spaced  ")).toBeUndefined();
  });

  test("failure: too short or too long is explained", () => {
    expect(passwordProblem("short")).toMatch(/at least 8/);
    expect(passwordProblem("x".repeat(73))).toMatch(/72/);
  });

  test("failure: 40 accented letters are 80 bytes, too long for bcrypt", () => {
    expect(passwordProblem("ñ".repeat(40))).toMatch(/accented/);
  });
});

describe("authJson (turning API answers into results or errors)", () => {
  test("happy: sends the token and returns the JSON body", async () => {
    setToken("tok");
    (global.fetch as jest.Mock).mockResolvedValue(answer(200, { id: 1 }));
    await expect(authJson("/auth/me")).resolves.toEqual({ id: 1 });
    const headers = (global.fetch as jest.Mock).mock.calls[0][1].headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer tok");
  });

  test("edge: field errors from FastAPI (422) become per-field messages", async () => {
    setToken("tok");
    (global.fetch as jest.Mock).mockResolvedValue(answer(422, {
      detail: [{ loc: ["body", "email"], msg: "value is not a valid email address" }],
    }));
    const err = (await authJson("/users").catch((e) => e)) as ApiError;
    expect(err.status).toBe(422);
    expect(err.fields.email).toMatch(/valid email/);
  });

  test("edge: the incident manager's 400 shape becomes per-field messages", async () => {
    setToken("tok");
    (global.fetch as jest.Mock).mockResolvedValue(answer(400, {
      detail: { message: "Please check the highlighted fields.", errors: [{ field: "branch", message: "Branch is required." }] },
    }));
    const err = (await authJson("/api/incidents").catch((e) => e)) as ApiError;
    expect(err.message).toBe("Please check the highlighted fields.");
    expect(err.fields).toEqual({ branch: "Branch is required." });
  });

  test("failure: a non-JSON server error still gives a readable message", async () => {
    setToken("tok");
    (global.fetch as jest.Mock).mockResolvedValue(answer(502, undefined));
    await expect(authJson("/x")).rejects.toThrow("The server answered 502.");
  });

  test("failure: an unreachable API is explained, not a raw TypeError", async () => {
    setToken("tok");
    (global.fetch as jest.Mock).mockRejectedValue(new TypeError("Failed to fetch"));
    const err = (await authJson("/x").catch((e) => e)) as ApiError;
    expect(err.status).toBe(0);
    expect(err.message).toMatch(/Could not reach the API/);
  });

  test("failure: a 401 ends the session", async () => {
    window.history.pushState({}, "", "/login"); // already on /login: no page change needed in the test browser
    setToken("expired");
    (global.fetch as jest.Mock).mockResolvedValue(answer(401, { detail: "expired" }));
    await expect(authJson("/auth/me")).rejects.toThrow(/session has expired/);
    expect(getToken()).toBeNull();
  });
});

describe("onAuthChange (keeps every tab in sync)", () => {
  test("happy: hears a login in this tab and a logout in another tab", () => {
    const listener = jest.fn();
    const stop = onAuthChange(listener);
    setToken("a");
    window.dispatchEvent(new StorageEvent("storage", { key: TOKEN_KEY }));
    expect(listener).toHaveBeenCalledTimes(2);
    stop();
    setToken("b");
    expect(listener).toHaveBeenCalledTimes(2); // unsubscribed
  });

  test("edge: changes to other storage keys are ignored", () => {
    const listener = jest.fn();
    const stop = onAuthChange(listener);
    window.dispatchEvent(new StorageEvent("storage", { key: "something-else" }));
    expect(listener).not.toHaveBeenCalled();
    stop();
  });
});

describe("login and register", () => {
  test("happy: a successful login stores the token", async () => {
    (global.fetch as jest.Mock).mockResolvedValue(answer(200, { access_token: "new-token" }));
    await login("ana@nexova.dev", "correct-horse-1");
    expect(getToken()).toBe("new-token");
  });

  test("failure: a refused login stores nothing", async () => {
    (global.fetch as jest.Mock).mockResolvedValue(answer(401, { detail: "Incorrect email or password." }));
    await expect(login("ana@nexova.dev", "wrong")).rejects.toThrow("Incorrect email or password.");
    expect(getToken()).toBeNull();
  });

  test("edge: register sends blank profile fields as null and keeps the password as typed", async () => {
    (global.fetch as jest.Mock)
      .mockResolvedValueOnce(answer(201, { id: 1 }))
      .mockResolvedValueOnce(answer(200, { access_token: "t" }));
    await register({ email: " ana@nexova.dev ", password: "  spaced pass ", name: "  ", phone: "", address: "Miami" });
    const sent = JSON.parse((global.fetch as jest.Mock).mock.calls[0][1].body);
    expect(sent).toEqual({ email: "ana@nexova.dev", password: "  spaced pass ", name: null, phone: null, address: "Miami" });
    expect(getToken()).toBe("t");
  });

  test("failure: a taken email is shown next to the email field", async () => {
    (global.fetch as jest.Mock).mockResolvedValue(answer(409, { detail: "An account with this email already exists." }));
    const err = (await register({ email: "a@nexova.dev", password: "pw-123456", name: "", phone: "", address: "" })
      .catch((e) => e)) as ApiError;
    expect(err.fields.email).toMatch(/already exists/);
  });
});
