import { Field } from "@/shared/components/field";
import { Input } from "@/shared/kit/input";

type Props<K extends string> = Readonly<{
  fields: readonly { key: K; label: string; hint?: string; optional?: boolean }[];
  values: Record<K, string>;
  onChange: (patch: Partial<Record<K, string>>) => void;
}>;

/** A run of one-line text inputs. */
export const TextFields = <K extends string>({ fields, values, onChange }: Props<K>) =>
  fields.map(({ key, label, hint, optional }) => (
    <Field key={key} label={label} hint={hint}>
      {(id) => (
        <Input
          id={id}
          required={!optional}
          maxLength={300}
          value={values[key]}
          onChange={(e) => onChange({ [key]: e.target.value } as Partial<Record<K, string>>)}
        />
      )}
    </Field>
  ));
