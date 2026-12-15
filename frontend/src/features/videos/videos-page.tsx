import { Plus } from "lucide-react";
import { Link, useSearchParams } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { Page } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { RelativeTime } from "@/shared/components/relative-time";
import { Tabs } from "@/shared/components/tabs";
import { Button } from "@/shared/kit/button";
import { Timeline } from "@/shared/kit/timeline";
import { PAGE_SIZE, useVideos } from "./api";
import { isActive, STATUSES, StatusLabel } from "./status";
import { CardsSkeleton } from "./skeletons";
import { Thumbnail } from "./thumbnail";

export function VideosPage() {
  const [params, setParams] = useSearchParams();
  const status = STATUSES.find((s) => s.value === params.get("status"))?.value;
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const videos = useVideos(status, offset);
  const show = (next: Record<string, string>) => setParams(next);
  const keep: Record<string, string> = status ? { status } : {};

  return (
    <Page title="Videos" action={<CreateLink />}>
      <Tabs
        label="Filter by status"
        tabs={[
          { to: "?", label: "All", current: !status },
          ...STATUSES.map((s) => ({ to: `?status=${s.value}`, label: s.label, current: s.value === status })),
        ]}
      />
      <QueryState query={videos} remember={`videos-${status ?? "all"}-${offset}`} skeleton={<CardsSkeleton />}>
        {(page) =>
          page.videos.length === 0 ? (
            <div className="surface p-8 text-center">
              <p className="text-soft">{status ? "No videos with this status." : "No videos yet."}</p>
              {!status && (
                <Link to="/studio" className="text-accent mt-2 inline-block font-semibold underline underline-offset-4">
                  Create your first one in the Studio
                </Link>
              )}
            </div>
          ) : (
            <>
              <ul
                aria-busy={videos.isPlaceholderData}
                className={`transition-opacity ${videos.isPlaceholderData ? "opacity-50" : ""} grid gap-5 grid-cols-[repeat(auto-fill,minmax(min(17.5rem,100%),1fr))]`}
              >
                {page.videos.map((video) => (
                  <VideoCard key={video.id} video={video} />
                ))}
              </ul>
              {page.total > PAGE_SIZE && (
                <nav aria-label="Pages" className="mt-8 flex items-center justify-between">
                  <Button
                    type="button"
                    look="outline"
                    disabled={offset === 0}
                    onClick={() => show({ ...keep, offset: String(Math.max(0, offset - PAGE_SIZE)) })}
                  >
                    Newer
                  </Button>
                  <span className="text-soft tabular-nums">
                    {offset + 1}–{Math.min(offset + PAGE_SIZE, page.total)} of {page.total}
                  </span>
                  <Button
                    type="button"
                    look="outline"
                    disabled={offset + PAGE_SIZE >= page.total}
                    onClick={() => show({ ...keep, offset: String(offset + PAGE_SIZE) })}
                  >
                    Older
                  </Button>
                </nav>
              )}
            </>
          )
        }
      </QueryState>
    </Page>
  );
}

const CreateLink = () => (
  <Link
    to="/studio"
    className="bg-accent text-on-accent hover:bg-accent-strong rounded-control flex h-10 items-center gap-2 px-4 font-semibold transition-colors"
  >
    <Plus aria-hidden className="size-4" />
    New video
  </Link>
);

function VideoCard({ video }: Readonly<{ video: Schemas["VideoSummary"] }>) {
  return (
    <li className="surface group focus-within:outline-accent hover:ring-edge relative flex flex-col overflow-hidden focus-within:outline-2 focus-within:outline-offset-2 hover:ring-1">
      <Thumbnail video={video}>
        <span className="px-6 text-center text-sm text-balance">
          {video.status === "published" ? "Files removed after publishing" : (video.step ?? "No preview yet")}
        </span>
      </Thumbnail>
      {isActive(video.status) && video.status !== "queued" && (
        <div className="px-4 pt-3">
          <Timeline value={video.progress} />
        </div>
      )}
      <div className="flex flex-1 flex-col gap-3 p-4">
        <Link
          to={`/videos/${video.id}`}
          className="line-clamp-2 wrap-anywhere leading-snug font-semibold outline-none after:absolute after:inset-0"
        >
          {video.title ?? video.topic}
        </Link>
        {/* Above the card-wide link, so the tooltips work. A link too, so a click here still opens the video. */}
        <Link
          to={`/videos/${video.id}`}
          tabIndex={-1}
          className="text-soft relative z-10 mt-auto flex flex-wrap justify-between gap-x-3 text-sm"
        >
          <StatusLabel status={video.status} />
          <RelativeTime iso={video.created_at} />
        </Link>
      </div>
    </li>
  );
}
