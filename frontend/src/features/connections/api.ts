import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";

const KEY = ["connections"];
export type Service = "pexels" | "pixabay" | "youtube" | "facebook" | "tiktok";

export const useConnections = () => useQuery({ queryKey: KEY, queryFn: () => unwrap(api.GET("/api/connections")) });

export const hasStockKey = (state: Schemas["Connections"]) =>
  state.saved.includes("pexels_api_key") || state.saved.includes("pixabay_api_key");

export function useSaveSecret() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ name, value }: { name: Schemas["Secret"]; value: string }) =>
      unwrap(api.PUT("/api/connections/secrets/{name}", { params: { path: { name } }, body: { value } })),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export const useTestConnection = () =>
  useMutation({
    mutationFn: (service: Service) => unwrap(api.POST("/api/connections/{service}/test", { params: { path: { service } } })),
  });

/** Opens the platform's own approval page. */
export const useStartConsent = () =>
  useMutation({
    mutationFn: (platform: "youtube" | "tiktok") =>
      unwrap(platform === "youtube" ? api.POST("/api/connections/youtube/connect") : api.POST("/api/connections/tiktok/connect")),
    onSuccess: ({ url }, platform) => {
      if (platform === "youtube") window.location.assign(url);
      else window.open(url, "_blank", "noopener");
    },
  });

export function useFinish() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ platform, value }: { platform: "facebook" | "tiktok"; value: string }) =>
      unwrap(
        platform === "facebook"
          ? api.POST("/api/connections/facebook/connect", { body: { value } })
          : api.POST("/api/connections/tiktok/finish", { body: { value } }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
