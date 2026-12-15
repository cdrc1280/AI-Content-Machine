import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { Tile } from "./tile";

const SHOWN = 3;

export const SeriesTile = ({ series }: Readonly<{ series: Schemas["SeriesSummary"][] }>) => (
  <Tile place="show" title="Series" more={{ to: "/series", label: series.length > 0 ? "All series" : "Plan one" }}>
    {series.length === 0 ? (
      <p className="text-soft">No series yet. Claude can plan a whole season, with a cliffhanger after every episode.</p>
    ) : (
      <ul className="grid gap-5">
        {series.slice(0, SHOWN).map((s) => (
          <li key={s.id}>
            <p className="flex items-baseline justify-between gap-4">
              <Link to={`/series/${s.id}`} className="truncate font-semibold underline-offset-4 hover:underline">
                {s.name}
              </Link>
              <span className={`shrink-0 text-sm ${s.error ? "text-danger" : "text-soft"}`}>
                {s.error ? "Planning failed" : s.status === "planning" ? "Planning" : `${s.made} of ${s.episode_count} made`}
              </span>
            </p>
            {/* One frame for each episode, like a strip of film. */}
            <div aria-hidden className="mt-2 flex gap-0.5">
              {Array.from({ length: s.episode_count }, (_, i) => (
                <span key={i} className={`h-5 flex-1 rounded-[2px] ${i < s.made ? "bg-accent" : "bg-hover"}`} />
              ))}
            </div>
          </li>
        ))}
      </ul>
    )}
  </Tile>
);
