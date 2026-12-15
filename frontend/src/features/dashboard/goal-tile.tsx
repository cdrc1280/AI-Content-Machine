import { GoalBar } from "@/features/channel/goal-bar";
import type { Schemas } from "@/shared/api/client";
import { Tile } from "./tile";

/** The nearest way to earn that the channel has not reached yet. */
export function GoalTile({ channel }: Readonly<{ channel: Schemas["Channel"] }>) {
  const program = channel.programs.find((p) => !p.reached && p.goals.length > 0);
  if (!program) return null;
  return (
    <Tile place="goal" title="Next earning goal" more={{ to: "/channel", label: "All goals" }}>
      <p className="mb-4 text-lg leading-snug font-bold">{program.name}</p>
      <div className="grid gap-3.5">
        {program.goals.map((goal) => (
          <GoalBar key={goal.label} goal={goal} />
        ))}
        {program.either.length > 0 && <p className="text-soft text-sm">and one of these:</p>}
        {program.either.map((goal) => (
          <GoalBar key={goal.label} goal={goal} />
        ))}
      </div>
    </Tile>
  );
}
