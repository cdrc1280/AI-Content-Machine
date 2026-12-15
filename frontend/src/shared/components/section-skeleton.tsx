import { Skeleton, SkeletonRows } from "@/shared/kit/skeleton";

/** A section whose content is not there yet. */
export const SectionSkeleton = ({ rows }: Readonly<{ rows: number }>) => (
  <div className="surface p-5 md:p-6">
    <Skeleton className="mb-6 h-5 w-32" />
    <SkeletonRows rows={rows} />
  </div>
);
