import type { Schemas } from "@/shared/api/client";
import { Section } from "@/shared/components/page";
import { fileUrl, useVideoAction } from "./api";

/** Three options. The chosen one goes to YouTube. */
export function Thumbnails({ video }: Readonly<{ video: Schemas["VideoDetail"] }>) {
  const act = useVideoAction();
  const editable = ["ready", "scheduled"].includes(video.status);
  return (
    <Section title="Thumbnail">
      <fieldset disabled={!editable || act.isPending} className="grid gap-3 sm:grid-cols-3">
        <legend className="sr-only">Choose a thumbnail</legend>
        {Array.from({ length: video.thumbnails }, (_, i) => i + 1).map((n) => (
          <label
            key={n}
            className="has-checked:ring-accent has-focus-visible:outline-accent rounded-control cursor-pointer overflow-hidden ring-transparent ring-3 has-disabled:cursor-default has-focus-visible:outline-2 has-focus-visible:outline-offset-4"
          >
            <input
              type="radio"
              name="thumbnail"
              className="sr-only"
              checked={video.thumbnail === n}
              onChange={() => act.mutate({ do: "thumbnail", id: video.id, number: n })}
            />
            <img src={fileUrl(video.id, `thumbnail-${n}`)} alt={`Option ${n}`} className="aspect-video w-full object-cover" />
          </label>
        ))}
      </fieldset>
    </Section>
  );
}
