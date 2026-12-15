import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";
import { isActive } from "./status";

const BUSY_MS = 2_000;
const IDLE_MS = 15_000;
export const PAGE_SIZE = 24;

export const useVideos = (status: Schemas["VideoStatus"] | undefined, offset: number) =>
  useQuery({
    queryKey: ["videos", "list", status, offset],
    queryFn: () => unwrap(api.GET("/api/videos", { params: { query: { status, offset, limit: PAGE_SIZE } } })),
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) => {
      const page = state.data;
      const busy = page?.videos.some((v) => isActive(v.status)) || page?.pending_batches.some((b) => b.status === "queued");
      return busy ? BUSY_MS : IDLE_MS;
    },
  });

export const useVideo = (id: number) =>
  useQuery({
    queryKey: ["videos", "detail", id],
    queryFn: () => unwrap(api.GET("/api/videos/{video_id}", { params: { path: { video_id: id } } })),
    refetchInterval: ({ state }) => (state.data && isActive(state.data.status) ? BUSY_MS : IDLE_MS),
  });

/** What the lists already know about a video, to show while its details load. */
export function useKnownVideo(id: number) {
  const lists = useQueryClient().getQueriesData<Schemas["VideoPage"]>({ queryKey: ["videos", "list"] });
  return lists.flatMap(([, page]) => page?.videos ?? []).find((video) => video.id === id);
}

type Action =
  { do: "cancel" | "schedule" | "publish" | "delete" | "rewrite" | "accept"; id: number }
  | { do: "source"; id: number; claimId: number; url: string }
  | { do: "budget"; id: number; capUsd: number }
  | { do: "tokens"; id: number; tokens: number }
  | { do: "thumbnail"; id: number; number: number }
  | { do: "text"; id: number; text: Schemas["Metadata"] } | { do: "retry"; id: number; includeUnverified: boolean };

function run(action: Action) {
  const params = { path: { video_id: action.id } };
  switch (action.do) {
    case "cancel":
      return unwrap(api.POST("/api/videos/{video_id}/cancel", { params }));
    case "schedule":
      return unwrap(api.POST("/api/videos/{video_id}/schedule", { params }));
    case "publish":
      return unwrap(api.POST("/api/videos/{video_id}/publish", { params }));
    case "delete":
      return unwrap(api.DELETE("/api/videos/{video_id}", { params }));
    case "rewrite":
      return unwrap(api.POST("/api/videos/{video_id}/rewrite", { params }));
    case "accept":
      return unwrap(api.POST("/api/videos/{video_id}/accept", { params }));
    case "source":
      return unwrap(
        api.POST("/api/videos/{video_id}/claims/{claim_id}/source", {
          params: { path: { video_id: action.id, claim_id: action.claimId } },
          body: { url: action.url },
        }),
      );
    case "budget":
      return unwrap(api.PUT("/api/videos/{video_id}/budget", { params, body: { cap_usd: action.capUsd } }));
    case "tokens":
      return unwrap(api.PUT("/api/videos/{video_id}/tokens", { params, body: { tokens: action.tokens } }));
    case "thumbnail":
      return unwrap(api.PUT("/api/videos/{video_id}/thumbnail", { params, body: { number: action.number } }));
    case "text":
      return unwrap(api.PUT("/api/videos/{video_id}/metadata", { params, body: action.text }));
    case "retry":
      return unwrap(api.POST("/api/videos/{video_id}/retry", { params, body: { include_unverified: action.includeUnverified } }));
  }
}

export function useVideoAction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: run,
    onSuccess: (_, action) => {
      if (action.do === "delete") client.removeQueries({ queryKey: ["videos", "detail", action.id] });
      return client.invalidateQueries({ queryKey: ["videos"] });
    },
  });
}

export function useDeleteBatch() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => unwrap(api.DELETE("/api/batches/{batch_id}", { params: { path: { batch_id: id } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["videos"] }),
  });
}

export function useCreateBatch() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["NewBatch"]) => unwrap(api.POST("/api/batches", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["videos"] }),
  });
}

export const fileUrl = (id: number, kind: "landscape" | "portrait" | "thumbnail" | `thumbnail-${number}`) => `/api/videos/${id}/files/${kind}`;
