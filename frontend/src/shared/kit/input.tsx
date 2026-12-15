import type { ComponentProps } from "react";

// 16px on phones stops iOS from zooming in on focus.
export const CONTROL =
  "bg-well border-edge rounded-control w-full min-w-0 border px-3 text-base transition-colors placeholder:text-soft hover:border-ink focus-visible:border-accent disabled:cursor-not-allowed disabled:opacity-50 sm:text-[0.9375rem]";

export const Input = ({ className = "", ...props }: ComponentProps<"input">) => (
  <input className={`${CONTROL} h-10 ${className}`} {...props} />
);

export const Textarea = ({ className = "", ...props }: ComponentProps<"textarea">) => (
  <textarea className={`${CONTROL} field-sizing-content resize-y py-2.5 ${className}`} {...props} />
);
