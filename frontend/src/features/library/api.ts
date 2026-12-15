import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";

const DRAWING_MS = 4_000;
const isWaiting = (drawing?: Schemas["Drawing"] | null) => drawing?.status === "queued";

export const useArtStyles = () =>
  useQuery({
    queryKey: ["art-styles"],
    queryFn: () => unwrap(api.GET("/api/art-styles")),
    refetchInterval: ({ state }) => (state.data?.some((s) => isWaiting(s.preview)) ? DRAWING_MS : false),
  });

export const useAvatars = () =>
  useQuery({
    queryKey: ["avatars"],
    queryFn: () => unwrap(api.GET("/api/avatars")),
    refetchInterval: ({ state }) => (state.data?.some((a) => a.looks.some(isWaiting)) ? DRAWING_MS : false),
  });

export const useVoices = () => useQuery({ queryKey: ["voices"], queryFn: () => unwrap(api.GET("/api/voices")) });
export const useMusic = () => useQuery({ queryKey: ["music"], queryFn: () => unwrap(api.GET("/api/music")) });

/** A new `updated_at` gives a redrawn picture a new address. */
export const drawingUrl = (drawing: Schemas["Drawing"]) =>
  `/api/drawings/${drawing.id}.svg?v=${encodeURIComponent(drawing.updated_at)}`;

/** One write to the library. Everything in it can depend on everything else, so all lists reload. */
function useLibraryWrite<T>(write: (input: T) => Promise<unknown>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: write,
    onSuccess: () =>
      Promise.all(["art-styles", "avatars", "voices", "music"].map((key) => client.invalidateQueries({ queryKey: [key] }))),
  });
}

export const useSaveArtStyle = () =>
  useLibraryWrite(({ id, form }: { id?: number; form: Schemas["ArtStyleForm"] }) =>
    id
      ? unwrap(api.PUT("/api/art-styles/{art_style_id}", { params: { path: { art_style_id: id } }, body: form }))
      : unwrap(api.POST("/api/art-styles", { body: form })),
  );
export const useDeleteArtStyle = () =>
  useLibraryWrite((id: number) => unwrap(api.DELETE("/api/art-styles/{art_style_id}", { params: { path: { art_style_id: id } } })));
export const usePreviewArtStyle = () =>
  useLibraryWrite((id: number) => unwrap(api.POST("/api/art-styles/{art_style_id}/preview", { params: { path: { art_style_id: id } } })));

export const useSaveAvatar = () =>
  useLibraryWrite(({ id, form }: { id?: number; form: Schemas["AvatarForm"] }) =>
    id
      ? unwrap(api.PUT("/api/avatars/{avatar_id}", { params: { path: { avatar_id: id } }, body: form }))
      : unwrap(api.POST("/api/avatars", { body: form })),
  );
export const useDeleteAvatar = () =>
  useLibraryWrite((id: number) => unwrap(api.DELETE("/api/avatars/{avatar_id}", { params: { path: { avatar_id: id } } })));
export const useDrawAvatar = () =>
  useLibraryWrite(({ id, artStyleId }: { id: number; artStyleId: number }) =>
    unwrap(api.POST("/api/avatars/{avatar_id}/looks", { params: { path: { avatar_id: id } }, body: { art_style_id: artStyleId } })),
  );
export const useDeleteLook = () =>
  useLibraryWrite((id: number) => unwrap(api.DELETE("/api/looks/{drawing_id}", { params: { path: { drawing_id: id } } })));

export const useAddVoice = () =>
  useLibraryWrite((form: Schemas["VoiceForm"]) => unwrap(api.POST("/api/voices", { body: form })));
export const useDeleteVoice = () =>
  useLibraryWrite((id: number) => unwrap(api.DELETE("/api/voices/{voice_id}", { params: { path: { voice_id: id } } })));
export const useUploadVoiceFile = () =>
  useLibraryWrite(({ id, kind, file }: { id: number; kind: "sample" | "consent"; file: File }) =>
    unwrap(
      api.PUT("/api/voices/{voice_id}/files/{kind}", {
        params: { path: { voice_id: id, kind } },
        body: "",
        bodySerializer: () => file,
        headers: { "Content-Type": "application/octet-stream" },
      }),
    ),
  );

export const useSaveLicense = () =>
  useLibraryWrite(({ file, form }: { file: string; form: Schemas["LicenseForm"] }) =>
    unwrap(api.PUT("/api/music/license", { params: { query: { file } }, body: form })),
  );
