import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiException } from "./api";

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}) {
  // A Response body can only be read once, so build a fresh one per call.
  return vi.fn().mockImplementation(
    () =>
      new Response(status === 204 ? null : JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json", ...headers },
      }),
  );
}

describe("api client", () => {
  afterEach(() => vi.restoreAllMocks());

  it("adds the CSRF header to mutating requests only", async () => {
    const fetchMock = mockFetch(200, { ok: true });
    vi.stubGlobal("fetch", fetchMock);

    await api("/x", { method: "POST", body: JSON.stringify({}) });
    const headers = (fetchMock.mock.calls[0][1] as RequestInit).headers as Headers;
    expect(headers.get("X-Tempo")).toBe("1");

    await api("/x");
    const getHeaders = (fetchMock.mock.calls[1][1] as RequestInit).headers as Headers;
    expect(getHeaders.get("X-Tempo")).toBeNull();
  });

  it("throws ApiException with the error shape and Retry-After", async () => {
    vi.stubGlobal(
      "fetch",
      mockFetch(
        429,
        { error: { code: "rate_limited", message: "slow down", retryable: true } },
        { "Retry-After": "120" },
      ),
    );

    await expect(api("/login", { method: "POST" })).rejects.toMatchObject({
      status: 429,
      retryAfter: 120,
    });
    await expect(api("/login", { method: "POST" })).rejects.toBeInstanceOf(ApiException);
  });
});
