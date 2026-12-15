import { Link } from "react-router";
import { useVideos } from "@/features/videos/api";
import { Timeline } from "@/shared/kit/timeline";
import { Tooltip } from "@/shared/kit/tooltip";

/** The video being made right now, visible from every page. */
export function NowMaking({ rail }: Readonly<{ rail: boolean }>) {
  const videos = useVideos(undefined, 0).data?.videos ?? [];
  const video = videos.find((v) => v.status === "producing" || v.status === "publishing");
  if (!video) return null;

  const title = video.title ?? video.topic;
  const waiting = videos.filter((v) => v.status === "queued").length;
  const step = video.step ?? (video.status === "publishing" ? "Publishing" : "Starting");

  if (rail) {
    return (
      <Tooltip side="right" label={`${title}: ${step}`}>
        <Link
          to={`/videos/${video.id}`}
          aria-label={`${title}, ${video.progress}% done`}
          className="text-accent bg-accent/10 rounded-control grid h-9 w-10 place-items-center text-xs font-semibold tabular-nums"
        >
          {video.progress}%
        </Link>
      </Tooltip>
    );
  }
  return (
    <Link
      to={`/videos/${video.id}`}
      className="hover:border-edge rounded-control mb-2 block border p-2.5 text-sm transition-colors"
    >
      <span className="flex justify-between gap-2 font-semibold">
        <Tooltip side="right" whenCut label={title}>
          <span className="truncate">{title}</span>
        </Tooltip>
        <span className="text-accent tabular-nums">{video.progress}%</span>
      </span>
      <span className="my-1.5 block">
        <Timeline value={video.progress} />
      </span>
      <span className="text-soft flex justify-between gap-2 text-xs">
        <span className="truncate">{step}</span>
        {waiting > 0 && <span className="shrink-0">{waiting} waiting</span>}
      </span>
    </Link>
  );
}
