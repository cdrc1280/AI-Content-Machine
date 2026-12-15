import { useState } from "react";
import type { Schemas } from "@/shared/api/client";
import { fileUrl } from "./api";

type Props = Readonly<{ video: Schemas["VideoSummary"]; className?: string; children?: React.ReactNode }>;

/** Keeps its shape and pulses until the picture is there. `children` shows when the video has no files. */
export function Thumbnail({ video, className = "", children }: Props) {
  const [loaded, setLoaded] = useState(false);
  return (
    <span
      className={`bg-well text-soft grid aspect-video place-items-center overflow-hidden ${video.has_files && !loaded ? "skeleton" : ""} ${className}`}
    >
      {video.has_files ? (
        <img
          src={fileUrl(video.id, "thumbnail")}
          alt=""
          loading="lazy"
          onLoad={() => setLoaded(true)}
          onError={() => setLoaded(true)}
          className={`size-full object-cover transition-opacity duration-200 ${loaded ? "" : "opacity-0"}`}
        />
      ) : (
        children
      )}
    </span>
  );
}
