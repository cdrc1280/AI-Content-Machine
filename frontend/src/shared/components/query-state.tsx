import type { UseQueryResult } from "@tanstack/react-query";
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { lastHeight, rememberHeight } from "@/shared/lib/heights";
import { Button } from "@/shared/kit/button";
import { Loading } from "@/shared/kit/skeleton";

type Props<T> = Readonly<{
  query: UseQueryResult<T>;
  /** The shape of the content. For a form, the form itself inside `Ghost`. */
  skeleton: ReactNode;
  /** For content whose length is not known before it loads: a name under which its last height is kept and reserved. */
  remember?: string;
  /** Keeps the skeleton until something else the content shows has loaded too. */
  waitFor?: boolean;
  children: (data: T) => ReactNode;
}>;

/** Shows loading and error states the same way everywhere. */
export function QueryState<T>({ query, skeleton, remember, waitFor, children }: Props<T>) {
  if (query.data !== undefined && !waitFor) {
    const content = children(query.data);
    if (!remember) return content;
    return (
      <Measured name={remember} updatedAt={query.dataUpdatedAt}>
        {content}
      </Measured>
    );
  }
  if (query.error && query.data === undefined) {
    return (
      <div role="alert" className="surface p-5">
        <p className="font-semibold">This could not be loaded</p>
        <p className="text-soft mt-0.5 mb-4">{query.error.message}</p>
        <Button type="button" look="outline" size="sm" busy={query.isFetching} onClick={() => void query.refetch()}>
          Try again
        </Button>
      </div>
    );
  }
  return <Loading height={remember ? lastHeight(remember) : undefined}>{skeleton}</Loading>;
}

type MeasuredProps = Readonly<{ name: string; updatedAt: number; children: ReactNode }>;

function Measured({ name, updatedAt, children }: MeasuredProps) {
  const box = useRef<HTMLDivElement>(null);
  // Only when data arrives: what the owner opens or resizes afterwards is not there on the next visit.
  useLayoutEffect(() => {
    let gone = false;
    // Text wraps differently until the font is there.
    void document.fonts.ready.then(() => {
      if (!gone && box.current) rememberHeight(name, box.current.getBoundingClientRect().height);
    });
    return () => {
      gone = true;
    };
  }, [name, updatedAt]);
  return <div ref={box}>{children}</div>;
}
