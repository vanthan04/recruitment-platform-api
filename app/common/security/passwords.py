"""bcrypt hashing — same algorithm and cost (10 rounds) as the ``bcrypt`` npm
package defaults, so existing password hashes keep verifying."""

from __future__ import annotations

import bcrypt
from starlette.concurrency import run_in_threadpool

BCRYPT_ROUNDS = 10


def _hash_sync(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode()


def _compare_sync(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


async def hash_password(password: str) -> str:
    # CPU-bound by design: keep it off the event loop.
    return await run_in_threadpool(_hash_sync, password)


async def compare_password(password: str, hashed: str) -> bool:
    return await run_in_threadpool(_compare_sync, password, hashed)


def hash_password_sync(password: str) -> str:
    return _hash_sync(password)
