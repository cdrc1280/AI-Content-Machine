import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isActive } from "@/features/videos/status";
import { api, type Schemas, unwrap } from "@/shared/api/client";

const BUSY_MS = 4_000;

export const useSeriesList = () =>
  useQuery({
    queryKey: ["series", "list"],
    queryFn: () => unwrap(api.GET("/api/series")),
    refetchInterval: ({ state }) => (state.data?.some((s) => s.status === "planning") ? BUSY_MS : false),
  });

export const useSeries = (id: number) =>
  useQuery({
    queryKey: ["series", "detail", id],
    queryFn: () => unwrap(api.GET("/api/series/{series_id}", { params: { path: { series_id: id } } })),
    refetchInterval: ({ state }) => {
      const s = state.data;
      return s?.status === "planning" || s?.episodes.some((e) => e.video_status && isActive(e.video_status)) ? BUSY_MS : false;
    },
  });

export function useAddSeries() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["NewSeries"]) => unwrap(api.POST("/api/series", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["series"] }),
  });
}

type Action =
  | { do: "plan" | "delete" }
  | { do: "bible"; bible: Schemas["Bible"] }
  | { do: "episode"; number: number; plan: Schemas["EpisodePlan"] }
  | { do: "make"; count: number; mode: Schemas["Mode"] };

export function useSeriesAction(id: number) {
  const client = useQueryClient();
  const params = { path: { series_id: id } };
  return useMutation({
    mutationFn: (action: Action) => {
      switch (action.do) {
        case "plan":
          return unwrap(api.POST("/api/series/{series_id}/plan", { params }));
        case "delete":
          return unwrap(api.DELETE("/api/series/{series_id}", { params }));
        case "bible":
          return unwrap(api.PUT("/api/series/{series_id}/bible", { params, body: action.bible }));
        case "episode":
          return unwrap(
            api.PUT("/api/series/{series_id}/episodes/{number}", {
              params: { path: { series_id: id, number: action.number } },
              body: action.plan,
            }),
          );
        case "make":
          return unwrap(api.POST("/api/series/{series_id}/videos", { params, body: { count: action.count, mode: action.mode } }));
      }
    },
    onSuccess: (_, action) => {
      if (action.do === "delete") client.removeQueries({ queryKey: ["series", "detail", id] });
      return Promise.all(["series", "videos"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    },
  });
}
