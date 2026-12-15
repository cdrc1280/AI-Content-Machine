import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SectionSkeleton } from "@/shared/components/section-skeleton";
import { Button } from "@/shared/kit/button";
import { useMusic, useSaveLicense } from "./api";
import { TextFields } from "./text-fields";

type Form = Required<Schemas["LicenseForm"]>;

const FIELDS = [
  { key: "license", label: "License", hint: "For example: CC BY 4.0" },
  { key: "source", label: "Where it came from", hint: "Web address or receipt number" },
  { key: "rights", label: "What it allows", hint: "For example: commercial use, also in videos" },
  { key: "author", label: "Author", optional: true },
  { key: "attribution", label: "Credit line", hint: "Added to every post, if the license asks for one", optional: true },
] as const;

const EMPTY: Form = { license: "", source: "", rights: "", author: "", attribution: "" };

export function MusicTab() {
  const music = useMusic();
  return (
    <QueryState query={music} remember="music-tab-music" skeleton={<SectionSkeleton rows={3} />}>
      {(files) =>
        files.length === 0 ? (
          <p className="surface text-soft p-6">
            Put tracks in the <code>music</code> folder of the project. They show up here, and are used once you save their
            license.
          </p>
        ) : (
          <div className="grid gap-5">
            {files.map((track) => (
              <LicenseForm key={track.file} track={track} />
            ))}
          </div>
        )
      }
    </QueryState>
  );
}

function LicenseForm({ track }: Readonly<{ track: Schemas["MusicFile"] }>) {
  const [form, setForm] = useState<Form>({ ...EMPTY, ...track.license });
  const save = useSaveLicense();

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate({ file: track.file, form }, { onSuccess: () => toast.success("License saved") });
  }

  return (
    <Section title={track.file} intro={track.license ? "In use." : "Not used until its license is saved."}>
      <form onSubmit={submit} className="grid items-start gap-5 sm:grid-cols-2">
        <TextFields fields={FIELDS} values={form} onChange={(patch) => setForm({ ...form, ...patch })} />
        <Button look="outline" className="justify-self-start sm:mt-7" busy={save.isPending}>
          Save license
        </Button>
      </form>
    </Section>
  );
}
