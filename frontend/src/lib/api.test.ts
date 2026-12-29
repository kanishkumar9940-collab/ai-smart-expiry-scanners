import { afterEach, describe, expect, it, vi } from "vitest";

import {
  buildApiUrl,
  login,
  resolveApiBase,
  setCsrfToken,
} from "./api";

describe("API base URL configuration", () => {
  afterEach(() => {
    setCsrfToken(null);
    vi.unstubAllGlobals();
  });

  it("uses the local proxy by default", () => {
    expect(resolveApiBase(undefined, false)).toBe("/api/v1");
    expect(resolveApiBase("/api/v1/", false)).toBe("/api/v1");
  });

  it("normalizes absolute production API URLs", () => {
    expect(resolveApiBase("https://api.example.com", true)).toBe(
      "https://api.example.com/api/v1",
    );
    expect(resolveApiBase("https://api.example.com/api/v1/", true)).toBe(
      "https://api.example.com/api/v1",
    );
  });

  it("rejects insecure and malformed production configuration", () => {
    expect(() => resolveApiBase("http://api.example.com", true)).toThrow(
      "VITE_API_URL must use HTTPS",
    );
    expect(() => resolveApiBase("api.example.com", true)).toThrow(
      "VITE_API_URL must be",
    );
  });

  it("preserves local development paths", () => {
    expect(resolveApiBase("/api", false)).toBe("/api");
  });

  it("joins API routes without duplicate slashes", () => {
    expect(buildApiUrl("/auth/session")).toMatch(/\/api\/v1\/auth\/session$/);
    expect(
      buildApiUrl(
        "/auth/session",
        resolveApiBase("https://api.example.com", true),
      ),
    ).toBe("https://api.example.com/api/v1/auth/session");
  });

  it("preserves credentials and adds CSRF to mutations", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          user: { id: "user-id", email: "person@example.com" },
          csrf_token: "csrf-token",
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("csrf-token");

    await login("person@example.com", "password123");

    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(fetchMock.mock.calls[0][0]).toMatch(/\/api\/v1\/auth\/login$/);
    expect(options.credentials).toBe("include");
    expect(new Headers(options.headers).get("X-CSRF-Token")).toBe("csrf-token");
  });
});
