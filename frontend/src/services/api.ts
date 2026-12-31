// Thin fetch wrapper. Every mutating request carries the X-Tempo CSRF header.
export interface ApiError {
  code: string;
  message: string;
  retryable: boolean;
}

export class ApiException extends Error {
  constructor(
    public readonly status: number,
    public readonly error: ApiError,
    public readonly retryAfter: number = 0,
  ) {
    super(error.message);
    this.name = "ApiException";
  }
}

const MUTATING = new Set(["POST", "PUT", "PATCH", "DELETE"]);

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (MUTATING.has(method)) headers.set("X-Tempo", "1");
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(`/api${path}`, {
    ...init,
    method,
    headers,
    credentials: "same-origin",
  });

  if (!resp.ok) {
    let err: ApiError = { code: "unknown", message: resp.statusText, retryable: false };
    try {
      const body = (await resp.json()) as { error?: ApiError };
      if (body.error) err = body.error;
    } catch {
      /* non-JSON error body */
    }
    const retryAfter = Number(resp.headers.get("Retry-After")) || 0;
    throw new ApiException(resp.status, err, retryAfter);
  }

  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}
