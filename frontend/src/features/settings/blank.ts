import type { Schemas } from "@/shared/api/client";

/** Stand-in values for the forms inside `Ghost`. Never shown and never saved. */
export const BLANK_SETTINGS: Required<Schemas["AppSettings"]> = {
  claude_model: "sonnet",
  language: "English",
  voice: "en-US-JennyNeural",
  music_volume: 0.1,
  targets: [],
  youtube_privacy: "public",
  delete_after_publish: false,
  burn_captions: true,
  review_first_videos: true,
  budget_cap_usd: 5,
  token_budget: 400_000,
  keep_work_days: 7,
  schedule_enabled: false,
  create_when_empty: false,
  timezone: "UTC",
};
