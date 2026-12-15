import { ROLES } from "@/features/channel/roles";
import type { Schemas } from "@/shared/api/client";
import { formatCount, formatUsd } from "@/shared/lib/format";
import { Figure, Tile } from "./tile";

const SHOWN = 6;

type Props = Readonly<{ system: Schemas["SystemState"]; costs: Schemas["Costs"] }>;

export function CostTile({ system, costs }: Props) {
  const roles = costs.roles.filter((role) => role.tokens > 0).slice(0, SHOWN);
  const most = roles[0]?.tokens ?? 1;
  const charged = costs.months.reduce((sum, month) => sum + month.billed_usd, 0);
  return (
    <Tile place="cost" title="Claude use" more={{ to: "/channel", label: "By month" }}>
      <div className="grid flex-1 gap-x-8 gap-y-5 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div>
          <Figure unit="tokens in 7 days">{formatCount(system.claude_tokens_7d)}</Figure>
          <p className="text-soft mt-3 text-sm">
            {charged > 0 ? `${formatUsd(charged)} charged in the last 12 months.` : "Covered by your plan. Nothing was charged."}
          </p>
        </div>
        {roles.length > 0 && (
          <div>
            <h3 className="text-soft mb-2 text-sm font-normal tracking-normal">Tokens by role, all time</h3>
            <ul className="grid gap-1.5 text-sm">
              {roles.map((role) => (
                <li key={role.label} className="grid grid-cols-[7.5rem_minmax(0,1fr)_3rem] items-center gap-2">
                  <span className="truncate">{ROLES[role.label] ?? role.label}</span>
                  <span aria-hidden className="bg-accent h-2 rounded-r-[2px]" style={{ width: `${(role.tokens / most) * 100}%` }} />
                  <span className="text-right tabular-nums">{formatCount(role.tokens)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Tile>
  );
}
