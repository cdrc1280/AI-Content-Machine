import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Button } from "@/shared/kit/button";
import { Skeleton } from "@/shared/kit/skeleton";
import { Tooltip } from "@/shared/kit/tooltip";
import { useArtStyles, useDeleteArtStyle, usePreviewArtStyle, useSaveArtStyle } from "./api";
import { Picture } from "./picture";
import { TextFields } from "./text-fields";

type Form = Schemas["ArtStyleForm"];

const FIELDS = [
  { key: "name", label: "Name" },
  { key: "technique", label: "Technique", hint: "Describe traits, not an artist or studio." },
  { key: "line_weight", label: "Line weight" },
  { key: "lighting", label: "Lighting" },
  { key: "framing", label: "Camera framing" },
  { key: "background", label: "Background" },
] as const;

const EMPTY: Form = {
  name: "",
  technique: "",
  palette: ["#1f2d3d", "#3f88c5", "#ffba08", "#d00000", "#f4f4f0"],
  line_weight: "",
  lighting: "",
  framing: "",
  background: "",
};

export function StylesTab() {
  const styles = useArtStyles();
  const [editing, setEditing] = useState<{ id?: number; form: Form } | null>(null);
  if (editing) return <StyleForm key={editing.id ?? "new"} {...editing} onClose={() => setEditing(null)} />;
  return (
    <QueryState query={styles} remember="styles-tab-styles" skeleton={<StylesSkeleton />}>
      {(list) => (
        <>
          <Button type="button" className="mb-5" onClick={() => setEditing({ form: EMPTY })}>
            New art style
          </Button>
          <ul className="grid gap-5 grid-cols-[repeat(auto-fill,minmax(min(19rem,100%),1fr))]">
            {list.map((style) => (
              <StyleCard key={style.id} style={style} onEdit={() => setEditing({ id: style.id, form: toForm(style) })} />
            ))}
          </ul>
        </>
      )}
    </QueryState>
  );
}

const StylesSkeleton = () => (
  <>
    <Skeleton className="mb-5 h-10 w-36" />
    <div className="grid gap-5 grid-cols-[repeat(auto-fill,minmax(min(19rem,100%),1fr))]">
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="surface grid gap-4 p-4">
          <Skeleton className="aspect-video" />
          <div className="grid gap-2.5">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="h-4" />
            <Skeleton className="h-5" />
          </div>
          <Skeleton className="h-8 w-32" />
        </div>
      ))}
    </div>
  </>
);

const toForm = (s: Schemas["ArtStyle"]): Form => ({
  name: s.name,
  technique: s.technique,
  palette: s.palette,
  line_weight: s.line_weight,
  lighting: s.lighting,
  framing: s.framing,
  background: s.background,
});

function StyleCard({ style, onEdit }: Readonly<{ style: Schemas["ArtStyle"]; onEdit: () => void }>) {
  const preview = usePreviewArtStyle();
  const remove = useDeleteArtStyle();
  const waiting = style.preview?.status === "queued";
  return (
    <li className="surface flex flex-col gap-4 p-4">
      <Picture
        drawing={style.preview}
        alt={`Sample scene in ${style.name}`}
        empty="No preview yet"
        className="aspect-video w-full"
      />
      <div className="flex-1">
        <h2 className="font-bold">{style.name}</h2>
        <p className="text-soft mt-1 text-sm">{style.technique}</p>
        <ul aria-label="Palette" className="mt-3 flex gap-1">
          {style.palette.map((color, i) => (
            <li key={`${color}-${i}`} className="flex-1">
              <Tooltip label={color}>
                <span role="img" aria-label={color} className="block h-5 rounded-[3px] border" style={{ background: color }} />
              </Tooltip>
            </li>
          ))}
        </ul>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          look="outline"
          size="sm"
          disabled={waiting || preview.isPending}
          onClick={() => preview.mutate(style.id)}
        >
          {style.preview ? "Draw again" : "Draw preview"}
        </Button>
        <Button type="button" look="quiet" size="sm" onClick={onEdit}>
          Edit
        </Button>
        <ConfirmButton
          look="danger"
          size="sm"
          title={`Delete ${style.name}?`}
          description="Its preview and the narrators drawn in it go too. Finished videos stay as they are."
          confirm="Delete style"
          disabled={remove.isPending}
          onConfirm={() => remove.mutate(style.id)}
        >
          Delete
        </ConfirmButton>
      </div>
    </li>
  );
}

function StyleForm({ id, form: saved, onClose }: Readonly<{ id?: number; form: Form; onClose: () => void }>) {
  const [form, setForm] = useState(saved);
  const save = useSaveArtStyle();

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(
      { id, form },
      {
        onSuccess: () => {
          toast.success("Art style saved. Its preview is being drawn.");
          onClose();
        },
      },
    );
  }

  return (
    <Section
      title={id ? "Edit art style" : "New art style"}
      intro="Saving draws the preview again, and every narrator that uses this style."
    >
      <form onSubmit={submit} className="grid gap-5 sm:grid-cols-2">
        <TextFields fields={FIELDS} values={form} onChange={(patch) => setForm({ ...form, ...patch })} />
        <fieldset className="sm:col-span-2">
          <legend className="mb-1.5 text-sm font-semibold">Palette</legend>
          <div className="flex flex-wrap gap-2">
            {form.palette.map((color, i) => (
              <input
                key={i}
                type="color"
                aria-label={`Colour ${i + 1}`}
                value={color}
                onChange={(e) => setForm({ ...form, palette: form.palette.map((c, n) => (n === i ? e.target.value : c)) })}
                className="border-edge rounded-control h-10 w-14 border"
              />
            ))}
          </div>
        </fieldset>
        <div className="flex gap-2 sm:col-span-2">
          <Button busy={save.isPending}>Save art style</Button>
          <Button type="button" look="outline" onClick={onClose}>
            Cancel
          </Button>
        </div>
      </form>
    </Section>
  );
}
