"""Shared JSON-over-HTTP provider base, layered on :class:`Provider`
(token bucket + retry + circuit breaker + usage accounting)."""

from __future__ import annotations

from typing import Any

import httpx

from app.providers.base import Provider, RetryableError


class JsonHttpProvider(Provider):
    """A :class:`Provider` that fetches JSON with a shared async client.

    404 is treated as "no result" (returns ``None``); 429 and 5xx are retried;
    other 4xx raise and open the breaker after repeated failures.
    """

    def __init__(
        self,
        *,
        rps: float,
        base_url: str,
        user_agent: str,
        headers: dict[str, str] | None = None,
        timeout_s: float = 8.0,
    ) -> None:
        super().__init__(rps, timeout_s=timeout_s)
        self._base = base_url.rstrip("/")
        hdrs = {"User-Agent": user_agent, "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        self._client = httpx.AsyncClient(
            base_url=self._base, headers=hdrs, timeout=timeout_s, follow_redirects=True
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get_json(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        label: str = "",
        units: int = 1,
    ) -> Any:
        async def fn() -> Any:
            try:
                resp = await self._client.get(path, params=params)
            except httpx.HTTPError as exc:  # network / timeout / connection
                raise RetryableError(str(exc)) from exc
            if resp.status_code == 429 or resp.status_code >= 500:
                raise RetryableError(f"HTTP {resp.status_code}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()

        return await self.call(fn, units=units, label=label or path)
