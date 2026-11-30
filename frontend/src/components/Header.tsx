import { BookOpen, Cpu, FolderOpen, RotateCcw, Save, Sparkles } from "lucide-react";
import type { GameStatus } from "../types";

interface HeaderProps {
  title: string;
  tagline: string;
  mode: "mock" | "llm";
  status: GameStatus;
  busy: boolean;
  onNew: () => void;
  onSave: () => void;
  onLoad: () => void;
}

const statusStyles: Record<GameStatus, string> = {
  playing: "border-moss/40 bg-moss/10 text-moss",
  won: "border-gold-500/50 bg-gold-500/10 text-gold-300",
  lost: "border-ember/50 bg-ember/10 text-ember",
};

export function Header({
  title,
  tagline,
  mode,
  status,
  busy,
  onNew,
  onSave,
  onLoad,
}: HeaderProps) {
  return (
    <header className="panel flex flex-col gap-4 p-5 sm:p-6 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex items-start gap-4">
        <div className="rounded-xl border border-gold-500/30 bg-gold-500/10 p-2.5 text-gold-300">
          <Sparkles size={22} strokeWidth={1.6} />
        </div>
        <div>
          <div className="eyebrow mb-1.5">AI Game Master</div>
          <h1 className="font-display text-2xl font-semibold tracking-wide text-parchment-100 sm:text-3xl">
            {title}
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm leading-relaxed text-parchment-500">{tagline}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`rounded-full border px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider ${statusStyles[status]}`}
        >
          {status}
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-parchment-500">
          {mode === "llm" ? <Cpu size={13} /> : <BookOpen size={13} />}
          {mode === "llm" ? "local llm" : "mock mode"}
        </span>
        <span className="mx-1 hidden h-6 w-px bg-white/10 sm:block" />
        <button type="button" className="quiet-button" onClick={onSave} disabled={busy}>
          <Save size={14} /> Save
        </button>
        <button type="button" className="quiet-button" onClick={onLoad} disabled={busy}>
          <FolderOpen size={14} /> Load
        </button>
        <button type="button" className="quiet-button" onClick={onNew} disabled={busy}>
          <RotateCcw size={14} /> New game
        </button>
      </div>
    </header>
  );
}
