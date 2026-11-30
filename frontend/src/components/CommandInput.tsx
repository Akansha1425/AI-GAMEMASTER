import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { CornerDownLeft, Send, Sparkles } from "lucide-react";
import type { GameStatus } from "../types";

interface CommandInputProps {
  onSend: (input: string) => void;
  canAct: boolean;
  status: GameStatus;
  sessionId: string;
  chronologyKey: number;
}

const SUGGESTIONS = ["look", "inventory", "go up", "take the oil lamp", "talk to elin"];

export function CommandInput({ onSend, canAct, status, sessionId, chronologyKey }: CommandInputProps) {
  const [input, setInput] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState<number | null>(null);
  const draftRef = useRef("");

  useEffect(() => {
    setInput("");
    setHistory([]);
    setHistoryIndex(null);
    draftRef.current = "";
  }, [sessionId, chronologyKey]);

  function submitValue(rawValue: string) {
    const value = rawValue.trim();
    if (!value || !canAct) return;
    setHistory((previous) => [...previous, value]);
    setHistoryIndex(null);
    draftRef.current = "";
    setInput("");
    onSend(value);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    submitValue(input);
  }

  function handleChange(value: string) {
    setInput(value);
    // Editing after a recalled command starts a fresh draft and exits history mode.
    draftRef.current = value;
    if (historyIndex !== null) setHistoryIndex(null);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    if (history.length === 0) return;
    event.preventDefault();
    event.currentTarget.focus();

    if (event.key === "ArrowUp") {
      if (historyIndex === null) draftRef.current = input;
      const next = historyIndex === null ? history.length - 1 : Math.max(0, historyIndex - 1);
      setHistoryIndex(next);
      setInput(history[next]);
      return;
    }

    if (historyIndex === null) return;
    const next = historyIndex + 1;
    if (next >= history.length) {
      setHistoryIndex(null);
      setInput(draftRef.current);
    } else {
      setHistoryIndex(next);
      setInput(history[next]);
    }
  }

  return (
    <section className="panel p-4 sm:p-5">
      <form onSubmit={submit} className="flex items-center gap-3">
        <div className="relative flex-1">
          <input
            value={input}
            onChange={(event) => handleChange(event.target.value)}
            onKeyDown={handleKeyDown}
            readOnly={!canAct}
            aria-disabled={!canAct}
            maxLength={500}
            autoComplete="off"
            placeholder={
              status === "playing"
                ? "What do you do? e.g. take the oil lamp and go up"
                : "This story has ended — start a new game"
            }
            aria-label="Your action"
            className="w-full rounded-xl border border-white/10 bg-ink-950/70 px-4 py-3 pr-11 text-sm text-parchment-100 placeholder:text-parchment-500/60 focus:border-gold-500/50 focus:outline-none focus:ring-2 focus:ring-gold-500/20 read-only:cursor-not-allowed read-only:opacity-50"
          />
          <CornerDownLeft
            size={14}
            className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-parchment-500/60"
          />
        </div>
        <button type="submit" className="primary-button" disabled={!canAct || !input.trim()}>
          <Send size={16} /> Send
        </button>
      </form>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="eyebrow mr-1 flex items-center gap-1.5">
          <Sparkles size={12} /> Try
        </span>
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion}
            type="button"
            className="rounded-full border border-white/10 bg-white/[0.02] px-2.5 py-1 text-[11px] text-parchment-500 transition hover:border-gold-500/30 hover:text-parchment-100 disabled:cursor-not-allowed disabled:opacity-40"
            disabled={!canAct}
            onClick={() => submitValue(suggestion)}
          >
            {suggestion}
          </button>
        ))}
        <span className="ml-auto hidden text-[11px] text-parchment-500 sm:block">
          ↑ / ↓ history
        </span>
      </div>
    </section>
  );
}
