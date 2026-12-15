import { Bell as BellIcon } from "lucide-react";
import { type ToggleEvent, useId, useRef } from "react";
import { Link } from "react-router";
import type { Schemas } from "@/shared/api/client";
import { QueryState } from "@/shared/components/query-state";
import { RelativeTime } from "@/shared/components/relative-time";
import { Button } from "@/shared/kit/button";
import { Skeleton } from "@/shared/kit/skeleton";
import { Tooltip } from "@/shared/kit/tooltip";
import { useClearNotices, useMarkRead, useNotices } from "./api";

const TONE: Record<Schemas["NoticeKind"], string> = {
  ready: "bg-accent",
  live: "bg-live",
  upload_problem: "bg-caution",
  failed: "bg-danger",
  slot_empty: "bg-caution",
};

export function Bell({ look }: Readonly<{ look: "row" | "icon" }>) {
  const notices = useNotices();
  const markRead = useMarkRead();
  const clear = useClearNotices();
  const panel = useRef<HTMLDivElement>(null);
  const id = useId();
  const unread = notices.data?.unread ?? 0;
  const close = () => panel.current?.hidePopover();

  // Marked as read on closing, so new ones stay highlighted while the list is open.
  function toggled(event: ToggleEvent) {
    const newest = notices.data?.items[0];
    if (event.newState === "closed" && newest && unread > 0) markRead.mutate(newest.id);
  }

  const button = (
    <button
      type="button"
      popoverTarget={id}
      aria-label={unread ? `Notifications, ${unread} new` : "Notifications"}
      className={`text-soft hover:bg-hover hover:text-ink rounded-control flex h-9 shrink-0 items-center font-medium transition-colors ${look === "icon" ? "w-10 justify-center" : "w-full gap-3 px-2.5"}`}
    >
      <span className="relative">
        <BellIcon aria-hidden className="size-[1.125rem]" />
        {look === "icon" && unread > 0 && (
          <span className="bg-danger ring-panel absolute -top-0.5 -right-0.5 size-2 rounded-full ring-2" />
        )}
      </span>
      {look === "row" && "Notifications"}
      {look === "row" && unread > 0 && (
        <span className="bg-danger text-panel ml-auto min-w-5 rounded-[4px] px-1.5 text-center text-xs leading-5 font-semibold tabular-nums">
          {unread > 99 ? "99+" : unread}
        </span>
      )}
    </button>
  );

  return (
    <>
      {look === "icon" ? (
        <Tooltip side="right" label={unread ? `${unread} new notifications` : "Notifications"}>
          {button}
        </Tooltip>
      ) : (
        button
      )}
      <div
        ref={panel}
        id={id}
        popover="auto"
        role="dialog"
        aria-label="Notifications"
        onToggle={toggled}
        className="bg-panel text-ink rounded-panel shadow-float fixed inset-auto top-15 right-3 left-3 m-0 max-h-[min(36rem,calc(100dvh-9rem))] w-auto overflow-y-auto border p-0 md:top-auto md:right-auto md:bottom-4 md:left-[calc(var(--sidebar)+0.5rem)] md:max-h-[min(36rem,calc(100dvh-2rem))] md:w-96"
      >
        <div className="bg-panel sticky top-0 flex items-center justify-between gap-2 border-b py-2.5 pr-2.5 pl-4">
          <h2 className="font-bold">Notifications</h2>
          {!!notices.data?.items.length && (
            <Button type="button" look="quiet" size="sm" disabled={clear.isPending} onClick={() => clear.mutate()}>
              Clear all
            </Button>
          )}
        </div>
        <QueryState
          query={notices}
          skeleton={
            <div className="grid gap-2 p-4">
              <Skeleton className="h-4 w-1/2" />
              <Skeleton className="h-4 w-4/5" />
            </div>
          }
        >
          {({ items }) =>
            items.length === 0 ? (
              <p className="text-soft p-4">Nothing new. Finished videos, posts and problems show up here.</p>
            ) : (
              <ul className="divide-y">
                {items.map((notice) => (
                  <li key={notice.id} className={`relative py-3 pr-4 pl-7 ${notice.read ? "" : "bg-accent/8"}`}>
                    <span aria-hidden className={`absolute top-4.5 left-3.5 h-3 w-1 rounded-[1px] ${TONE[notice.kind]}`} />
                    {notice.video_id ? (
                      <Link
                        to={`/videos/${notice.video_id}`}
                        onClick={close}
                        className="font-semibold underline-offset-4 hover:underline"
                      >
                        {notice.title}
                      </Link>
                    ) : (
                      <p className="font-semibold">{notice.title}</p>
                    )}
                    <p className="text-sm break-words whitespace-pre-line">{notice.body}</p>
                    <RelativeTime iso={notice.created_at} className="text-soft text-sm" />
                  </li>
                ))}
              </ul>
            )
          }
        </QueryState>
        <Link
          to="/profile/notifications"
          onClick={close}
          className="text-accent bg-panel sticky bottom-0 block border-t px-4 py-3 text-sm font-semibold -outline-offset-2"
        >
          Notification settings
        </Link>
      </div>
    </>
  );
}
