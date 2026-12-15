import { type ReactNode, useId } from "react";

type Props = Readonly<{ label: ReactNode; hint?: ReactNode; children: (id: string) => ReactNode }>;

export function Field({ label, hint, children }: Props) {
  const id = useId();
  return (
    <div className="grid min-w-0 grid-cols-1 content-start gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      {children(id)}
      {hint && <p className="text-soft text-sm">{hint}</p>}
    </div>
  );
}
