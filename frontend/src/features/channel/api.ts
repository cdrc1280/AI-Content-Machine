import { useQuery } from "@tanstack/react-query";
import { api, unwrap } from "@/shared/api/client";

export const useChannel = () => useQuery({ queryKey: ["channel"], queryFn: () => unwrap(api.GET("/api/channel")) });
export const useCosts = () => useQuery({ queryKey: ["costs"], queryFn: () => unwrap(api.GET("/api/costs")) });
