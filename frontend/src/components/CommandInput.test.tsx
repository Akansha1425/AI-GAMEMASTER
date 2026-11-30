import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { CommandInput } from "./CommandInput";

const SESSION_ID = "session-1";

function setup(canAct = true, sessionId = SESSION_ID, chronologyKey = 0) {
  const onSend = vi.fn();
  const view = render(
    <CommandInput
      onSend={onSend}
      canAct={canAct}
      status="playing"
      sessionId={sessionId}
      chronologyKey={chronologyKey}
    />,
  );
  const input = screen.getByRole("textbox", { name: "Your action" }) as HTMLInputElement;
  return { input, onSend, rerender: view.rerender, user: userEvent.setup() };
}

describe("CommandInput history", () => {
  it("submits a command on Enter without adding empty commands", async () => {
    const { input, onSend, user } = setup();

    await user.keyboard("{Enter}");
    expect(onSend).not.toHaveBeenCalled();

    await user.type(input, "look{Enter}");
    expect(onSend).toHaveBeenCalledExactlyOnceWith("look");
    expect(input).toHaveValue("");

    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");
  });

  it("navigates newest to oldest with Arrow Up and back with Arrow Down", async () => {
    const { input, onSend, user } = setup();

    await user.type(input, "first command{Enter}");
    await user.type(input, "second command{Enter}");
    expect(onSend).toHaveBeenCalledTimes(2);

    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("second command");
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("first command");

    await user.keyboard("{ArrowDown}");
    expect(input).toHaveValue("second command");
    await user.keyboard("{ArrowDown}");
    expect(input).toHaveValue("");

    expect(onSend).toHaveBeenCalledTimes(2);
    expect(document.activeElement).toBe(input);
  });

  it("restores the in-progress draft after moving past the newest command", async () => {
    const { input, onSend, user } = setup();

    await user.type(input, "look{Enter}");
    await user.type(input, "a half typed draft");

    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");
    await user.keyboard("{ArrowDown}");
    expect(input).toHaveValue("a half typed draft");

    expect(onSend).toHaveBeenCalledExactlyOnceWith("look");
    expect(onSend).toHaveBeenCalledTimes(1);
    expect(document.activeElement).toBe(input);
  });

  it("does not submit while navigating history", async () => {
    const { input, onSend, user } = setup();

    await user.type(input, "inventory{Enter}");
    await user.keyboard("{ArrowUp}{ArrowDown}{ArrowUp}");

    expect(onSend).toHaveBeenCalledExactlyOnceWith("inventory");
    expect(input).toHaveValue("inventory");
  });

  it("keeps focus and history after a turn temporarily blocks actions", async () => {
    const { input, onSend, rerender, user } = setup();

    await user.type(input, "look{Enter}");
    rerender(
      <CommandInput
        onSend={onSend}
        canAct={false}
        status="playing"
        sessionId={SESSION_ID}
        chronologyKey={0}
      />,
    );
    expect(document.activeElement).toBe(input);

    rerender(
      <CommandInput
        onSend={onSend}
        canAct
        status="playing"
        sessionId={SESSION_ID}
        chronologyKey={0}
      />,
    );
    await user.keyboard("{ArrowUp}");

    expect(input).toHaveValue("look");
    expect(document.activeElement).toBe(input);
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("records commands submitted from suggestion buttons", async () => {
    const { input, onSend, user } = setup();

    await user.click(screen.getByRole("button", { name: "look" }));
    expect(onSend).toHaveBeenCalledExactlyOnceWith("look");
    expect(input).toHaveValue("");

    await user.click(input);
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("clears history when a new game session starts", async () => {
    const { input, onSend, rerender, user } = setup();

    await user.type(input, "look{Enter}");
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");

    rerender(
      <CommandInput
        onSend={onSend}
        canAct
        status="playing"
        sessionId="session-2"
        chronologyKey={0}
      />,
    );
    await user.keyboard("{ArrowUp}");

    expect(input).toHaveValue("");
    expect(onSend).toHaveBeenCalledTimes(1);
  });

  it("clears history when a save is loaded into the same session", async () => {
    const { input, onSend, rerender, user } = setup();

    await user.type(input, "look{Enter}");
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveValue("look");

    rerender(
      <CommandInput
        onSend={onSend}
        canAct
        status="playing"
        sessionId={SESSION_ID}
        chronologyKey={1}
      />,
    );
    await user.keyboard("{ArrowUp}");

    expect(input).toHaveValue("");
    expect(onSend).toHaveBeenCalledTimes(1);
  });
});
