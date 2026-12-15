import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";

export const useSettings = () =>
  useQuery({ queryKey: ["settings"], queryFn: () => unwrap(api.GET("/api/settings")), staleTime: Infinity });

export function useSaveSettings() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["AppSettings"]) => unwrap(api.PUT("/api/settings", { body })),
    onSuccess: (saved) => {
      client.setQueryData(["settings"], saved);
      return client.invalidateQueries({ queryKey: ["schedule"] });
    },
  });
}

export const useStyles = () =>
  useQuery({ queryKey: ["styles"], queryFn: () => unwrap(api.GET("/api/system/styles")), staleTime: Infinity });

export const useFormats = () =>
  useQuery({ queryKey: ["formats"], queryFn: () => unwrap(api.GET("/api/system/formats")), staleTime: Infinity });

export const useSystem = () =>
  useQuery({ queryKey: ["system"], queryFn: () => unwrap(api.GET("/api/system")), refetchInterval: 15_000 });

export function useClearCache() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/system/clear-cache")),
    onSuccess: () => client.invalidateQueries({ queryKey: ["system"] }),
  });
}
