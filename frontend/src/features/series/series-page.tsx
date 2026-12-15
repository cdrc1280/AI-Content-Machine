import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useFormats, useStyles } from "@/features/settings/api";
import { FormatFields } from "@/features/studio/format-fields";
import { FIRST_LOOK, type Look } from "@/features/studio/look";
import { Field } from "@/shared/components/field";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Button } from "@/shared/kit/button";
import { Input, Textarea } from "@/shared/kit/input";
import { Ghost, SkeletonRows } from "@/shared/kit/skeleton";
import { Switch } from "@/shared/kit/switch";
import { useAddSeries, useSeriesList } from "./api";

export function SeriesPage() {
  const series = useSeriesList();
  const styles = useStyles();
  const formats = useFormats();
  return (
    <Page title="Series" intro="Claude plans the whole season first. Every episode before the finale ends on a cliffhanger.">
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
        <QueryState query={styles} remember="series-new" waitFor={formats.isPending} skeleton={<NewSeriesGhost />}>
          {(list) => <NewSeries firstStyle={list[0]?.id ?? ""} />}
        </QueryState>
        <Section title="Your series">
          <QueryState query={series} remember="series-list" skeleton={<SkeletonRows rows={3} />}>
            {(list) =>
              list.length === 0 ? (
                <p className="text-soft">None yet.</p>
              ) : (
                <ul className="divide-y">
                  {list.map((s) => (
                    <li key={s.id} className="py-3 first:pt-0 last:pb-0">
                      <Link to={`/series/${s.id}`} className="font-semibold underline-offset-4 hover:underline">
                        {s.name}
                      </Link>
                      <p className={s.error ? "text-danger text-sm" : "text-soft text-sm"}>
                        {s.error ??
                          (s.status === "planning" ? "Planning the season…" : `${s.made} of ${s.episode_count} episodes made`)}
                      </p>
                    </li>
                  ))}
                </ul>
              )
            }
          </QueryState>
        </Section>
      </div>
    </Page>
  );
}

const NewSeriesGhost = () => (
  <Ghost>
    <NewSeries firstStyle="" />
  </Ghost>
);

function NewSeries({ firstStyle }: Readonly<{ firstStyle: string }>) {
  const add = useAddSeries();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [premise, setPremise] = useState("");
  const [fiction, setFiction] = useState(false);
  const [count, setCount] = useState(10);
  const [look, setLook] = useState<Look>({ ...FIRST_LOOK, style_id: firstStyle });

  function submit(event: FormEvent) {
    event.preventDefault();
    add.mutate({ name, premise, fiction, episode_count: count, ...look }, { onSuccess: (id) => void navigate(`/series/${id}`) });
  }

  return (
    <Section title="New series">
      <form onSubmit={submit} className="grid gap-6">
        <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_8rem]">
          <Field label="Name">
            {(id) => <Input id={id} required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />}
          </Field>
          <Field label="Episodes">
            {(id) => (
              <Input
                id={id}
                type="number"
                min={2}
                max={30}
                required
                value={count}
                onChange={(e) => setCount(e.target.valueAsNumber || 2)}
              />
            )}
          </Field>
        </div>
        <Field label="Premise" hint="What it is about, who is in it, and where it should end up.">
          {(id) => (
            <Textarea id={id} rows={4} required maxLength={3000} value={premise} onChange={(e) => setPremise(e.target.value)} />
          )}
        </Field>
        <Switch
          checked={fiction}
          onChange={setFiction}
          hint="Invented stories skip research. Claims about the real world are still checked."
        >
          This is an invented story
        </Switch>
        <FormatFields value={look} onChange={setLook} />
        <Button className="sm:justify-self-start" busy={add.isPending}>
          Plan the season
        </Button>
      </form>
    </Section>
  );
}
