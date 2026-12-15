import { type FormEvent, useState } from "react";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { useVideoAction } from "./api";

type Props = Readonly<{ video: Schemas["VideoDetail"] }>;

/** What the owner has to decide before a stopped video goes on. */
export function Decision({ video }: Props) {
  switch (video.hold) {
    case "budget":
      return <Budget video={video} />;
    case "tokens":
      return <Tokens video={video} />;
    case "critic":
      return <EditorNotes video={video} />;
    default:
      return <OpenClaims video={video} />;
  }
}

function EditorNotes({ video }: Props) {
  const act = useVideoAction();
  return (
    <Section
      title="The editor is not happy yet"
      intro="The script was revised twice. These points are still open. Every claim has a source."
    >
      <ul className="list-disc space-y-1.5 pl-5">
        {video.editor_notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap gap-2">
        <Button type="button" disabled={act.isPending} onClick={() => act.mutate({ do: "rewrite", id: video.id })}>
          Write a new script
        </Button>
        <Button type="button" look="outline" disabled={act.isPending} onClick={() => act.mutate({ do: "accept", id: video.id })}>
          Use it as it is
        </Button>
      </div>
    </Section>
  );
}

function Tokens({ video }: Props) {
  const [tokens, setTokens] = useState(video.cost.token_budget + 100_000);
  const act = useVideoAction();
  function submit(event: FormEvent) {
    event.preventDefault();
    act.mutate({ do: "tokens", id: video.id, tokens });
  }
  return (
    <Section title="Out of tokens" intro="Finished stages are kept. The video goes on where it stopped.">
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="w-56">
          <Field label="New token budget for this video">
            {(id) => (
              <Input
                id={id}
                type="number"
                min={video.cost.token_budget}
                max={5_000_000}
                step={1_000}
                required
                value={tokens}
                onChange={(e) => setTokens(e.target.valueAsNumber || 0)}
              />
            )}
          </Field>
        </div>
        <Button busy={act.isPending}>Raise budget and go on</Button>
      </form>
    </Section>
  );
}

function OpenClaims({ video }: Props) {
  const act = useVideoAction();
  const open = video.claims.filter((c) => c.status === "unsupported" || c.status === "contradicted");
  return (
    <Section title="Claims without a source" intro="The video is not rendered until each one has a source or is gone.">
      <ul className="divide-y">
        {open.map((claim) => (
          <li key={claim.id} className="py-4 first:pt-0">
            <p className="font-semibold">{claim.text}</p>
            {claim.note && <p className="text-soft mt-0.5 text-sm">{claim.note}</p>}
            {claim.status === "contradicted" ? (
              <p className="text-danger mt-1 text-sm font-semibold">A source says something else, so this has to go.</p>
            ) : (
              <SourceForm videoId={video.id} claimId={claim.id} />
            )}
          </li>
        ))}
      </ul>
      <Button type="button" className="mt-2" disabled={act.isPending} onClick={() => act.mutate({ do: "rewrite", id: video.id })}>
        Rewrite without these claims
      </Button>
    </Section>
  );
}

function SourceForm({ videoId, claimId }: Readonly<{ videoId: number; claimId: number }>) {
  const [url, setUrl] = useState("");
  const act = useVideoAction();
  function submit(event: FormEvent) {
    event.preventDefault();
    act.mutate({ do: "source", id: videoId, claimId, url });
  }
  return (
    <form onSubmit={submit} className="mt-3 flex flex-wrap gap-2">
      <Input
        type="url"
        required
        aria-label="Web address of a page that says this"
        placeholder="https://"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        className="max-w-md flex-1"
      />
      <Button look="outline" busy={act.isPending}>
        Add source
      </Button>
    </form>
  );
}

function Budget({ video }: Props) {
  const needed = Math.ceil((video.cost.estimate_usd ?? video.cost.cap_usd) * 1.1 * 100) / 100;
  const [cap, setCap] = useState(needed);
  const act = useVideoAction();
  function submit(event: FormEvent) {
    event.preventDefault();
    act.mutate({ do: "budget", id: video.id, capUsd: cap });
  }
  return (
    <Section title="Over your plan limit for one video" intro={video.error ?? undefined}>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <div className="w-48">
          <Field label="New limit (plan use in dollars, not charged)">
            {(id) => (
              <Input
                id={id}
                type="number"
                min={0.01}
                max={500}
                step={0.01}
                required
                value={cap}
                onChange={(e) => setCap(e.target.valueAsNumber || 0)}
              />
            )}
          </Field>
        </div>
        <Button busy={act.isPending}>Raise cap and go on</Button>
      </form>
    </Section>
  );
}
