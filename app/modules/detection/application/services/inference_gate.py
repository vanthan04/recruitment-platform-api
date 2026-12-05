from __future__ import annotations

from types import TracebackType

from app.modules.detection.domain.exceptions.detection_exceptions import DetectorBusyException


class InferenceGate:
    """At most ``limit`` inference requests in flight (running or waiting for the
    model lock). One more is refused straight away: the caller (the API / the
    browser frame loop) drops that frame instead of piling up latency."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._in_flight = 0

    @property
    def in_flight(self) -> int:
        return self._in_flight

    async def __aenter__(self) -> InferenceGate:
        # Single event loop: the check-and-increment cannot interleave.
        if self._in_flight >= self._limit:
            raise DetectorBusyException()
        self._in_flight += 1
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._in_flight -= 1
