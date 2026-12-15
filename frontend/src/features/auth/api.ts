import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, unwrap } from "@/shared/api/client";

export const useAuth = () => useQuery({ queryKey: ["auth"], queryFn: () => unwrap(api.GET("/api/auth/state")) });

export function useSignIn(needsSetup: boolean) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (password: string) =>
      unwrap(api.POST(needsSetup ? "/api/auth/setup" : "/api/auth/login", { body: { password } })),
    onSuccess: () => client.invalidateQueries(),
  });
}

export function useSignOut() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/auth/logout")),
    onSuccess: () => {
      client.clear();
      window.location.assign("/");
    },
  });
}

export const useChangePassword = () =>
  useMutation({
    mutationFn: (body: { current: string; new: string }) => unwrap(api.PUT("/api/auth/password", { body })),
  });
