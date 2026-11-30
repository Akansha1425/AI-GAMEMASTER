import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, makeSessionId } from "../api";
import type { StateView, TurnResponse, WorldMetadata } from "../types";
import { useGame } from "./useGame";

vi.mock("../api", () => ({
  api: {
    world: vi.fn(),
    health: vi.fn(),
    session: vi.fn(),
    newGame: vi.fn(),
    turn: vi.fn(),
    save: vi.fn(),
    load: vi.fn(),
  },
  makeSessionId: vi.fn(),
}));

const world: WorldMetadata = {
  title: "THE LOST BEACON",
  tagline: "Find the light.",
  mode: "mock",
  max_health: 10,
  inventory_capacity: 5,
  rooms: { cellar: { name: "Cellar", description: "A damp cellar." } },
  items: {},
};

function stateView(overrides: Partial<StateView> = {}): StateView {
  return {
    room: "cellar",
    inventory: [],
    health: 10,
    coins: 5,
    flags: {},
    status: "playing",
    ...overrides,
  };
}

function turnResponse(overrides: Partial<TurnResponse> = {}): TurnResponse {
  return {
    narration: "You look around.",
    actions: [],
    needs_clarification: false,
    state: stateView(),
    debug: { mode: "mock", turn: 1 },
    ...overrides,
  };
}

async function initializedHook() {
  const view = renderHook(() => useGame());
  await waitFor(() => expect(view.result.current.busy).toBe(false));
  return view;
}

beforeEach(() => {
  window.localStorage.clear();
  vi.clearAllMocks();
  vi.mocked(makeSessionId).mockReturnValue("session-one");
  vi.mocked(api.world).mockResolvedValue(world);
  vi.mocked(api.session).mockResolvedValue({ exists: false, state: null });
  vi.mocked(api.newGame).mockResolvedValue({ state: stateView() });
  vi.mocked(api.save).mockResolvedValue({ ok: true, slot: "auto" });
  vi.mocked(api.load).mockResolvedValue({ state: stateView({ room: "cellar" }) });
  vi.mocked(api.turn).mockResolvedValue(turnResponse());
});

describe("useGame", () => {
  it("keeps the current session and chronology intact when New Game fails", async () => {
    vi.mocked(makeSessionId)
      .mockReturnValueOnce("session-one")
      .mockReturnValueOnce("session-two");
    vi.mocked(api.newGame)
      .mockResolvedValueOnce({ state: stateView() })
      .mockRejectedValueOnce(new Error("database offline"));

    const { result } = await initializedHook();
    await act(async () => {
      await result.current.startNew();
    });

    expect(api.newGame).toHaveBeenNthCalledWith(2, "session-two");
    expect(result.current.sessionId).toBe("session-one");
    expect(result.current.state).toEqual(stateView());
    expect(result.current.chronologyKey).toBe(0);
    expect(result.current.error).toBe("database offline");
    expect(result.current.log.some((entry) => entry.text === "database offline")).toBe(true);
    expect(result.current.log.filter((entry) => entry.text === "A new story begins.")).toHaveLength(1);
  });

  it("resets chronology and command history when a save is loaded", async () => {
    vi.mocked(api.load).mockResolvedValue({
      state: stateView({ room: "cellar", coins: 9, flags: { lens_found: true } }),
    });

    const { result } = await initializedHook();
    await act(async () => {
      await result.current.loadManual();
    });

    expect(result.current.state?.coins).toBe(9);
    expect(result.current.chronologyKey).toBe(1);
    expect(result.current.debug).toBeNull();
    expect(result.current.log.map((entry) => entry.text)).not.toContain("A new story begins.");
    expect(result.current.log[0]).toMatchObject({ kind: "system", text: "Manual save restored." });
  });

  it("labels clarifications and rejections and applies authoritative state after rejection", async () => {
    const { result } = await initializedHook();

    vi.mocked(api.turn).mockResolvedValueOnce(
      turnResponse({ narration: "Which object do you mean?", needs_clarification: true }),
    );
    await act(async () => {
      await result.current.send("look at it");
    });
    expect(result.current.log.some((entry) => entry.kind === "clarification")).toBe(true);

    vi.mocked(api.turn).mockResolvedValueOnce(
      turnResponse({
        narration: "Elin will not sell that key.",
        actions: [
          {
            type: "trade",
            args: { side: "buy", item: "tower_key" },
            valid: false,
            reason: "Not for sale.",
          },
        ],
        state: stateView({ coins: 4 }),
      }),
    );
    await act(async () => {
      await result.current.send("buy the tower key");
    });

    expect(result.current.state?.coins).toBe(4);
    expect(result.current.log.some((entry) => entry.kind === "rejection" && entry.text.includes("Not for sale."))).toBe(true);
  });
});
