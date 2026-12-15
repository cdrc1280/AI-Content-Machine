import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { Button } from "@/shared/kit/button";
import { Timeline } from "@/shared/kit/timeline";
import { Tooltip } from "@/shared/kit/tooltip";
import { useDeleteBatch, useVideoAction } from "./api";
import { isActive, StatusLabel } from "./status";

/** Everything in progress right now, with live progress. */
export function WorkList({ page }: Readonly<{ page: Schemas["VideoPage"] }>) {
  const act = useVideoAction();
  const removeBatch = useDeleteBatch();
  const active = page.videos.filter((v) => isActive(v.status));

  if (active.length === 0 && page.pending_batches.length === 0) {
    return <p className="text-soft">Nothing in progress. New videos show up here while they are made.</p>;
  }
  return (
    <ul className="divide-y">
      {page.pending_batches.map((batch) => (
        <li key={`batch-${batch.id}`} className="flex items-center justify-between gap-3 py-4 first:pt-0 last:pb-0">
          <div className="min-w-0">
            <p className="truncate font-semibold">{batch.prompt ?? "Automatic topics"}</p>
            <p className={batch.error ? "text-danger" : "text-soft"}>
              {batch.error ?? `Choosing ${batch.count === 1 ? "a topic" : `${batch.count} topics`}`}
            </p>
          </div>
          <Button type="button" look="quiet" size="sm" className="-mr-2.5" onClick={() => removeBatch.mutate(batch.id)}>
            Remove
          </Button>
        </li>
      ))}
      {active.map((video) => (
        <li key={video.id} className="grid grid-cols-1 gap-2 py-4 first:pt-0 last:pb-0">
          <div className="flex items-center justify-between gap-3">
            <Tooltip whenCut label={video.title ?? video.topic}>
              <Link to={`/videos/${video.id}`} className="min-w-0 truncate font-semibold underline-offset-4 hover:underline">
                {video.title ?? video.topic}
              </Link>
            </Tooltip>
            {video.status !== "publishing" && (
              <Button
                type="button"
                look="quiet"
                size="sm"
                className="-mr-2.5"
                disabled={act.isPending}
                onClick={() => act.mutate({ do: "cancel", id: video.id })}
              >
                Cancel
              </Button>
            )}
          </div>
          {video.status !== "queued" && <Timeline value={video.progress} />}
          <p className="text-soft flex justify-between gap-3 text-sm whitespace-nowrap">
            <StatusLabel status={video.status} />
            <span className="truncate">{video.step}</span>
          </p>
        </li>
      ))}
    </ul>
  );
}
