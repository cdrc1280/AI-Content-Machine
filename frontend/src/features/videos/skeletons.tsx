import { Skeleton, SkeletonRows } from "@/shared/kit/skeleton";

const times = (count: number) => Array.from({ length: count }, (_, i) => i);

export const ReadySkeleton = () => (
  <div className="grid gap-5">
    {times(2).map((i) => (
      <div key={i} className="flex items-center gap-3">
        <Skeleton className="aspect-video w-24 shrink-0" />
        <div className="grid flex-1 gap-2">
          <Skeleton className="h-4" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      </div>
    ))}
  </div>
);

export const CardsSkeleton = () => (
  <div className="grid grid-cols-[repeat(auto-fill,minmax(min(17.5rem,100%),1fr))] gap-5">
    {times(8).map((i) => (
      <div key={i} className="surface overflow-hidden">
        <Skeleton className="aspect-video rounded-none!" />
        <div className="grid gap-3 p-4">
          <div className="grid h-[2.6rem] content-center gap-2">
            <Skeleton className="h-4" />
            <Skeleton className="h-4 w-2/3" />
          </div>
          <div className="flex h-5 items-center justify-between">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-4 w-20" />
          </div>
        </div>
      </div>
    ))}
  </div>
);

export const VideoSkeleton = ({ players }: Readonly<{ players: boolean }>) => (
  <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_20rem] 2xl:grid-cols-[minmax(0,1fr)_26rem]">
    <div className="grid content-start gap-5">
      {players && (
        <div className="surface grid gap-4 p-4 sm:grid-cols-[256fr_81fr]">
          <div className="grid gap-2">
            <Skeleton className="aspect-video" />
            <Skeleton className="my-0.5 h-4 w-28" />
          </div>
          <div className="grid content-start gap-2 max-sm:w-44">
            <Skeleton className="aspect-[9/16]" />
            <Skeleton className="my-0.5 h-4 w-28" />
          </div>
        </div>
      )}
      <div className="surface p-6">
        <Skeleton className="mb-6 h-5 w-24" />
        <SkeletonRows rows={4} />
      </div>
    </div>
    <div className="grid content-start gap-5">
      {times(2).map((i) => (
        <div key={i} className="surface p-6">
          <Skeleton className="mb-5 h-5 w-24" />
          <SkeletonRows rows={1} />
        </div>
      ))}
    </div>
  </div>
);
