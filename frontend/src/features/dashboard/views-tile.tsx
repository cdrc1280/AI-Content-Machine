import type { Schemas } from "@/shared/api/client";
import { Figure, Tile } from "./tile";
import { ViewsChart } from "./views-chart";

export function ViewsTile({ channel }: Readonly<{ channel: Schemas["Channel"] }>) {
  const best = channel.top[0];
  return (
    <Tile place="view" title="Views" more={{ to: "/channel", label: "All numbers" }}>
      {channel.updated_at === null || !best ? (
        <p className="text-soft">
          Views show up a few hours after your first post on YouTube or Facebook. TikTok gives this app no view counts.
        </p>
      ) : (
        <>
          <Figure unit="on YouTube and Facebook">{channel.total_views.toLocaleString()}</Figure>
          <p className="text-soft mt-1.5 mb-4 truncate text-sm">
            Most watched: {best.title}, {best.views.toLocaleString()}
          </p>
          {channel.days.length > 1 ? (
            <ViewsChart days={channel.days} />
          ) : (
            <p className="text-soft mt-auto text-sm">The chart starts once there are two days of numbers.</p>
          )}
        </>
      )}
    </Tile>
  );
}
