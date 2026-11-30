import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DebugPanel } from "./DebugPanel";
import type { DebugPayload } from "../types";

const fullDebug: DebugPayload = {
  mode: "llm",
  model: "qwen3:4b",
  turn: 7,
  input: "look at the gate",
  raw_parser_response: '{"actions":[{"type":"look","args":{"target":"garden_gate"}}]}',
  parsed_actions: [{ type: "look", args: { target: "garden_gate" } }],
  action_results: [
    { type: "look", args: { target: "garden_gate" }, valid: true, reason: null },
    { type: "move", args: { direction: "north" }, valid: false, reason: "No exit that way." },
  ],
  engine_results: [
    { kind: "look", message: "The gate is locked.", details: { door: "door_tower", unlocked: "false" } },
  ],
  parser_latency_s: 0.0123,
  engine_latency_s: 0.0045,
  model_latency_s: 0.6789,
  parser_error: null,
  needs_clarification: false,
  narration: "The gate is locked.",
  ended: false,
};

describe("DebugPanel", () => {
  it("renders nothing when closed and is null-safe when no turn exists", () => {
    const { container, rerender } = render(<DebugPanel debug={fullDebug} open={false} />);
    expect(container).toBeEmptyDOMElement();

    rerender(<DebugPanel debug={null} open />);
    expect(screen.getByText("No turn has been processed yet.")).toBeInTheDocument();
  });

  it("exposes the parser, validation, engine, narration and timing story", () => {
    render(<DebugPanel debug={fullDebug} open />);

    expect(screen.getByText("qwen3:4b")).toBeInTheDocument();
    expect(screen.getByText("7")).toBeInTheDocument();
    expect(screen.getByText("look at the gate")).toBeInTheDocument();
    expect(screen.getByText("parse 0.0123s")).toBeInTheDocument();
    expect(screen.getByText("engine 0.0045s")).toBeInTheDocument();
    expect(screen.getByText("model 0.6789s")).toBeInTheDocument();
    expect(screen.getByText("1 rejected")).toBeInTheDocument();
    expect(screen.getAllByText("No exit that way.").length).toBeGreaterThan(0);
    expect(screen.getByText("The gate is locked.", { selector: "div" })).toBeInTheDocument();
    expect(screen.getByText("door=door_tower, unlocked=false")).toBeInTheDocument();
    expect(screen.getByText(/\{"actions":\[\{"type":"look"/)).toBeInTheDocument();
  });

  it("handles partial legacy payloads without crashing or showing secrets", () => {
    const partial = {
      mode: "mock",
      parsed_actions: [{ type: "inventory", args: {} }],
      parser_latency_s: 0,
      llm_api_key: "super-secret",
    } as DebugPayload & { llm_api_key: string };

    const { container } = render(<DebugPanel debug={partial} open />);
    expect(screen.getAllByText("n/a", { selector: "div" }).length).toBeGreaterThan(0);
    expect(screen.getByText("inventory")).toBeInTheDocument();
    expect(container.textContent).not.toContain("super-secret");
  });
});
