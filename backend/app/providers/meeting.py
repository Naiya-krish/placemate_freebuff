"""Meeting-link provider (Phase 2D live sessions).

No in-app video in this slice. The interface exists so a real provider (Google
Meet API, Teams, Zoom) can be added later without touching booking code.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol

from app.core.config import settings


@dataclass
class MeetingLink:
    url: str
    provider: str
    join_code: str = ""


class MeetingLinkProvider(Protocol):
    def create_link(self, *, title: str, starts_at: str) -> MeetingLink: ...


class ExternalLinkProvider:
    """Deterministic placeholder link; the mentor pastes the real one if needed."""

    name = "external_link"

    def create_link(self, *, title: str, starts_at: str) -> MeetingLink:
        code = secrets.token_urlsafe(6).replace("-", "").replace("_", "")[:10]
        template = settings.meeting_external_url_template
        if template:
            url = template.format(code=code, title=title, starts_at=starts_at)
        else:
            url = f"https://meet.placemate.local/{code}"
        return MeetingLink(url=url, provider=self.name, join_code=code)


class MockMeetingProvider(ExternalLinkProvider):
    name = "mock"

    def create_link(self, *, title: str, starts_at: str) -> MeetingLink:
        link = super().create_link(title=title, starts_at=starts_at)
        link.url = f"https://example.invalid/placemate/{link.join_code}"
        return link


def get_meeting_provider() -> MeetingLinkProvider:
    if settings.meeting_provider.lower() == "mock":
        return MockMeetingProvider()
    return ExternalLinkProvider()
