import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type Schemas, unwrap } from "@/shared/api/client";

export const useSchedule = () =>
  useQuery({ queryKey: ["schedule"], queryFn: () => unwrap(api.GET("/api/schedule")), refetchInterval: 30_000 });

export function useSaveSlots() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["Slot"][]) => unwrap(api.PUT("/api/schedule/slots", { body })),
    onSuccess: (saved) => client.setQueryData(["schedule"], saved),
  });
}
