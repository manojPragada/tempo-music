import { useCallback } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router";

/**
 * Now Playing open-state backed by the URL (`?view=player`) so the browser and
 * in-app back buttons close it. Opening pushes a history entry; closing pops it.
 */
export function useNowPlaying() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const open = params.get("view") === "player";

  const setOpen = useCallback(
    (next: boolean) => {
      if (next) {
        const sp = new URLSearchParams(params);
        sp.set("view", "player");
        navigate({ search: `?${sp.toString()}` });
      } else if (open) {
        // Pop the pushed entry when we have history to go back to; otherwise
        // (e.g. a deep link) strip the param in place.
        if (location.key !== "default") navigate(-1);
        else {
          const sp = new URLSearchParams(params);
          sp.delete("view");
          navigate({ search: sp.toString() ? `?${sp.toString()}` : "" }, { replace: true });
        }
      }
    },
    [params, navigate, open, location.key],
  );

  return { open, setOpen };
}
