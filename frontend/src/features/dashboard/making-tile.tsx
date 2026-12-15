import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { Timeline } from "@/shared/kit/timeline";
import { Figure, Tile } from "./tile";

type Props = Readonly<{ page: Schemas["VideoPage"]; system: Schemas["SystemState"] }>;

export function MakingTile({ page, system }: Props) {
  const video = page.videos.find((v) => v.status === "producing" || v.status === "publishing");
  const waiting = system.counts.queued ?? 0;
  const choosing = page.pending_batches.some((b) => b.status === "queued");
  const live = system.counts.published ?? 0;

  return (
    <Tile place="make" title="In production">
      {video ? (
        <>
          <Figure unit={video.step ?? "Starting"}>{video.progress}%</Figure>
          <Link to={`/videos/${video.id}`} className="mt-4 mb-3 line-clamp-3 font-semibold underline-offset-4 hover:underline">
            {video.title ?? video.topic}
          </Link>
          <Timeline value={video.progress} />
        </>
      ) : (
        <p className="text-soft">{choosing ? "Choosing topics now." : "Nothing is being made right now."}</p>
      )}
      {waiting + live > 0 && (
        <p className="text-soft mt-auto pt-4 text-sm">
          {waiting > 0 ? `${waiting} more waiting` : `${live} ${live === 1 ? "video is" : "videos are"} live everywhere`}
        </p>
      )}
    </Tile>
  );
}
