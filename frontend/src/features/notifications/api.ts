import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";

const NOTICES = ["notices"];
const PREFERENCES = ["notice-preferences"];
const TELEGRAM = ["telegram"];

export const useNotices = () =>
  useQuery({ queryKey: NOTICES, queryFn: () => unwrap(api.GET("/api/notifications")), refetchInterval: 10_000 });

export function useMarkRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (up_to: number) => unwrap(api.POST("/api/notifications/read", { params: { query: { up_to } } })),
    onSuccess: () => client.invalidateQueries({ queryKey: NOTICES }),
  });
}

export function useClearNotices() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/notifications")),
    onSuccess: () => client.invalidateQueries({ queryKey: NOTICES }),
  });
}

export const usePreferences = () =>
  useQuery({ queryKey: PREFERENCES, queryFn: () => unwrap(api.GET("/api/notifications/preferences")) });

export function useSavePreferences() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["Preferences"]) => unwrap(api.PUT("/api/notifications/preferences", { body })),
    onSuccess: (saved) => client.setQueryData(PREFERENCES, saved),
  });
}

export const useTelegram = () => useQuery({ queryKey: TELEGRAM, queryFn: () => unwrap(api.GET("/api/notifications/telegram")) });

export const useStartTelegram = () =>
  useMutation({
    mutationFn: (token: string) => unwrap(api.POST("/api/notifications/telegram/connect", { body: { token } })),
  });

export function useFinishTelegram() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/notifications/telegram/finish")),
    onSuccess: () => client.invalidateQueries({ queryKey: TELEGRAM }),
  });
}

export const useTestTelegram = () => useMutation({ mutationFn: () => unwrap(api.POST("/api/notifications/telegram/test")) });

export function useDisconnectTelegram() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/notifications/telegram")),
    onSuccess: () => client.invalidateQueries({ queryKey: TELEGRAM }),
  });
}
