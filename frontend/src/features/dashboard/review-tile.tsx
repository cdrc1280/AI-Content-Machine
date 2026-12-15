import { Link } from "react-router";
import { Thumbnail } from "@/features/videos/thumbnail";
import type { Schemas } from "@/shared/api/client";
import { RelativeTime } from "@/shared/components/relative-time";
import { Logo } from "@/shared/kit/logo";
import { Tooltip } from "@/shared/kit/tooltip";
import { More } from "./tile";

const OTHERS = 3;

/** The newest finished video, as large as the page allows: looking at it is the owner's main job here. */
export function ReviewTile({ page }: Readonly<{ page: Schemas["VideoPage"] }>) {
  const [first, ...rest] = page.videos;
  if (!first) {
    return (
      <section style={{ gridArea: "pick" }} className="surface grid min-h-56 place-items-center p-6 text-center">
        <div>
          <Logo className="text-edge mx-auto mb-5 h-12" />
          <h2 className="text-lg font-bold">Nothing to review</h2>
          <p className="text-soft mt-1">The next finished video shows up here.</p>
        </div>
      </section>
    );
  }
  return (
    <section style={{ gridArea: "pick" }} className="surface group relative flex flex-col overflow-hidden">
      <Thumbnail video={first} className="max-h-96 w-full @4xl:aspect-auto @4xl:max-h-none @4xl:min-h-52 @4xl:flex-1 @4xl:basis-0" />
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-4 p-4 md:p-5">
        <div className="min-w-0 flex-1 basis-60">
          <p className="text-soft text-sm">
            Ready for review, made <RelativeTime iso={first.created_at} />
          </p>
          <h2 className="mt-1 text-xl leading-snug font-bold wrap-anywhere">{first.title ?? first.topic}</h2>
        </div>
        <Link
          to={`/videos/${first.id}`}
          className="bg-accent text-on-accent hover:bg-accent-strong rounded-control flex h-10 items-center px-5 font-semibold transition-colors"
        >
          Watch and decide
        </Link>
      </div>
      {rest.length > 0 && (
        <div className="flex flex-wrap items-center gap-3 border-t px-4 py-3 md:px-5">
          <ul className="flex gap-2">
            {rest.slice(0, OTHERS).map((video) => (
              <li key={video.id}>
                <Tooltip label={video.title ?? video.topic}>
                  <Link to={`/videos/${video.id}`} aria-label={video.title ?? video.topic} className="rounded-control block">
                    <Thumbnail video={video} className="rounded-control w-20" />
                  </Link>
                </Tooltip>
              </li>
            ))}
          </ul>
          <span className="ml-auto">
            <More to="/videos?status=ready" label={`See all ${page.total}`} />
          </span>
        </div>
      )}
    </section>
  );
}
