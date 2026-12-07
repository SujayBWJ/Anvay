import { afterEach, describe, expect, it, vi } from "vitest";

describe("live API client", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.resetModules();
  });

  it("unwraps the paginated resource search response", async () => {
    vi.stubEnv("VITE_USE_MOCK", "false");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({ items: [{ id: "r1" }], total: 1, limit: 50, offset: 0 }),
      ),
    );
    vi.resetModules();
    const { api } = await import("./client");
    expect(await api.searchResources({ limit: 50 })).toEqual([{ id: "r1" }]);
  });
});
