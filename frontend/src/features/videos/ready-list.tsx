import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { RelativeTime } from "@/shared/components/relative-time";
import { Tooltip } from "@/shared/kit/tooltip";
import { Thumbnail } from "./thumbnail";

const SHOWN = 4;

/** Finished videos that wait for a decision. */
export function ReadyList({ page }: Readonly<{ page: Schemas["VideoPage"] }>) {
  if (page.videos.length === 0) return <p className="text-soft">No finished videos are waiting for you.</p>;
  return (
    <>
      <ul className="grid grid-cols-1 gap-1">
        {page.videos.slice(0, SHOWN).map((video) => (
          <li key={video.id}>
            <Link
              to={`/videos/${video.id}`}
              className="hover:bg-hover rounded-control -mx-2 flex items-center gap-3 p-2 transition-colors"
            >
              <Thumbnail video={video} className="rounded-control w-24 shrink-0" />
              <span className="min-w-0">
                <Tooltip whenCut label={video.title ?? video.topic}>
                  <span className="line-clamp-2 leading-snug font-semibold wrap-anywhere">{video.title ?? video.topic}</span>
                </Tooltip>
                <RelativeTime iso={video.created_at} className="text-soft text-sm" />
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {page.total > SHOWN && (
        <Link
          to="/videos?status=ready"
          className="text-accent mt-3 inline-block text-sm font-semibold underline-offset-4 hover:underline"
        >
          See all {page.total}
        </Link>
      )}
    </>
  );
}
