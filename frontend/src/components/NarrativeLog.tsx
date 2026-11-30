import { useEffect, useRef } from "react";
import { AlertTriangle, Info, Loader2, ScrollText, User } from "lucide-react";
import type { LogEntry, LogKind } from "../types";

interface NarrativeLogProps {
  log: LogEntry[];
  busy: boolean;
}

const kindStyles: Record<LogKind, { wrapper: string; label: string; icon: typeof Info }> = {
  player: {
    wrapper: "border-gold-500/25 bg-gold-500/[0.06]",
    label: "text-gold-300",
    icon: User,
  },
  narrator: {
    wrapper: "border-white/10 bg-white/[0.025]",
    label: "text-parchment-300",
    icon: ScrollText,
  },
  system: {
    wrapper: "border-moss/20 bg-moss/[0.05]",
    label: "text-moss",
    icon: Info,
  },
  error: {
    wrapper: "border-ember/40 bg-ember/[0.08]",
    label: "text-ember",
    icon: AlertTriangle,
  },
  clarification: {
    wrapper: "border-gold-500/30 bg-gold-500/[0.05]",
    label: "text-gold-300",
    icon: Info,
  },
  rejection: {
    wrapper: "border-ember/30 bg-ember/[0.05]",
    label: "text-ember",
    icon: AlertTriangle,
  },
};

export function NarrativeLog({ log, busy }: NarrativeLogProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [log]);

  return (
    <section className="panel flex min-h-0 flex-1 flex-col overflow-hidden" aria-live="polite">
      <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
        <div className="eyebrow flex items-center gap-2">
          <ScrollText size={13} /> Chronicle
        </div>
        <span className="text-[11px] text-parchment-500">{log.length} entries</span>
      </div>

      <div className="scroll-fine flex-1 space-y-3 overflow-y-auto p-4 sm:p-5">
        {log.length === 0 && (
          <div className="flex h-full items-center justify-center text-sm text-parchment-500">
            Opening the chronicle…
          </div>
        )}
        {log.map((entry) => {
          const style = kindStyles[entry.kind];
          const Icon = style.icon;
          return (
            <article
              key={entry.id}
              className={`fade-in rounded-xl border px-4 py-3 ${style.wrapper}`}
            >
              <div className={`mb-1.5 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.18em] ${style.label}`}>
                <Icon size={12} />
                {entry.label ?? entry.kind}
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed text-parchment-100">
                {entry.text}
              </p>
            </article>
          );
        })}
        {busy && (
          <div className="flex items-center gap-2 px-1 py-2 text-xs text-parchment-500">
            <Loader2 size={13} className="animate-spin" /> The game master is considering your words…
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </section>
  );
}
