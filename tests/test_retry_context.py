import asyncio
from collections.abc import Callable, Iterator

import pytest

import tenacity
from tenacity import RetryError, retry, stop_after_attempt, wait_fixed

from .test_asyncio import asynctest


def test_nested_retry_contexts() -> None:
    sleeps: list[float] = []
    decorate = retry(
        sleep=sleeps.append, stop=stop_after_attempt(2), wait=wait_fixed(7)
    )

    def fail() -> None:
        raise ValueError("unavailable")

    first = decorate(fail)
    second = decorate(fail)

    def check(call: Callable[[], None], attempts: int, delays: list[float]) -> None:
        sleeps.clear()
        with pytest.raises(RetryError) as exc:
            call()
        assert exc.value.last_attempt.attempt_number == attempts
        assert sleeps == delays

    with first.retry_context(wait=wait_fixed(0)):
        check(first, 2, [0])
        check(second, 2, [7])
        with tenacity.retry_context(stop=stop_after_attempt(3)):
            check(first, 3, [0, 0])
            check(second, 3, [7, 7])
            with (
                pytest.raises(RetryError),
                tenacity.retry_context(wait=wait_fixed(1)),
            ):
                sleeps.clear()
                first()
            assert sleeps == [1, 1]
            check(first, 3, [0, 0])
        check(first, 2, [0])
    check(first, 2, [7])


@pytest.mark.parametrize("global_scope", [True, False], ids=["global", "per_function"])
@asynctest
async def test_retry_context_isolated_between_tasks(global_scope: bool) -> None:
    @retry(stop=stop_after_attempt(2))
    async def read(results: Iterator[str]) -> str:
        result = next(results)
        if not result:
            raise ValueError("unavailable")
        return result

    entered = asyncio.Event()
    finished = asyncio.Event()

    async def scoped() -> None:
        context = tenacity.retry_context if global_scope else read.retry_context
        with context(stop=stop_after_attempt(3)):
            entered.set()
            await finished.wait()
            assert await read(iter(["", "", "ready"])) == "ready"

    async def sibling() -> None:
        await entered.wait()
        results = iter(["", "", "ready"])
        with pytest.raises(RetryError):
            await read(results)
        assert next(results) == "ready"
        finished.set()

    await asyncio.gather(scoped(), sibling())
