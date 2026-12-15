import type { Schemas } from "@/shared/api/client";
import { Tooltip } from "@/shared/kit/tooltip";

type Status = Schemas["VideoStatus"];

const LOOK: Record<Status, { label: string; tone: string; hint: string }> = {
  queued: { label: "Queued", tone: "text-soft", hint: "Waits for its turn. One video is made at a time." },
  producing: { label: "Producing", tone: "text-accent", hint: "Script, voice, clips and rendering are running." },
  needs_review: { label: "Needs your decision", tone: "text-caution", hint: "It stopped before rendering. Open it to decide." },
  ready: { label: "Ready for review", tone: "text-ink", hint: "Finished. Nothing is posted until you decide." },
  scheduled: { label: "Scheduled", tone: "text-ink", hint: "Finished. Goes out at the next free slot." },
  publishing: { label: "Publishing", tone: "text-accent", hint: "Uploading to your platforms, one after another." },
  published: { label: "Published", tone: "text-live", hint: "Live on every platform you turned on." },
  partial: { label: "Partly published", tone: "text-caution", hint: "Live on some platforms. Others need you." },
  failed: { label: "Failed", tone: "text-danger", hint: "It stopped. Open it to see why and try again." },
  cancelled: { label: "Cancelled", tone: "text-soft", hint: "You stopped it. You can start it again." },
};

export const STATUSES = Object.entries(LOOK).map(([value, { label }]) => ({ value: value as Status, label }));

export const isActive = (status: Status) => ["queued", "producing", "publishing"].includes(status);

export const StatusLabel = ({ status }: Readonly<{ status: Status }>) => (
  <Tooltip label={LOOK[status].hint}>
    <span className={`inline-flex items-center gap-2 font-semibold whitespace-nowrap ${LOOK[status].tone}`}>
      <span aria-hidden className={`h-3 w-1 rounded-[1px] bg-current ${isActive(status) ? "animate-pulse" : ""}`} />
      {LOOK[status].label}
    </span>
  </Tooltip>
);

const TARGETS: Record<Schemas["Target"], string> = {
  youtube: "YouTube",
  youtube_shorts: "YouTube Shorts",
  facebook: "Facebook video",
  facebook_reel: "Facebook Reel",
  tiktok: "TikTok",
};

export const targetName = (target: Schemas["Target"]) => TARGETS[target];
export const ALL_TARGETS = Object.keys(TARGETS) as Schemas["Target"][];
