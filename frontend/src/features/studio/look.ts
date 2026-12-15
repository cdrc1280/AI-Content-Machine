import type { Schemas } from "@/shared/api/client";

/** What a video or series looks and lasts like. */
export type Look = {
  style_id: string;
  format: Schemas["Format"];
  duration: number;
  art_style_id: number | null;
  avatar_look_id: number | null;
};

export const FIRST_LOOK: Look = { style_id: "", format: "standard", duration: 60, art_style_id: null, avatar_look_id: null };
