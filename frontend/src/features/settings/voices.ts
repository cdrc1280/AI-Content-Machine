import type { Schemas } from "@/shared/api/client";

export const VOICES: Record<Schemas["AvatarForm"]["voice"], string> = {
  "en-US-JennyNeural": "Jenny (US, female)",
  "en-US-GuyNeural": "Guy (US, male)",
  "en-GB-SoniaNeural": "Sonia (UK, female)",
  "en-GB-RyanNeural": "Ryan (UK, male)",
  "fil-PH-BlessicaNeural": "Blessica (Filipino, female)",
  "fil-PH-AngeloNeural": "Angelo (Filipino, male)",
};

export const LANGUAGES = (["English", "Filipino", "Taglish"] as const).map((value) => ({ value, label: value }));
