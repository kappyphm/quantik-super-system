import httpx

from app.config import Settings


class QuotaExceeded(Exception):
    def __init__(self, payload: dict):
        super().__init__("QUOTA_EXCEEDED")
        self.payload = payload


class IdentityUnavailable(Exception):
    pass


class IdentityClient:
    """Client for the identity entitlement API (internal token auth)."""

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self._base = settings.identity_url.rstrip("/")
        self._token = settings.internal_token
        self._transport = transport

    def _post(self, path: str, body: dict) -> httpx.Response:
        try:
            with httpx.Client(transport=self._transport, timeout=10) as client:
                return client.post(
                    f"{self._base}{path}",
                    json=body,
                    headers={"X-Internal-Token": self._token},
                )
        except httpx.HTTPError as exc:
            raise IdentityUnavailable(str(exc)) from exc

    def consume(self, account_id: str, kind: str) -> dict:
        response = self._post(
            "/internal/entitlements/consume", {"account_id": account_id, "kind": kind}
        )
        if response.status_code == 403:
            raise QuotaExceeded(response.json())
        if response.status_code != 200:
            raise IdentityUnavailable(f"identity consume returned {response.status_code}")
        return response.json()

    def refund(self, account_id: str, kind: str, date: str | None) -> dict:
        response = self._post(
            "/internal/entitlements/refund",
            {"account_id": account_id, "kind": kind, "date": date},
        )
        if response.status_code != 200:
            raise IdentityUnavailable(f"identity refund returned {response.status_code}")
        return response.json()
