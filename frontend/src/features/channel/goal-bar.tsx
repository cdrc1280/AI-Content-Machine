import type { Schemas } from "@/shared/api/client";

export function GoalBar({ goal }: Readonly<{ goal: Schemas["Goal"] }>) {
  const share = goal.now === null ? 0 : Math.min(100, (goal.now / goal.needed) * 100);
  return (
    <div>
      <p className="flex flex-wrap justify-between gap-x-3 text-sm">
        <span>{goal.label}</span>
        <span className="tabular-nums">
          {goal.now === null ? "not known" : goal.now.toLocaleString()} / {goal.needed.toLocaleString()}
        </span>
      </p>
      <div
        role="progressbar"
        aria-label={goal.label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(share)}
        className="bg-well mt-1 h-2 rounded-[2px]"
      >
        <div className="bg-accent h-full rounded-[2px]" style={{ width: `${share}%` }} />
      </div>
    </div>
  );
}
