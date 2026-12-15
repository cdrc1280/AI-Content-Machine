import { type FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { toast } from "sonner";
import { StatusLabel } from "@/features/videos/status";
import type { Schemas } from "@/shared/api/client";
import { Choice } from "@/shared/components/choice";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Field } from "@/shared/components/field";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SectionSkeleton } from "@/shared/components/section-skeleton";
import { Button } from "@/shared/kit/button";
import { Input, Textarea } from "@/shared/kit/input";
import { Skeleton } from "@/shared/kit/skeleton";
import { useSeries, useSeriesAction, useSeriesList } from "./api";

type Series = Schemas["SeriesDetail"];

const MODES: Record<Schemas["Mode"], string> = {
  review: "Let me review them",
  schedule: "One per schedule slot",
  publish: "Publish each right away",
};

const BACK = { to: "/series", label: "Series" };

export function SeriesDetailPage() {
  const id = Number(useParams().id);
  const series = useSeries(id);
  const known = useSeriesList().data?.find((s) => s.id === id);

  // The title and premise can wrap, so the header is part of what is remembered.
  const page = (
    <QueryState
      query={series}
      remember={`series-${id}`}
      skeleton={
        <Page
          title={known?.name ?? "Loading series"}
          intro={known?.premise}
          back={BACK}
          action={<Skeleton className="h-10 w-20" />}
        >
          <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
            <SectionSkeleton rows={8} />
            <SectionSkeleton rows={4} />
          </div>
        </Page>
      }
    >
      {(data) => (
        <Page title={data.name} intro={data.premise} back={BACK} action={<Remove id={id} />}>
          <Detail series={data} />
        </Page>
      )}
    </QueryState>
  );
  return series.error && !series.data ? (
    <Page title="Series" back={BACK}>
      {page}
    </Page>
  ) : (
    page
  );
}

function Remove({ id }: Readonly<{ id: number }>) {
  const act = useSeriesAction(id);
  const navigate = useNavigate();
  return (
    <ConfirmButton
      look="danger"
      title="Delete this series?"
      description="The plan is deleted. Videos that are already made stay."
      confirm="Delete series"
      disabled={act.isPending}
      onConfirm={() => act.mutate({ do: "delete" }, { onSuccess: () => void navigate("/series") })}
    >
      Delete
    </ConfirmButton>
  );
}

function Detail({ series }: Readonly<{ series: Series }>) {
  const act = useSeriesAction(series.id);
  if (series.status === "planning") {
    return (
      <p role="status" className="surface text-soft animate-pulse p-6">
        Planning {series.episode_count} episodes. This takes a few minutes.
      </p>
    );
  }
  if (series.status === "failed") {
    return (
      <Section title="The season could not be planned" intro={series.error ?? undefined}>
        <Button type="button" busy={act.isPending} onClick={() => act.mutate({ do: "plan" })}>
          Plan again
        </Button>
      </Section>
    );
  }
  return (
    <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
      <Section title="Episodes" intro="Change a plan any time before its video is made.">
        <ol className="divide-y">
          {series.episodes.map((episode) => (
            <EpisodeRow
              key={`${episode.number}-${episode.title}-${episode.outline}-${episode.hook}`}
              series={series}
              episode={episode}
            />
          ))}
        </ol>
      </Section>
      <div className="grid gap-5">
        <Make series={series} />
        {series.bible && <BibleForm key={JSON.stringify(series.bible)} id={series.id} bible={series.bible} />}
        {series.open_threads.length > 0 && (
          <Section title="Open threads">
            <ul className="list-disc space-y-1 pl-5">
              {series.open_threads.map((thread) => (
                <li key={thread}>{thread}</li>
              ))}
            </ul>
          </Section>
        )}
      </div>
    </div>
  );
}

function Make({ series }: Readonly<{ series: Series }>) {
  const left = series.episodes.filter((e) => e.video_id === null).length;
  const [count, setCount] = useState(1);
  const [mode, setMode] = useState<Schemas["Mode"]>("review");
  const act = useSeriesAction(series.id);

  function submit(event: FormEvent) {
    event.preventDefault();
    act.mutate({ do: "make", count, mode }, { onSuccess: () => toast.success("Added to the queue") });
  }

  if (left === 0) return <Section title="Every episode has a video">{null}</Section>;
  return (
    <Section title="Make the next episodes" intro="They are made in order, so each one knows what happened before.">
      <form onSubmit={submit} className="grid gap-5">
        <Field label={`How many (${left} left)`}>
          {(id) => (
            <Input
              id={id}
              type="number"
              min={1}
              max={left}
              required
              value={count}
              onChange={(e) => setCount(e.target.valueAsNumber || 1)}
            />
          )}
        </Field>
        <Choice label="When they are done" value={mode} options={MODES} onChange={setMode} />
        <Button busy={act.isPending}>{count === 1 ? "Make episode" : `Make ${count} episodes`}</Button>
      </form>
    </Section>
  );
}

function EpisodeRow({ series, episode }: Readonly<{ series: Series; episode: Schemas["Episode"] }>) {
  const [editing, setEditing] = useState(false);
  const finale = episode.number === series.episode_count;
  return (
    <li className="grid grid-cols-[2.25rem_minmax(0,1fr)] py-4 first:pt-0">
      <span className="text-accent font-bold tabular-nums">{episode.number}</span>
      {editing ? (
        <EpisodeForm series={series} episode={episode} finale={finale} onClose={() => setEditing(false)} />
      ) : (
        <div>
          <div className="flex items-start justify-between gap-3">
            <h3 className="font-semibold">
              {episode.video_id ? (
                <Link to={`/videos/${episode.video_id}`} className="underline-offset-4 hover:underline">
                  {episode.title}
                </Link>
              ) : (
                episode.title
              )}
            </h3>
            {episode.video_status ? (
              <StatusLabel status={episode.video_status} />
            ) : (
              <Button type="button" look="quiet" size="sm" onClick={() => setEditing(true)}>
                Edit
              </Button>
            )}
          </div>
          <p className="text-soft mt-1">{episode.summary ?? episode.outline}</p>
          <p className="mt-2 text-sm">
            <strong>{finale ? "Finale" : "Ends on"}</strong>
            {!finale && `: ${episode.hook}`}
          </p>
        </div>
      )}
    </li>
  );
}

type EpisodeFormProps = Readonly<{ series: Series; episode: Schemas["Episode"]; finale: boolean; onClose: () => void }>;

function EpisodeForm({ series, episode, finale, onClose }: EpisodeFormProps) {
  const [title, setTitle] = useState(episode.title);
  const [outline, setOutline] = useState(episode.outline);
  const [hook, setHook] = useState(episode.hook ?? "");
  const act = useSeriesAction(series.id);

  function submit(event: FormEvent) {
    event.preventDefault();
    act.mutate({ do: "episode", number: episode.number, plan: { title, outline, hook } }, { onSuccess: onClose });
  }

  return (
    <form onSubmit={submit} className="grid gap-4">
      <Field label="Title">
        {(id) => <Input id={id} required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />}
      </Field>
      <Field label="What happens">
        {(id) => <Textarea id={id} required maxLength={3000} value={outline} onChange={(e) => setOutline(e.target.value)} />}
      </Field>
      {!finale && (
        <Field label="Ends on">
          {(id) => <Input id={id} required maxLength={500} value={hook} onChange={(e) => setHook(e.target.value)} />}
        </Field>
      )}
      <div className="flex gap-2">
        <Button size="sm" busy={act.isPending}>
          Save episode
        </Button>
        <Button type="button" look="quiet" size="sm" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function BibleForm({ id, bible }: Readonly<{ id: number; bible: Schemas["Bible"] }>) {
  const saved = { narrator: bible.narrator, characters: bible.characters.join("\n"), arc: bible.arc };
  const [form, setForm] = useState(saved);
  const act = useSeriesAction(id);
  const changed = JSON.stringify(form) !== JSON.stringify(saved);

  function submit(event: FormEvent) {
    event.preventDefault();
    const characters = form.characters
      .split("\n")
      .map((c) => c.trim())
      .filter(Boolean);
    act.mutate({ do: "bible", bible: { ...form, characters } }, { onSuccess: () => toast.success("Series bible saved") });
  }

  return (
    <Section title="Series bible" intro="Every episode follows it.">
      <form onSubmit={submit} className="grid gap-4">
        <Field label="Narrator">
          {(f) => (
            <Textarea
              id={f}
              required
              maxLength={3000}
              value={form.narrator}
              onChange={(e) => setForm({ ...form, narrator: e.target.value })}
            />
          )}
        </Field>
        <Field label="Characters" hint="One per line.">
          {(f) => <Textarea id={f} value={form.characters} onChange={(e) => setForm({ ...form, characters: e.target.value })} />}
        </Field>
        <Field label="Season arc">
          {(f) => (
            <Textarea
              id={f}
              required
              maxLength={3000}
              value={form.arc}
              onChange={(e) => setForm({ ...form, arc: e.target.value })}
            />
          )}
        </Field>
        {changed && (
          <Button look="outline" className="justify-self-start" busy={act.isPending}>
            Save bible
          </Button>
        )}
      </form>
    </Section>
  );
}
