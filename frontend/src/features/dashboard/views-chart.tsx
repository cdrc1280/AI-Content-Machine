import { type KeyboardEvent, type PointerEvent, useState } from "react";
import type { Schemas } from "@/shared/api/client";

const DAY_MS = 86_400_000;
const short = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", timeZone: "UTC" });
const label = (day: string) => short.format(new Date(day));

/** Total views over time. Point at it, or use the arrow keys, to read a day. */
export function ViewsChart({ days }: Readonly<{ days: Schemas["DayViews"][] }>) {
  const [picked, setPicked] = useState<number | null>(null);
  const first = days[0];
  const last = days.at(-1);
  if (!first || !last) return null;

  const start = Date.parse(first.day);
  const span = Math.max(DAY_MS, Date.parse(last.day) - start);
  const top = Math.max(1, ...days.map((d) => d.views));
  const points = days.map((d) => ({ ...d, x: ((Date.parse(d.day) - start) / span) * 100, y: 100 - (d.views / top) * 100 }));
  const line = points.map((p) => `${p.x},${p.y}`).join(" ");
  const shown = picked === null ? undefined : points[picked];

  function point(event: PointerEvent) {
    const box = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * 100;
    setPicked(points.reduce((best, p, i) => (Math.abs(p.x - x) < Math.abs((points[best]?.x ?? 0) - x) ? i : best), 0));
  }
  function step(event: KeyboardEvent) {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!by) return;
    event.preventDefault();
    setPicked(Math.min(points.length - 1, Math.max(0, (picked ?? points.length) + by)));
  }

  return (
    <div className="flex flex-1 flex-col">
      <div
        role="group"
        tabIndex={0}
        aria-label="Total views by day. Use the left and right arrow keys."
        className="relative min-h-28 flex-1 touch-pan-y"
        onPointerMove={point}
        onPointerDown={point}
        onPointerLeave={() => setPicked(null)}
        onKeyDown={step}
        onBlur={() => setPicked(null)}
      >
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible">
          <polygon points={`0,100 ${line} 100,100`} className="fill-accent/10" />
          <line x1="0" x2="100" y1="100" y2="100" className="stroke-line" vectorEffect="non-scaling-stroke" />
          <polyline
            points={line}
            className="stroke-accent fill-none"
            strokeWidth="2"
            strokeLinejoin="round"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        {shown && (
          <>
            <span aria-hidden className="bg-edge absolute inset-y-0 w-px" style={{ left: `${shown.x}%` }} />
            <span
              aria-hidden
              className="bg-accent ring-panel absolute size-2.5 -translate-1/2 rounded-full ring-2"
              style={{ left: `${shown.x}%`, top: `${shown.y}%` }}
            />
            <span
              role="status"
              className={`bg-ink text-canvas rounded-control pointer-events-none absolute top-0 px-2.5 py-1.5 text-sm font-medium whitespace-nowrap tabular-nums ${shown.x > 50 ? "-translate-x-[calc(100%+0.75rem)]" : "translate-x-3"}`}
              style={{ left: `${shown.x}%` }}
            >
              <strong>{shown.views.toLocaleString()}</strong> views, {label(shown.day)}
            </span>
          </>
        )}
      </div>
      <p aria-hidden className="text-soft mt-2 flex justify-between text-xs tabular-nums">
        <span>
          {label(first.day)}: {first.views.toLocaleString()}
        </span>
        <span>{label(last.day)}</span>
      </p>
    </div>
  );
}
