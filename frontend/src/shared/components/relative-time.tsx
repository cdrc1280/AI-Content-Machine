import { Tooltip } from "@/shared/kit/tooltip";
import { formatDateTime, formatRelative } from "@/shared/lib/format";

/** "5 minutes ago", with the exact time in a tooltip. */
export const RelativeTime = ({ iso, className }: Readonly<{ iso: string; className?: string }>) => (
  <Tooltip label={formatDateTime(iso)}>
    <time dateTime={iso} className={className}>
      {formatRelative(iso)}
    </time>
  </Tooltip>
);
