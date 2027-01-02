# Copyright 2016–2021 Julien Danjou
# Copyright 2016 Joshua Harlow
# Copyright 2013-2014 Ray Holder
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import abc
import inspect
import typing

from tenacity import _utils
from tenacity._utils import override

if typing.TYPE_CHECKING:
    import threading

    from tenacity import RetryCallState


class stop_base(abc.ABC):
    """Abstract base class for stop strategies."""

    @abc.abstractmethod
    def __call__(self, retry_state: "RetryCallState") -> bool:
        pass

    def __and__(self, other: "_StopCallableT") -> "stop_all":
        return stop_all(self, other)

    def __rand__(self, other: "_StopCallableT") -> "stop_all":
        return stop_all(other, self)

    def __or__(self, other: "_StopCallableT") -> "stop_any":
        return stop_any(self, other)

    def __ror__(self, other: "_StopCallableT") -> "stop_any":
        return stop_any(other, self)


StopBaseT = stop_base | typing.Callable[["RetryCallState"], bool]
_StopCallableT = (
    stop_base | typing.Callable[["RetryCallState"], bool | typing.Awaitable[bool]]
)


class stop_any(stop_base):
    """Stop if any of the stop condition is valid."""

    def __init__(self, *stops: _StopCallableT) -> None:
        self.stops = stops

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        for i, stop in enumerate(self.stops):
            result = stop(retry_state)
            if inspect.isawaitable(result):
                return _await_stop_any(result, self.stops[i + 1 :], retry_state)  # type: ignore[return-value]
            if result:
                return True
        return False


class stop_all(stop_base):
    """Stop if all the stop conditions are valid."""

    def __init__(self, *stops: _StopCallableT) -> None:
        self.stops = stops

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        for i, stop in enumerate(self.stops):
            result = stop(retry_state)
            if inspect.isawaitable(result):
                return _await_stop_all(result, self.stops[i + 1 :], retry_state)  # type: ignore[return-value]
            if not result:
                return False
        return True


async def _await_stop_any(
    first: typing.Awaitable[bool],
    rest: tuple[_StopCallableT, ...],
    retry_state: "RetryCallState",
) -> bool:
    if await first:
        return True
    for stop in rest:
        result = stop(retry_state)
        if inspect.isawaitable(result):
            result = await result
        if result:
            return True
    return False


async def _await_stop_all(
    first: typing.Awaitable[bool],
    rest: tuple[_StopCallableT, ...],
    retry_state: "RetryCallState",
) -> bool:
    if not await first:
        return False
    for stop in rest:
        result = stop(retry_state)
        if inspect.isawaitable(result):
            result = await result
        if not result:
            return False
    return True


class _stop_never(stop_base):
    """Never stop."""

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        return False


stop_never = _stop_never()


class stop_when_event_set(stop_base):
    """Stop when the given event is set."""

    def __init__(self, event: "threading.Event") -> None:
        self.event = event

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        return self.event.is_set()


class stop_after_attempt(stop_base):
    """Stop when the previous attempt >= max_attempt."""

    def __init__(self, max_attempt_number: int) -> None:
        self.max_attempt_number = max_attempt_number

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        return retry_state.attempt_number >= self.max_attempt_number


class stop_after_delay(stop_base):
    """
    Stop when the time from the first attempt >= limit.

    Note: `max_delay` will be exceeded, so when used with a `wait`, the actual total delay will be greater
    than `max_delay` by some of the final sleep period before `max_delay` is exceeded.

    If you need stricter timing with waits, consider `stop_before_delay` instead.
    """

    def __init__(self, max_delay: _utils.time_unit_type) -> None:
        self.max_delay = _utils.to_seconds(max_delay)

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        if retry_state.seconds_since_start is None:
            raise RuntimeError("__call__() called but seconds_since_start is not set")
        return retry_state.seconds_since_start >= self.max_delay


class stop_before_delay(stop_base):
    """
    Stop right before the next attempt would take place after the time from the first attempt >= limit.

    Most useful when you are using with a `wait` function like wait_random_exponential, but need to make
    sure that the max_delay is not exceeded.
    """

    def __init__(self, max_delay: _utils.time_unit_type) -> None:
        self.max_delay = _utils.to_seconds(max_delay)

    @override
    def __call__(self, retry_state: "RetryCallState") -> bool:
        if retry_state.seconds_since_start is None:
            raise RuntimeError("__call__() called but seconds_since_start is not set")
        return (
            retry_state.seconds_since_start + retry_state.upcoming_sleep
            >= self.max_delay
        )
