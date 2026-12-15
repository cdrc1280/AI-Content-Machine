import { useArtStyles, useAvatars } from "@/features/library/api";
import { useFormats, useStyles } from "@/features/settings/api";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Segmented } from "@/shared/kit/segmented";
import { Select } from "@/shared/kit/select";
import type { Look } from "./look";

const FORMATS: Record<Schemas["Format"], string> = {
  standard: "Wide and vertical",
  short: "Vertical only (Shorts, TikTok, Reels)",
  long: "Long video with chapters",
  film: "Film with many chapters",
};

const length = (seconds: number) => (seconds < 120 ? `${seconds} s` : `${seconds / 60} min`);

type Props = Readonly<{ value: Look; onChange: (value: Look) => void }>;

/** Format, length, pictures and narrator. Shared by single videos and series. */
export function FormatFields({ value, onChange }: Props) {
  const formats = useFormats();
  const styles = useStyles();
  const artStyles = useArtStyles();
  const avatars = useAvatars();
  const format = formats.data?.find((f) => f.id === value.format);
  const looks = (avatars.data ?? []).flatMap((a) =>
    a.looks.filter((l) => l.art_style_id === value.art_style_id && l.status === "done").map((l) => ({ id: l.id, name: a.name })),
  );
  const style = styles.data?.find((s) => s.id === value.style_id);

  return (
    <div className="grid gap-5 sm:grid-cols-2">
      <Field label="Format">
        {(id) => (
          <Select
            id={id}
            value={value.format}
            onChange={(e) => {
              const next = formats.data?.find((f) => f.id === e.target.value);
              if (next)
                onChange({
                  ...value,
                  format: next.id,
                  duration: next.durations[Math.floor(next.durations.length / 2)] ?? value.duration,
                });
            }}
          >
            {formats.data?.map((f) => (
              <option key={f.id} value={f.id}>
                {FORMATS[f.id]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Segmented
        label="Length"
        value={value.duration}
        options={(format?.durations ?? [value.duration]).map((d) => ({ value: d, label: length(d) }))}
        onChange={(duration) => onChange({ ...value, duration })}
      />
      <Field label="Mood" hint={style?.description}>
        {(id) => (
          <Select id={id} value={value.style_id} onChange={(e) => onChange({ ...value, style_id: e.target.value })}>
            {styles.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field
        label="Pictures"
        hint={
          value.art_style_id
            ? "Claude draws every scene. Slower, and uses more of your plan."
            : "Real footage from Pexels and Pixabay."
        }
      >
        {(id) => (
          <Select
            id={id}
            value={value.art_style_id ?? ""}
            onChange={(e) => onChange({ ...value, art_style_id: Number(e.target.value) || null, avatar_look_id: null })}
          >
            <option value="">Stock footage</option>
            {artStyles.data?.map((s) => (
              <option key={s.id} value={s.id}>
                Drawn: {s.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
      {value.art_style_id !== null && (
        <Field
          label="Narrator"
          hint={
            looks.length === 0
              ? "None is drawn in this art style yet. Draw one in the Library."
              : "Its voice and language replace the ones in Settings."
          }
        >
          {(id) => (
            <Select
              id={id}
              value={value.avatar_look_id ?? ""}
              onChange={(e) => onChange({ ...value, avatar_look_id: Number(e.target.value) || null })}
            >
              <option value="">Voice only</option>
              {looks.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      )}
    </div>
  );
}
