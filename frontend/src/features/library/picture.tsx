import type { Schemas } from "@/shared/api/client";
import { drawingUrl } from "./api";

type Props = Readonly<{ drawing?: Schemas["Drawing"] | null; alt: string; empty: string; className: string }>;

/** A drawing, or what is happening to it. */
export function Picture({ drawing, alt, empty, className }: Props) {
  const box = `${className} bg-well text-soft rounded-control grid place-items-center overflow-hidden text-center text-sm`;
  if (drawing?.status === "done") return <img src={drawingUrl(drawing)} alt={alt} className={`${box} object-contain`} />;
  return (
    <p className={`${box} p-3 text-balance`} role={drawing ? "status" : undefined}>
      {drawing?.status === "queued" ? <span className="animate-pulse">Drawing…</span> : (drawing?.error ?? empty)}
    </p>
  );
}
