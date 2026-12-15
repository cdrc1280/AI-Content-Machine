import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";
import { squarePhoto } from "@/shared/lib/square-photo";

const KEY = ["profile"];
const DEVICES = ["devices"];

export const useProfile = () => useQuery({ queryKey: KEY, queryFn: () => unwrap(api.GET("/api/profile")), staleTime: Infinity });

export const photoUrl = (version: string) => `/api/profile/photo?v=${encodeURIComponent(version)}`;

export function useSaveProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ProfileForm"]) => unwrap(api.PUT("/api/profile", { body })),
    onSuccess: (saved) => client.setQueryData(KEY, saved),
  });
}

/** `null` removes the photo. */
export function useSavePhoto() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (file: File | null) => {
      if (!file) return unwrap(api.DELETE("/api/profile/photo"));
      const photo = await squarePhoto(file);
      return unwrap(
        api.PUT("/api/profile/photo", {
          body: photo as unknown as string, // OpenAPI has no Blob type
          bodySerializer: (body) => body,
          headers: { "Content-Type": "application/octet-stream" },
        }),
      );
    },
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export const useDevices = () => useQuery({ queryKey: DEVICES, queryFn: () => unwrap(api.GET("/api/auth/devices")) });

/** Signs out one device, or every other one. */
export function useSignOutDevices() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (device: number | "others") =>
      unwrap(
        device === "others"
          ? api.POST("/api/auth/devices/sign-out-others")
          : api.DELETE("/api/auth/devices/{device_id}", { params: { path: { device_id: device } } }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: DEVICES }),
  });
}
