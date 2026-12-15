import { Field } from "@/shared/components/field";
import { Select } from "@/shared/kit/select";

type Props<T extends string> = Readonly<{
  label: string;
  hint?: string;
  value: T;
  options: Record<T, string>;
  onChange: (value: T) => void;
}>;

/** A labelled select for a fixed set of values. */
export const Choice = <T extends string>({ label, hint, value, options, onChange }: Props<T>) => (
  <Field label={label} hint={hint}>
    {(id) => (
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value as T)}>
        {Object.entries<string>(options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </Select>
    )}
  </Field>
);
