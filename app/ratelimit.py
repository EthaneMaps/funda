import os
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from fastapi import HTTPException, Request

MINUTE = 60
DAY = 24 * 60 * 60

MINUTE_MESSAGE = "You're sending messages too quickly. Please wait a minute and try again."
DAY_MESSAGE = (
    "Funda's chat has reached its daily limit on this free demo. "
    "The quick check form above still works, and the chat will be back tomorrow."
)


class RateLimiter:
    """Allows `per_minute` requests per client per minute, and `per_day` in total per day.

    Lives in memory, so it resets when the server restarts. That is fine for a free demo.
    """

    def __init__(self, per_minute: int, per_day: int):
        self.per_minute = per_minute
        self.per_day = per_day
        self._by_client: Dict[str, Deque[float]] = defaultdict(deque)
        self._all: Deque[float] = deque()
        self._lock = threading.Lock()

    def check(self, client: str, now: Optional[float] = None) -> Optional[str]:
        """Return None if the request is allowed (and record it), or a message saying why not."""
        now = time.time() if now is None else now
        with self._lock:
            while self._all and self._all[0] <= now - DAY:
                self._all.popleft()
            recent = self._by_client[client]
            while recent and recent[0] <= now - MINUTE:
                recent.popleft()

            if len(recent) >= self.per_minute:
                return MINUTE_MESSAGE
            if len(self._all) >= self.per_day:
                return DAY_MESSAGE

            # Only allowed requests are recorded, so blocked ones don't use up the daily cap
            recent.append(now)
            self._all.append(now)

            if len(self._by_client) > 5000:
                self._forget_idle_clients(now)
            return None

    def _forget_idle_clients(self, now: float) -> None:
        for key in list(self._by_client):
            queue = self._by_client[key]
            while queue and queue[0] <= now - MINUTE:
                queue.popleft()
            if not queue:
                del self._by_client[key]


chat_limiter = RateLimiter(
    per_minute=int(os.getenv("CHAT_PER_MINUTE", "5")),
    per_day=int(os.getenv("CHAT_PER_DAY", "150")),
)


def client_key(request: Request) -> str:
    """Best-effort visitor id. Behind a hosting proxy the real address is the last entry."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def enforce_chat_limit(request: Request) -> None:
    message = chat_limiter.check(client_key(request))
    if message:
        raise HTTPException(status_code=429, detail=message)