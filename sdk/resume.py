"""Single-process linear recovery for trusted, pure functions."""
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal
from threading import Lock


@dataclass(frozen=True)
class Output:
    value: object
    estimated_usd: Decimal | None = None

    def __post_init__(self):
        cost = self.estimated_usd
        if cost is not None and (not isinstance(cost, Decimal) or not cost.is_finite() or cost < 0):
            raise ValueError("Use a finite nonnegative Decimal cost or None")


class Run:
    """One instance per input and user. Only retry pure, idempotent steps."""
    def __init__(self, initial, steps):
        self._initial = deepcopy(initial)
        self._steps = tuple(steps)
        if not self._steps or not all(callable(step) for step in self._steps):
            raise ValueError("Expected a nonempty sequence of functions")
        self._done = []
        self._lock = Lock()

    def resume(self):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Already running")
        try:
            n = len(self._done)
            if n == len(self._steps):
                raise RuntimeError("Already completed")
            costs = [item.estimated_usd for item in self._done]
            avoided = None if None in costs else sum(costs, Decimal(0))
            for step in self._steps[n:]:
                previous = self._done[-1].value if self._done else self._initial
                result = step(deepcopy(previous))
                if not isinstance(result, Output):
                    raise TypeError("Each step must return Output")
                self._done.append(deepcopy(result))
            return deepcopy(self._done[-1].value), n, avoided
        finally:
            self._lock.release()
