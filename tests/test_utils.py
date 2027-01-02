import functools

from tenacity import _utils


def test_is_coroutine_callable() -> None:
    async def async_func() -> None:
        pass

    def sync_func() -> None:
        pass

    class AsyncClass:
        async def __call__(self) -> None:
            pass

    class SyncClass:
        def __call__(self) -> None:
            pass

    lambda_fn = lambda: None  # noqa: E731

    class FalsyAsyncClass:
        def __bool__(self) -> bool:
            return False

        async def __call__(self) -> None:
            pass

    partial_async_func = functools.partial(async_func)
    partial_sync_func = functools.partial(sync_func)
    partial_async_class = functools.partial(AsyncClass().__call__)
    partial_sync_class = functools.partial(SyncClass().__call__)
    partial_lambda_fn = functools.partial(lambda_fn)
    # A partial of a callable instance (not of its bound `__call__`).
    partial_async_instance = functools.partial(AsyncClass())
    partial_sync_instance = functools.partial(SyncClass())
    partial_partial_async_instance = functools.partial(partial_async_instance)
    partial_falsy_async_instance = functools.partial(FalsyAsyncClass())

    assert _utils.is_coroutine_callable(async_func) is True
    assert _utils.is_coroutine_callable(sync_func) is False
    assert _utils.is_coroutine_callable(AsyncClass) is False
    assert _utils.is_coroutine_callable(AsyncClass()) is True
    assert _utils.is_coroutine_callable(SyncClass) is False
    assert _utils.is_coroutine_callable(SyncClass()) is False
    assert _utils.is_coroutine_callable(lambda_fn) is False

    assert _utils.is_coroutine_callable(partial_async_func) is True
    assert _utils.is_coroutine_callable(partial_sync_func) is False
    assert _utils.is_coroutine_callable(partial_async_class) is True
    assert _utils.is_coroutine_callable(partial_sync_class) is False
    assert _utils.is_coroutine_callable(partial_lambda_fn) is False
    assert _utils.is_coroutine_callable(partial_async_instance) is True
    assert _utils.is_coroutine_callable(partial_sync_instance) is False
    assert _utils.is_coroutine_callable(partial_partial_async_instance) is True
    assert _utils.is_coroutine_callable(partial_falsy_async_instance) is True


def test_find_ordinal() -> None:
    assert _utils.find_ordinal(1) == "st"
    assert _utils.find_ordinal(2) == "nd"
    assert _utils.find_ordinal(3) == "rd"
    assert _utils.find_ordinal(4) == "th"
    assert _utils.find_ordinal(11) == "th"
    assert _utils.find_ordinal(12) == "th"
    assert _utils.find_ordinal(13) == "th"
    assert _utils.find_ordinal(21) == "st"
    assert _utils.find_ordinal(22) == "nd"
    assert _utils.find_ordinal(23) == "rd"
    assert _utils.find_ordinal(111) == "th"
    assert _utils.find_ordinal(112) == "th"
    assert _utils.find_ordinal(113) == "th"
