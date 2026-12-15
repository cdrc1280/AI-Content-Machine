import { Link } from "react-router";
import { StatusLabel } from "@/features/videos/status";
import type { Schemas } from "@/shared/api/client";
import { Tooltip } from "@/shared/kit/tooltip";
import { More, Tile } from "./tile";

const SHOWN = 4;

type Props = Readonly<{
  /** One page for each status that waits for the owner. */
  stopped: Schemas["VideoPage"][];
  batches: Schemas["BatchState"][];
  connected: string[];
  problems: string[];
}>;

/** Everything that stays stuck until the owner does something. */
export function AttentionTile({ stopped, batches, connected, problems }: Props) {
  const videos = stopped.flatMap((page) => page.videos);
  const notes = [
    ...(connected.length === 0
      ? [{ to: "/connections", title: "No platform is connected", text: "Connect one, or nothing can be posted." }]
      : []),
    ...batches
      .filter((b) => b.error)
      .map((b) => ({ to: "/studio", title: b.prompt ?? "Automatic topics", text: b.error ?? "" })),
    ...problems.map((text) => ({ to: "/connections", title: "Channel numbers are not updating", text })),
  ];
  const shown = videos.slice(0, Math.max(1, SHOWN - notes.length));
  const total = stopped.reduce((sum, page) => sum + page.total, 0);

  return (
    <Tile place="need" title="Needs you">
      {total + notes.length === 0 ? (
        <p className="text-soft">Nothing is stuck. The studio carries on by itself.</p>
      ) : (
        <ul className="-my-2.5 divide-y">
          {shown.map((video) => (
            <li key={video.id} className="py-2.5">
              <div className="flex items-baseline justify-between gap-4">
                <Tooltip whenCut label={video.title ?? video.topic}>
                  <Link to={`/videos/${video.id}`} className="truncate font-semibold underline-offset-4 hover:underline">
                    {video.title ?? video.topic}
                  </Link>
                </Tooltip>
                <span className="text-sm">
                  <StatusLabel status={video.status} />
                </span>
              </div>
              {video.error && <p className="text-soft line-clamp-2 text-sm">{video.error}</p>}
            </li>
          ))}
          {notes.map((note) => (
            <li key={note.title + note.text} className="py-2.5">
              <Link to={note.to} className="font-semibold underline-offset-4 hover:underline">
                {note.title}
              </Link>
              <p className="text-soft line-clamp-2 text-sm">{note.text}</p>
            </li>
          ))}
          {total > shown.length && (
            <li className="py-2.5">
              <More to="/videos" label={`${total - shown.length} more in Videos`} />
            </li>
          )}
        </ul>
      )}
    </Tile>
  );
}
