import type { Schemas } from "@/shared/api/client";
import { Section } from "@/shared/components/page";
import { formatCount } from "@/shared/lib/format";

type Stage = Schemas["Stage"];

const NAMES: Record<Stage["name"], string> = {
  research: "Research",
  script: "Script",
  fact_check: "Fact-check",
  edit: "Editor",
  scenes: "Shot list",
  metadata: "Post text",
  render: "Voice, pictures, render",
};

const LOOK: Record<Schemas["StageStatus"], { label: string; tone: string }> = {
  waiting: { label: "Waiting", tone: "text-soft" },
  running: { label: "Running", tone: "text-accent" },
  done: { label: "Done", tone: "text-live" },
  skipped: { label: "Skipped", tone: "text-soft" },
  stopped: { label: "Needs you", tone: "text-caution" },
  failed: { label: "Failed", tone: "text-danger" },
};

/** Every stage with what it used. A retry starts at the first one that is not done. */
export const Stages = ({ video }: Readonly<{ video: Schemas["VideoDetail"] }>) => (
  <Section title="Stages">
    <ol className="divide-y">
      {video.stages.map((stage) => (
        <li key={stage.name} className="py-2.5 first:pt-0">
          <p className="flex flex-wrap items-baseline justify-between gap-x-3">
            <span className="font-semibold">{NAMES[stage.name]}</span>
            <span className={`text-sm font-semibold ${LOOK[stage.status].tone}`}>{LOOK[stage.status].label}</span>
          </p>
          {stage.tokens > 0 && <p className="text-soft text-sm tabular-nums">{formatCount(stage.tokens)} tokens</p>}
          {stage.note && <p className={`text-sm break-words ${stage.problem ? "text-caution" : "text-soft"}`}>{stage.note}</p>}
        </li>
      ))}
    </ol>
    <p className="text-soft mt-1 border-t pt-3 text-sm tabular-nums">
      {formatCount(video.cost.tokens)} of {formatCount(video.cost.token_budget)} writing tokens used
    </p>
  </Section>
);
