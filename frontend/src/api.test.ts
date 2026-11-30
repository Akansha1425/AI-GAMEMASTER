import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "./api";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api error details", () => {
  it("turns FastAPI validation objects into readable field messages", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          detail: [
            {
              type: "string_too_short",
              loc: ["body", "session_id"],
              msg: "String should have at least 1 character",
              input: "",
            },
          ],
        },
        422,
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.newGame("")).rejects.toThrow(
      "body.session_id: String should have at least 1 character",
    );
  });

  it("surfaces FastAPI field validation errors instead of the generic message", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          detail: "Invalid request",
          fields: [{ location: ["body", "input"], message: "String should have at most 500 characters" }],
        },
        400,
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.turn("session-1", "x".repeat(501))).rejects.toThrow(
      "Invalid request: body.input: String should have at most 500 characters",
    );
  });

  it("keeps plain string details and status fallbacks", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ detail: "No save in slot 'manual'" }, 404))
      .mockResolvedValueOnce({ ok: false, status: 503, json: async () => ({}) } as Response);
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.load("session-1", "manual")).rejects.toThrow("No save in slot 'manual'");
    await expect(api.world()).rejects.toThrow("Request failed (503)");
  });
});
