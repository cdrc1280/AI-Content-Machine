import { Link, useNavigate, useParams } from "react-router";
import { useFormats } from "@/features/settings/api";
import type { Schemas } from "@/shared/api/client";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { formatTime } from "@/shared/lib/format";
import { Button } from "@/shared/kit/button";
import { Timeline } from "@/shared/kit/timeline";
import { Skeleton } from "@/shared/kit/skeleton";
import { fileUrl, useKnownVideo, useVideo, useVideoAction } from "./api";
import { Decision } from "./decision";
import { Evidence } from "./evidence";
import { PostText } from "./post-text";
import { Stages } from "./stages";
import { Thumbnails } from "./thumbnails";
import { isActive, StatusLabel, targetName } from "./status";
import { VideoSkeleton } from "./skeletons";

type Video = Schemas["VideoDetail"];

const BACK = { to: "/videos", label: "Videos" };

export function VideoPage() {
  const id = Number(useParams().id);
  const video = useVideo(id);
  const known = useKnownVideo(id);
  const formats = useFormats();

  // The title and buttons can wrap, so the header is part of what is remembered.
  const page = (
    <QueryState
      query={video}
      remember={`video-${id}`}
      waitFor={formats.isPending}
      skeleton={
        <Page title={known?.title ?? known?.topic ?? "Loading video"} back={BACK} action={<Skeleton className="h-10 w-28" />}>
          <VideoSkeleton players={known?.has_files ?? true} />
        </Page>
      }
    >
      {(data) => (
        <Page title={data.title ?? data.topic} back={BACK} action={<Actions video={data} />}>
          <Detail video={data} />
        </Page>
      )}
    </QueryState>
  );
  return video.error && !video.data ? (
    <Page title="Video" back={BACK}>
      {page}
    </Page>
  ) : (
    page
  );
}

function Actions({ video }: Readonly<{ video: Video }>) {
  const act = useVideoAction();
  const navigate = useNavigate();
  const { id, status } = video;
  const unverified = video.publications.some((p) => p.status === "unverified");
  const failed = video.publications.some((p) => p.status === "failed");
  const stopped = ["failed", "partial", "cancelled"].includes(status);

  return (
    <div className="flex flex-wrap gap-2">
      {(status === "ready" || status === "scheduled") && (
        <ConfirmButton
          look="primary"
          title="Publish this video now?"
          description="It goes live on every connected target that is turned on in Settings."
          confirm="Publish now"
          disabled={act.isPending}
          onConfirm={() => act.mutate({ do: "publish", id })}
        >
          Publish now
        </ConfirmButton>
      )}
      {status === "ready" && (
        <Button type="button" look="outline" disabled={act.isPending} onClick={() => act.mutate({ do: "schedule", id })}>
          Add to schedule
        </Button>
      )}
      {["queued", "producing", "scheduled", "needs_review"].includes(status) && (
        <Button type="button" look="outline" disabled={act.isPending} onClick={() => act.mutate({ do: "cancel", id })}>
          {status === "scheduled" ? "Take off schedule" : "Cancel"}
        </Button>
      )}
      {stopped && (failed || !unverified) && (
        <Button type="button" disabled={act.isPending} onClick={() => act.mutate({ do: "retry", id, includeUnverified: false })}>
          {failed ? "Retry failed uploads" : "Try again"}
        </Button>
      )}
      {stopped && unverified && (
        <ConfirmButton
          title="Is the video missing on the platform?"
          description="The connection dropped during upload, so it may already be live. Check the platform first. Uploading again when it is live creates a duplicate."
          confirm="It is missing, upload again"
          disabled={act.isPending}
          onConfirm={() => act.mutate({ do: "retry", id, includeUnverified: true })}
        >
          Upload unconfirmed again
        </ConfirmButton>
      )}
      {!["producing", "publishing"].includes(status) && (
        <ConfirmButton
          look="danger"
          title="Delete this video?"
          description="Removes the files and history from this studio. Posts that are already live stay online."
          confirm="Delete video"
          disabled={act.isPending}
          onConfirm={() => act.mutate({ do: "delete", id }, { onSuccess: () => void navigate("/videos") })}
        >
          Delete
        </ConfirmButton>
      )}
    </div>
  );
}

const POST_LABEL: Record<Schemas["PublicationStatus"], string> = {
  pending: "Waiting",
  uploading: "Uploading",
  published: "Live",
  failed: "Failed",
  unverified: "Check the platform",
};

function Detail({ video }: Readonly<{ video: Video }>) {
  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_20rem] 2xl:grid-cols-[minmax(0,1fr)_26rem]">
      <div className="grid content-start gap-5">
        {video.status === "needs_review" && <Decision video={video} />}
        {video.has_files && <Players video={video} />}
        {video.thumbnails > 0 && <Thumbnails video={video} />}
        {video.script && <ScriptView script={video.script} chapters={video.chapters} />}
        {video.draft.length > 0 && <DraftView lines={video.draft} />}
        {video.script && ["ready", "scheduled"].includes(video.status) && (
          <PostText key={video.id} id={video.id} script={video.script} />
        )}
        <Evidence video={video} />
      </div>
      <div className="grid content-start gap-5">
        <Section title="Status">
          <StatusLabel status={video.status} />
          {isActive(video.status) && video.step && (
            <div className="mt-4 grid gap-2">
              <Timeline value={video.progress} />
              <p className="text-soft">{video.step}</p>
            </div>
          )}
          {video.episode_of && (
            <p className="mt-2">
              Episode {video.episode_of.number} of{" "}
              <Link
                to={`/series/${video.episode_of.series_id}`}
                className="text-accent font-semibold underline-offset-4 hover:underline"
              >
                {video.episode_of.series}
              </Link>
            </p>
          )}
          {video.error && <p className="text-danger mt-2 break-words">{video.error}</p>}
        </Section>
        {video.stages.some((stage) => stage.status !== "waiting") && <Stages video={video} />}
        {video.publications.length > 0 && (
          <Section title="Uploads">
            <ul className="divide-y">
              {video.publications.map((post) => (
                <li key={post.target} className="py-3 first:pt-0 last:pb-0">
                  <p className="flex justify-between gap-3 font-semibold">
                    {targetName(post.target)}
                    {post.url ? (
                      <a
                        href={post.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-accent font-semibold underline-offset-4 hover:underline"
                      >
                        Open
                      </a>
                    ) : (
                      <span className="text-soft text-right font-normal">{POST_LABEL[post.status]}</span>
                    )}
                  </p>
                  {post.ai_label === false && (
                    <p className="text-caution mt-0.5 text-sm">Turn on the AI label for this post on the platform.</p>
                  )}
                  {post.error && <p className="text-danger mt-0.5 text-sm break-words">{post.error}</p>}
                </li>
              ))}
            </ul>
          </Section>
        )}
        <Section title="Activity">
          {video.events.length === 0 ? (
            <p className="text-soft">Not started yet.</p>
          ) : (
            <ol className="max-h-80 space-y-1.5 overflow-y-auto text-sm">
              {video.events.map((event, i) => (
                <li key={`${event.at}-${i}`} className="flex gap-2">
                  <time className="text-soft shrink-0 tabular-nums">{formatTime(event.at)}</time>
                  <span className={event.level === "info" ? "" : "text-caution"}>{event.message}</span>
                </li>
              ))}
            </ol>
          )}
        </Section>
      </div>
    </div>
  );
}

function Players({ video }: Readonly<{ video: Video }>) {
  const format = useFormats().data?.find((f) => f.id === video.format);
  if (!format) return null;
  // The columns follow the two shapes, so both players get the same height.
  return (
    <div className={`surface grid gap-4 p-4 ${format.landscape && format.portrait ? "sm:grid-cols-[256fr_81fr]" : ""}`}>
      {format.landscape && <Player id={video.id} kind="landscape" className="aspect-video" />}
      {format.portrait && (
        <Player id={video.id} kind="portrait" className={`aspect-[9/16] max-sm:w-44 ${format.landscape ? "" : "max-w-72"}`} />
      )}
      {video.subtitles.length > 0 && (
        <p className="text-soft flex flex-wrap gap-x-4 text-sm sm:col-span-full">
          Subtitles:
          {video.subtitles.map((name) => (
            <a
              key={name}
              href={`/api/videos/${video.id}/subtitles/${name}`}
              download
              className="text-accent font-semibold underline-offset-4 hover:underline"
            >
              {name}
            </a>
          ))}
        </p>
      )}
    </div>
  );
}

type PlayerProps = Readonly<{ id: number; kind: "landscape" | "portrait"; className: string }>;

function Player({ id, kind, className }: PlayerProps) {
  return (
    <figure className="min-w-0">
      <video controls preload="metadata" src={fileUrl(id, kind)} className={`${className} rounded-control w-full bg-black`} />
      <figcaption className="mt-2 text-sm">
        <a
          href={fileUrl(id, kind)}
          download={`${id}-${kind}.mp4`}
          className="text-accent font-semibold underline-offset-4 hover:underline"
        >
          Download {kind === "landscape" ? "wide" : "vertical"}
        </a>
      </figcaption>
    </figure>
  );
}

function ScriptView({ script, chapters }: Readonly<{ script: Schemas["Script"]; chapters: Schemas["Chapter"][] }>) {
  const scenes = script.scenes?.length ? script.scenes : (script.short_scenes ?? []);
  return (
    <Section
      title="Script"
      intro={chapters.length > 0 ? `${chapters.length} chapters` : "Read it before you publish. AI can get details wrong."}
    >
      <ol className="divide-y">
        {scenes.map((scene, i) => (
          <li key={scene.narration} className="grid grid-cols-[2rem_1fr] py-3.5 first:pt-0">
            <span className="text-accent font-bold tabular-nums">{i + 1}</span>
            <div>
              {scene.chapter && <h3 className="mb-1 font-bold">{scene.chapter}</h3>}
              <p className="leading-relaxed">{scene.narration}</p>
            </div>
          </li>
        ))}
      </ol>
      <h3 className="mt-4 mb-1 font-bold">Description</h3>
      <p className="text-soft whitespace-pre-wrap">{script.description}</p>
    </Section>
  );
}

const DraftView = ({ lines }: Readonly<{ lines: string[] }>) => (
  <Section title="Draft" intro="Not finished yet.">
    <ol className="divide-y">
      {lines.map((line, i) => (
        <li key={`${i}-${line}`} className="grid grid-cols-[2rem_1fr] py-3.5 first:pt-0">
          <span className="text-accent font-bold tabular-nums">{i + 1}</span>
          <p className="leading-relaxed">{line}</p>
        </li>
      ))}
    </ol>
  </Section>
);
