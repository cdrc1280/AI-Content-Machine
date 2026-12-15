import { ChevronDown } from "lucide-react";
import type { ComponentProps } from "react";
import { CONTROL } from "./input";

/** The browser's own select, so keyboard, search by typing and phone pickers keep working. */
export const Select = ({ className = "", ...props }: ComponentProps<"select">) => (
  <span className={`relative block ${className}`}>
    <select className={`select ${CONTROL} h-10 truncate pr-9`} {...props} />
    <ChevronDown aria-hidden className="text-soft pointer-events-none absolute top-3 right-3 size-4" />
  </span>
);
