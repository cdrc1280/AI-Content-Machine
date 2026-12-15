import { Fragment, type ReactNode, useId } from "react";
import { Tooltip } from "./tooltip";

type Props<T extends string | number> = Readonly<{
  label: string;
  hideLabel?: boolean;
  value: T;
  options: readonly { value: T; label: string; icon?: ReactNode }[];
  onChange: (value: T) => void;
}>;

/** Pick one of a few short options. An option with an icon shows only the icon. */
export function Segmented<T extends string | number>({ label, hideLabel, value, options, onChange }: Props<T>) {
  const name = useId();
  return (
    <fieldset className="min-w-0">
      <legend className={hideLabel ? "sr-only" : "mb-1.5 text-sm font-semibold"}>{label}</legend>
      <div data-value="" className="bg-well border-line rounded-control flex h-10 gap-0.5 border p-0.5">
        {options.map((option) => {
          const choice = (
            <label className="text-soft hover:text-ink has-checked:bg-panel has-checked:text-accent has-checked:ring-edge has-focus-visible:outline-accent grid min-w-9 flex-1 cursor-pointer place-items-center rounded-[4px] px-2 font-medium whitespace-nowrap has-checked:ring-1 has-focus-visible:outline-2 has-focus-visible:outline-offset-1 [&_svg]:size-4">
              <input
                type="radio"
                name={name}
                className="sr-only"
                checked={value === option.value}
                onChange={() => onChange(option.value)}
              />
              {option.icon}
              <span className={option.icon ? "sr-only" : ""}>{option.label}</span>
            </label>
          );
          return option.icon ? (
            <Tooltip key={option.value} label={option.label}>
              {choice}
            </Tooltip>
          ) : (
            <Fragment key={option.value}>{choice}</Fragment>
          );
        })}
      </div>
    </fieldset>
  );
}
