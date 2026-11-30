import { Coins, Heart, KeyRound, MapPin, Package } from "lucide-react";
import type { StateView, WorldMetadata } from "../types";

interface StatusPanelProps {
  state: StateView | null;
  world: WorldMetadata | null;
  sessionId: string;
}

export function StatusPanel({ state, world, sessionId }: StatusPanelProps) {
  const room = state ? world?.rooms[state.room] : undefined;
  const activeFlags = state ? Object.entries(state.flags).filter(([, value]) => value) : [];
  const healthPercent = state ? Math.max(0, Math.min(100, state.health * 10)) : 0;

  return (
    <aside className="panel flex flex-col gap-5 p-5">
      <section>
        <div className="eyebrow mb-2 flex items-center gap-2">
          <MapPin size={13} /> Current location
        </div>
        <h2 className="font-display text-xl text-parchment-100">
          {room?.name ?? state?.room?.replaceAll("_", " ") ?? "Unknown"}
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-parchment-500">
          {room?.description ?? "The world is loading…"}
        </p>
      </section>

      <div className="h-px bg-white/10" />

      <section className="grid grid-cols-2 gap-3">
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
          <div className="eyebrow mb-2 flex items-center gap-1.5">
            <Heart size={12} /> Health
          </div>
          <div className="font-display text-2xl text-parchment-100">
            {state?.health ?? "–"}
            <span className="text-sm text-parchment-500"> / 10</span>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-ember to-gold-300 transition-all duration-500"
              style={{ width: `${healthPercent}%` }}
            />
          </div>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
          <div className="eyebrow mb-2 flex items-center gap-1.5">
            <Coins size={12} /> Coins
          </div>
          <div className="font-display text-2xl text-gold-300">{state?.coins ?? "–"}</div>
          <p className="mt-2 text-[11px] text-parchment-500">Elin takes no discounts.</p>
        </div>
      </section>

      <section>
        <div className="eyebrow mb-2 flex items-center justify-between">
          <span className="flex items-center gap-2">
            <Package size={13} /> Inventory
          </span>
          <span className="text-parchment-300">{state?.inventory.length ?? 0} / 5</span>
        </div>
        {state && state.inventory.length > 0 ? (
          <ul className="space-y-1.5">
            {state.inventory.map((itemId) => (
              <li
                key={itemId}
                className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-sm text-parchment-100"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-gold-500" />
                {world?.items[itemId] ?? itemId.replaceAll("_", " ")}
              </li>
            ))}
          </ul>
        ) : (
          <p className="rounded-lg border border-dashed border-white/10 px-3 py-4 text-center text-xs text-parchment-500">
            Your pack is empty.
          </p>
        )}
      </section>

      <section>
        <div className="eyebrow mb-2 flex items-center gap-2">
          <KeyRound size={13} /> Story flags
        </div>
        {activeFlags.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {activeFlags.map(([flag]) => (
              <span
                key={flag}
                className="rounded-md border border-gold-500/25 bg-gold-500/[0.07] px-2 py-1 text-[11px] text-gold-300"
              >
                {flag.replaceAll("_", " ")}
              </span>
            ))}
          </div>
        ) : (
          <p className="text-xs text-parchment-500">No discoveries yet.</p>
        )}
      </section>

      <div className="mt-auto border-t border-white/10 pt-4">
        <div className="eyebrow mb-1">Session</div>
        <p className="truncate font-mono text-[11px] text-parchment-500" title={sessionId}>
          {sessionId}
        </p>
      </div>
    </aside>
  );
}
