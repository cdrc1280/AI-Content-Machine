import { Link } from "react-router";
import { targetName } from "@/features/videos/status";
import type { Schemas } from "@/shared/api/client";
import { Out } from "@/shared/components/out";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SectionSkeleton } from "@/shared/components/section-skeleton";
import { formatCount, formatDateTime, formatUsd } from "@/shared/lib/format";
import { useChannel, useCosts } from "./api";
import { GoalBar } from "./goal-bar";
import { ROLES } from "./roles";

export function ChannelPage() {
  const channel = useChannel();
  const costs = useCosts();
  return (
    <Page
      title="Channel"
      intro={
        channel.data?.updated_at
          ? `Read from the platforms ${formatDateTime(channel.data.updated_at)}.`
          : "Numbers show up a few hours after your first post."
      }
    >
      <div className="grid gap-5">
        <QueryState query={channel} remember="channel-page-channel" skeleton={<SectionSkeleton rows={3} />}>
          {(data) => <Numbers channel={data} />}
        </QueryState>
        <QueryState query={costs} remember="channel-page-costs" skeleton={<SectionSkeleton rows={3} />}>
          {(data) => <Costs costs={data} />}
        </QueryState>
      </div>
    </Page>
  );
}

function Numbers({ channel }: Readonly<{ channel: Schemas["Channel"] }>) {
  return (
    <div className="grid gap-5">
      {channel.problems.map((problem) => (
        <p key={problem} role="alert" className="bg-caution/12 border-caution/40 rounded-panel border p-4">
          {problem}
        </p>
      ))}
      <Section title="On the way to earning" intro="The platforms' published numbers. They also review every channel by hand.">
        <ul className="grid gap-x-10 gap-y-7 md:grid-cols-2">
          {channel.programs.map((program) => (
            <li key={program.name}>
              <h3 className="font-bold">
                {program.name}
                {program.reached && <span className="text-live"> reached</span>}
              </h3>
              <div className="mt-3 grid gap-3">
                {program.goals.map((goal) => (
                  <GoalBar key={goal.label} goal={goal} />
                ))}
                {program.either.length > 0 && <p className="text-soft text-sm">and one of these:</p>}
                {program.either.map((goal) => (
                  <GoalBar key={goal.label} goal={goal} />
                ))}
              </div>
              <p className="text-soft mt-3 text-sm">{program.note}</p>
            </li>
          ))}
        </ul>
      </Section>
      <Section
        title={`${channel.total_views.toLocaleString()} views`}
        intro="YouTube and Facebook. TikTok gives this app no view counts."
      >
        {channel.top.length === 0 ? (
          <p className="text-soft">No numbers yet.</p>
        ) : (
          <ol className="divide-y">
            {channel.top.map((post) => (
              <li
                key={`${post.video_id}-${post.target}`}
                className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3 first:pt-0"
              >
                <span className="min-w-0">
                  <Link to={`/videos/${post.video_id}`} className="font-semibold hover:underline">
                    {post.title}
                  </Link>{" "}
                  <span className="text-sm">
                    {post.url ? <Out href={post.url}>{targetName(post.target)}</Out> : targetName(post.target)}
                  </span>
                </span>
                <span className="text-soft text-sm tabular-nums">
                  <strong className="text-ink">{post.views.toLocaleString()}</strong> views
                  {post.likes !== null && `, ${post.likes.toLocaleString()} likes`}
                </span>
              </li>
            ))}
          </ol>
        )}
      </Section>
    </div>
  );
}

function Costs({ costs }: Readonly<{ costs: Schemas["Costs"] }>) {
  return (
    <Section
      title="What it takes"
      intro="Tokens come out of your Claude subscription. Charged is money on top of it, and should always be zero."
    >
      <div className="grid gap-x-10 gap-y-6 xl:grid-cols-3">
        <CostTable title="By month" lines={costs.months} />
        <CostTable title="By series" lines={costs.series} />
        <CostTable title="By role" lines={costs.roles} names={ROLES} />
      </div>
    </Section>
  );
}

type CostTableProps = Readonly<{ title: string; lines: Schemas["CostLine"][]; names?: Record<string, string> }>;

function CostTable({ title, lines, names = {} }: CostTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <caption className="mb-2 text-left font-bold">{title}</caption>
        <thead className="text-soft text-left">
          <tr>
            <th className="pb-1.5 font-medium">Name</th>
            <th className="pb-1.5 pl-3 text-right font-medium">Tokens</th>
            <th className="pb-1.5 pl-3 text-right font-medium">Charged</th>
          </tr>
        </thead>
        <tbody className="divide-y border-t">
          {lines.map((line) => (
            <tr key={line.label}>
              <td className="py-1.5 pr-3">{names[line.label] ?? line.label}</td>
              <td className="py-1.5 pl-3 text-right tabular-nums">{formatCount(line.tokens)}</td>
              <td className="py-1.5 pl-3 text-right tabular-nums">{formatUsd(line.billed_usd)}</td>
            </tr>
          ))}
          {lines.length === 0 && (
            <tr>
              <td colSpan={3} className="text-soft py-1.5">
                Nothing yet
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
