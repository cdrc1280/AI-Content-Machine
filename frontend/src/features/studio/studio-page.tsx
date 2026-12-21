import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { toast } from "sonner";
import { hasStockKey, useConnections } from "@/features/connections/api";
import { useFormats, useStyles } from "@/features/settings/api";
import { useCreateBatch, useVideos } from "@/features/videos/api";
import { ReadyList } from "@/features/videos/ready-list";
import { ReadySkeleton } from "@/features/videos/skeletons";
import { WorkList } from "@/features/videos/work-list";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Button } from "@/shared/kit/button";
import { Input, Textarea } from "@/shared/kit/input";
import { Ghost, SkeletonRows } from "@/shared/kit/skeleton";
import { Tooltip } from "@/shared/kit/tooltip";
import { FIRST_LOOK, type Look } from "./look";
import { FormatFields } from "./format-fields";

export function StudioPage() {
  const styles = useStyles();
  const videos = useVideos(undefined, 0);
  const ready = useVideos("ready", 0);
  const connections = useConnections();
  const formats = useFormats();
  return (
    <Page
      title="Studio"
      intro="A small team of Claude roles researches, writes and checks the script. The studio records, cuts and renders it."
    >
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem] 2xl:grid-cols-[minmax(0,1fr)_32rem]">
        <QueryState
          query={styles}
          remember="create"
          waitFor={connections.isPending || formats.isPending}
          skeleton={<FormGhost />}
        >
          {(list) => (
            <div className="grid gap-5">
              {connections.data && !hasStockKey(connections.data) && <StockNeeded />}
              <CreateForm firstStyle={list[0]?.id ?? ""} />
            </div>
          )}
        </QueryState>
        <div className="grid grid-cols-1 gap-5">
          <Section title="In progress">
            <QueryState query={videos} remember="work" skeleton={<SkeletonRows rows={2} />}>
              {(page) => <WorkList page={page} />}
            </QueryState>
          </Section>
          <Section title="Ready for review">
            <QueryState query={ready} remember="ready" skeleton={<ReadySkeleton />}>
              {(page) => <ReadyList page={page} />}
            </QueryState>
          </Section>
        </div>
      </div>
    </Page>
  );
}

const StockNeeded = () => (
  <div className="border-caution/40 bg-caution/8 rounded-panel border p-5">
    <p className="font-semibold">Connect a stock video site, or use drawn pictures</p>
    <p className="mt-0.5">
      Stock footage comes free from Pexels or Pixabay.{" "}
      <Link to="/connections" className="text-accent font-semibold underline underline-offset-4">
        See how to add a free key
      </Link>
    </p>
  </div>
);

const FormGhost = () => (
  <Ghost>
    <CreateForm firstStyle="" />
  </Ghost>
);

const MODES: { value: Schemas["Mode"]; label: string; hint: string }[] = [
  { value: "review", label: "Let me review it", hint: "Nothing is posted until you approve." },
  { value: "schedule", label: "Add to schedule", hint: "Posts at the next free slot." },
  { value: "publish", label: "Publish right away", hint: "Goes live as soon as it is rendered." },
];

function CreateForm({ firstStyle }: Readonly<{ firstStyle: string }>) {
  const create = useCreateBatch();
  const [params] = useSearchParams();
  const [prompt, setPrompt] = useState(params.get("topic") ?? "");
  const [count, setCount] = useState(1);
  const [look, setLook] = useState<Look>({ ...FIRST_LOOK, style_id: firstStyle });
  const [mode, setMode] = useState<Schemas["Mode"]>("review");

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate(
      { prompt: prompt.trim() || null, count, ...look, mode },
      {
        onSuccess: () => {
          setPrompt("");
          toast.success(count === 1 ? "Video added to the queue" : `${count} videos added to the queue`);
        },
      },
    );
  }

  return (
    <form onSubmit={submit} className="surface grid grid-cols-1 gap-7 p-5 md:p-6">
      <Field label="Topic" hint="Leave empty and Claude picks topics that fit the mood.">
        {(id) => (
          <Textarea
            id={id}
            rows={3}
            className="min-h-28 text-lg! font-medium"
            maxLength={1000}
            placeholder="For example: why octopuses have three hearts"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) e.currentTarget.form?.requestSubmit();
            }}
          />
        )}
      </Field>
      <FormatFields value={look} onChange={setLook} />
      <div className="w-32">
        <Field label="Videos">
          {(id) => (
            <Input
              id={id}
              type="number"
              min={1}
              max={40}
              required
              value={count}
              onChange={(e) => setCount(e.target.valueAsNumber || 1)}
            />
          )}
        </Field>
      </div>
      <fieldset>
        <legend className="mb-1.5 text-sm font-semibold">When it is done</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {MODES.map((m) => (
            <label
              key={m.value}
              data-value=""
              className="border-line bg-well hover:border-edge has-checked:border-accent has-checked:bg-accent/8 has-focus-visible:outline-accent rounded-control group cursor-pointer border p-3.5 transition-colors has-checked:ring-1 has-checked:ring-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-3"
            >
              <input type="radio" name="mode" className="sr-only" checked={mode === m.value} onChange={() => setMode(m.value)} />
              <span className="group-has-checked:text-accent block font-semibold">{m.label}</span>
              <span className="text-soft text-sm">{m.hint}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <Tooltip label="Ctrl+Enter">
        <Button size="lg" className="sm:justify-self-start" busy={create.isPending}>
          {count === 1 ? "Create video" : `Create ${count} videos`}
        </Button>
      </Tooltip>
    </form>
  );
}
