import type { ComponentProps } from "react";

const LOOK = {
  primary: "bg-accent text-on-accent enabled:hover:bg-accent-strong",
  outline: "border border-edge enabled:hover:bg-hover",
  quiet: "text-soft enabled:hover:bg-hover enabled:hover:text-ink",
  danger: "border border-danger text-danger enabled:hover:bg-danger enabled:hover:text-panel",
};

const SIZE = {
  sm: "h-8 gap-1.5 px-2.5 text-sm pointer-coarse:h-10",
  md: "h-10 gap-2 px-4",
  lg: "h-12 gap-2 px-6 text-base",
  icon: "size-8 pointer-coarse:size-10",
};

export type ButtonProps = ComponentProps<"button"> & { look?: keyof typeof LOOK; size?: keyof typeof SIZE; busy?: boolean };

/** Submits its form unless `type="button"` is set. `busy` blocks it and shows a spinner without changing its size. */
export function Button({
  look = "primary",
  size = "md",
  className = "",
  busy = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`rounded-control inline-flex shrink-0 items-center justify-center font-semibold whitespace-nowrap transition-colors disabled:cursor-not-allowed disabled:opacity-45 [&_svg]:size-4 [&_svg]:shrink-0 ${LOOK[look]} ${SIZE[size]} ${busy ? "relative disabled:opacity-100" : ""} ${className}`}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      {...props}
    >
      {busy ? <span className="contents text-transparent">{children}</span> : children}
      {busy && (
        <span aria-hidden className="absolute size-4 animate-spin rounded-full border-2 border-current border-r-transparent" />
      )}
    </button>
  );
}
