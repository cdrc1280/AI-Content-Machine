import type { ReactNode } from "react";
import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

type Props = Readonly<{ schedule: Schemas["Schedule"]; settings: Schemas["AppSettings"] }>;

/** The next post, laid out like a film slate: ruled fields with a small label and a large value. */
export function SlateTile({ schedule, settings }: Props) {
  const next = schedule.next_slot;
  // Slots are set in the schedule's own timezone, so the next one is shown in it too.
  const part = (options: Intl.DateTimeFormatOptions) =>
    next ? new Intl.DateTimeFormat(undefined, { timeZone: settings.timezone, ...options }).format(new Date(next)) : "";

  return (
    <section
      style={{ gridArea: "plan" }}
      className="bg-slate text-on-slate divide-slate-soft/30 rounded-panel flex flex-col divide-y overflow-hidden"
    >
      <div className="divide-slate-soft/30 grid flex-1 grid-cols-[minmax(0,1fr)_auto_auto] divide-x">
        <Cell label={next ? `Next post, ${part({ weekday: "long" })}` : "Next post"}>
          {next ? part({ hour: "2-digit", minute: "2-digit", hourCycle: "h23" }) : settings.schedule_enabled ? "No times set" : "Schedule is off"}
        </Cell>
        <Cell label="Waiting">{schedule.waiting}</Cell>
        <Cell label="A week">{schedule.slots.length}</Cell>
      </div>
      <ul aria-label="Weekly post times" className="divide-slate-soft/30 grid grid-cols-7 divide-x">
        {DAYS.map((day, weekday) => {
          const times = schedule.slots.filter((s) => s.weekday === weekday).map((s) => s.time);
          return (
            <li key={day} className="min-h-14 px-1 py-2 text-center text-xs">
              <span className="text-slate-soft block">{day}</span>
              {times.slice(0, 2).map((time) => (
                <span key={time} className="block font-semibold tabular-nums">
                  {time}
                </span>
              ))}
              {times.length > 2 && <span className="text-slate-soft block">+{times.length - 2}</span>}
            </li>
          );
        })}
      </ul>
      <Link to="/schedule" className="px-4 py-2.5 text-sm font-semibold -outline-offset-4 hover:underline md:px-5">
        {schedule.slots.length === 0 ? "Set post times" : "Change the schedule"}
      </Link>
    </section>
  );
}

const Cell = ({ label, children }: Readonly<{ label: string; children: ReactNode }>) => (
  <div className="flex flex-col justify-between gap-3 px-4 py-4 md:px-5">
    <span className="text-slate-soft text-sm">{label}</span>
    <strong className="text-2xl leading-none font-bold tracking-tight sm:text-3xl">{children}</strong>
  </div>
);
