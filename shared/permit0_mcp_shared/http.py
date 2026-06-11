"""Authenticated HTTP client for REST APIs behind OAuth tokens."""

from __future__ import annotations

from collections.abc import Callable

import httpx


class AuthenticatedClient:
    """Thin HTTP wrapper: acquires a Bearer token, sends the request,
    raises on 4xx/5xx."""

    def __init__(
        self,
        base_url: str,
        error_label: str,
        get_token: Callable[[], str],
    ) -> None:
        self._base_url = base_url
        self._error_label = error_label
        self._get_token = get_token

    def call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        params: dict | None = None,
    ) -> dict:
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        r = httpx.request(
            method,
            f"{self._base_url}{path}",
            headers=headers,
            json=body,
            params=params,
            timeout=30,
        )
        if r.status_code >= 400:
            raise RuntimeError(
                f"{self._error_label} error {r.status_code}: {r.text}"
            )
        return r.json() if r.text else {}
