import type { ReactNode } from "react";

type Props = Readonly<{
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  hint?: string;
  children: ReactNode;
}>;

export function Switch({ checked, onChange, disabled, hint, children }: Props) {
  return (
    <label className="flex cursor-pointer items-start gap-3 has-disabled:cursor-wait">
      <input
        type="checkbox"
        role="switch"
        className="peer sr-only"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span
        aria-hidden
        data-value=""
        className="border-edge bg-well peer-checked:border-accent peer-checked:bg-accent peer-focus-visible:outline-accent after:bg-edge peer-checked:after:bg-on-accent mt-px h-5.5 w-9.5 shrink-0 rounded-control border p-[3px] transition-colors peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 after:block after:h-full after:w-3.5 after:rounded-[2px] after:transition-transform peer-checked:after:translate-x-4"
      />
      <span>
        <span className="block font-medium">{children}</span>
        {hint && <span className="text-soft block text-sm">{hint}</span>}
      </span>
    </label>
  );
}
