import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiException } from "@/services/api";
import { fetchMe, logout as logoutApi, type User } from "./api";

export function useAuth() {
  const query = useQuery({
    queryKey: ["auth", "me"],
    queryFn: fetchMe,
    retry: (count, err) => !(err instanceof ApiException && err.status === 401) && count < 2,
    staleTime: 5 * 60_000,
  });

  const isUnauthenticated =
    query.isError && query.error instanceof ApiException && query.error.status === 401;

  return {
    user: query.data as User | undefined,
    isLoading: query.isLoading,
    isAuthenticated: !!query.data,
    isUnauthenticated,
  };
}

export function useLogout() {
  const qc = useQueryClient();
  return async () => {
    await logoutApi();
    qc.setQueryData(["auth", "me"], undefined);
    await qc.invalidateQueries({ queryKey: ["auth", "me"] });
  };
}
