import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { LANGUAGES, VOICES } from "@/features/settings/voices";
import type { Schemas } from "@/shared/api/client";
import { Choice } from "@/shared/components/choice";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SectionSkeleton } from "@/shared/components/section-skeleton";
import { Button } from "@/shared/kit/button";
import { Segmented } from "@/shared/kit/segmented";
import { Select } from "@/shared/kit/select";
import { Switch } from "@/shared/kit/switch";
import { useArtStyles, useAvatars, useDeleteAvatar, useDeleteLook, useDrawAvatar, useSaveAvatar } from "./api";
import { Picture } from "./picture";
import { TextFields } from "./text-fields";

type Form = Required<Omit<Schemas["AvatarForm"], "invented">>;

const FIELDS = [
  { key: "name", label: "Name" },
  { key: "appearance", label: "Face and build" },
  { key: "hair", label: "Hair" },
  { key: "outfit", label: "Outfit" },
  { key: "background", label: "Behind them", hint: "For example: a round window with stars." },
] as const;

const AGES: Record<Form["age_range"], string> = {
  "young adult": "Young adult",
  adult: "Adult",
  "middle-aged": "Middle-aged",
  "older adult": "Older adult",
};

const EMPTY: Form = {
  name: "",
  appearance: "",
  hair: "",
  outfit: "",
  background: "",
  age_range: "adult",
  voice: "en-US-JennyNeural",
  language: "English",
  pace: 0,
};

export function NarratorsTab() {
  const avatars = useAvatars();
  const [editing, setEditing] = useState<{ id?: number; form: Form } | null>(null);
  if (editing) return <NarratorForm {...editing} onClose={() => setEditing(null)} />;
  return (
    <QueryState query={avatars} remember="narrators-tab-avatars" skeleton={<SectionSkeleton rows={3} />}>
      {(list) => (
        <>
          <Button type="button" className="mb-5" onClick={() => setEditing({ form: EMPTY })}>
            New narrator
          </Button>
          {list.length === 0 && (
            <p className="text-soft surface p-6">
              A narrator is a drawn character that speaks in the corner of a drawn video. It looks the same in every episode.
            </p>
          )}
          <div className="grid gap-5">
            {list.map((avatar) => (
              <NarratorCard key={avatar.id} avatar={avatar} onEdit={() => setEditing({ id: avatar.id, form: toForm(avatar) })} />
            ))}
          </div>
        </>
      )}
    </QueryState>
  );
}

const toForm = (a: Schemas["Avatar"]): Form => ({
  name: a.name,
  appearance: a.appearance,
  hair: a.hair,
  outfit: a.outfit,
  background: a.background,
  age_range: a.age_range,
  voice: a.voice,
  language: a.language,
  pace: a.pace,
});

function NarratorCard({ avatar, onEdit }: Readonly<{ avatar: Schemas["Avatar"]; onEdit: () => void }>) {
  const styles = useArtStyles();
  const draw = useDrawAvatar();
  const remove = useDeleteAvatar();
  const removeLook = useDeleteLook();
  const [styleId, setStyleId] = useState("");
  const chosen = Number(styleId) || styles.data?.[0]?.id;
  const styleName = (id: number) => styles.data?.find((s) => s.id === id)?.name ?? "Art style";
  return (
    <Section
      title={avatar.name}
      intro={`${VOICES[avatar.voice]}, ${avatar.language}. ${avatar.appearance}, ${avatar.hair}, ${avatar.outfit}.`}
      aside={
        <div className="flex gap-2">
          <Button type="button" look="quiet" size="sm" onClick={onEdit}>
            Edit
          </Button>
          <ConfirmButton
            look="danger"
            size="sm"
            title={`Delete ${avatar.name}?`}
            description="All its drawings go too. Finished videos stay as they are."
            confirm="Delete narrator"
            disabled={remove.isPending}
            onConfirm={() => remove.mutate(avatar.id)}
          >
            Delete
          </ConfirmButton>
        </div>
      }
    >
      {avatar.looks.length > 0 && (
        <ul className="mb-5 flex flex-wrap gap-4">
          {avatar.looks.map((look) => (
            <li key={look.id} className="w-32">
              <Picture
                drawing={look}
                alt={`${avatar.name} in ${styleName(look.art_style_id)}`}
                empty=""
                className="aspect-[8/9] w-full"
              />
              <p className="mt-1.5 truncate text-sm font-semibold">{styleName(look.art_style_id)}</p>
              <Button
                type="button"
                look="quiet"
                size="sm"
                className="-ml-2.5"
                disabled={removeLook.isPending}
                onClick={() => removeLook.mutate(look.id)}
              >
                Remove
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form
        className="flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (chosen) draw.mutate({ id: avatar.id, artStyleId: chosen });
        }}
      >
        <div className="w-56">
          <Field label="Draw in">
            {(id) => (
              <Select id={id} value={chosen} onChange={(e) => setStyleId(e.target.value)}>
                {styles.data?.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
        <Button look="outline" disabled={draw.isPending || !chosen}>
          Draw
        </Button>
      </form>
    </Section>
  );
}

function NarratorForm({ id, form: saved, onClose }: Readonly<{ id?: number; form: Form; onClose: () => void }>) {
  const [form, setForm] = useState(saved);
  const [invented, setInvented] = useState(id !== undefined);
  const save = useSaveAvatar();
  const set = (patch: Partial<Form>) => setForm({ ...form, ...patch });

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(
      { id, form: { ...form, invented: true } },
      {
        onSuccess: () => {
          toast.success("Narrator saved. Draw it in an art style to use it.");
          onClose();
        },
      },
    );
  }

  return (
    <Section
      title={id ? "Edit narrator" : "New narrator"}
      intro="Looks you already drew stay the same, so a running series keeps its narrator."
    >
      <form onSubmit={submit} className="grid items-start gap-5 sm:grid-cols-2">
        <TextFields fields={FIELDS} values={form} onChange={set} />
        <Choice label="Age" value={form.age_range} options={AGES} onChange={(age_range) => set({ age_range })} />
        <Choice label="Voice and accent" value={form.voice} options={VOICES} onChange={(voice) => set({ voice })} />
        <Segmented label="Language" value={form.language} options={LANGUAGES} onChange={(language) => set({ language })} />
        <Field label={`Speaking pace: ${form.pace > 0 ? "+" : ""}${form.pace}%`}>
          {(fieldId) => (
            <input
              id={fieldId}
              type="range"
              min={-30}
              max={30}
              step={5}
              value={form.pace}
              onChange={(e) => set({ pace: Number(e.target.value) })}
              className="accent-accent h-10 w-full"
            />
          )}
        </Field>
        <div className="sm:col-span-2">
          <Switch
            checked={invented}
            onChange={setInvented}
            hint="Real people, also famous ones, need their consent and are not supported."
          >
            This is an invented character
          </Switch>
        </div>
        <div className="flex gap-2 sm:col-span-2">
          <Button disabled={save.isPending || !invented}>Save narrator</Button>
          <Button type="button" look="outline" onClick={onClose}>
            Cancel
          </Button>
        </div>
      </form>
    </Section>
  );
}
