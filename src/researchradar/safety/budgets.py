"""Single-worker per-run request budgets; reserve estimated spend before calls."""
from decimal import Decimal
from time import monotonic
from math import isfinite

from researchradar.models import BudgetUsage


class BudgetExceeded(RuntimeError):
    pass


class RunBudget:
    def __init__(self, settings, *, clock=monotonic):
        self.settings = settings
        self.clock = clock
        self.deadline = clock() + settings.radar_run_timeout_seconds
        self.usage = BudgetUsage(estimated_cost_usd=0)
        self._cost = Decimal(0)

    def check(self):
        if self.clock() >= self.deadline:
            raise BudgetExceeded('RUN_TIMEOUT')

    def timeout(self):
        self.check()
        return min(self.settings.radar_http_timeout_seconds, self.deadline - self.clock())

    def reserve(self, kind: str, estimated_cost: float = 0):
        self.check()
        if not isfinite(estimated_cost) or estimated_cost < 0:
            raise ValueError('INVALID_COST')
        if kind == 'search':
            field, limit = 'search_calls', self.settings.radar_max_search_calls
        elif kind == 'model':
            field, limit = 'model_calls', self.settings.radar_max_model_calls
        else:
            raise ValueError('UNKNOWN_BUDGET_KIND')
        if getattr(self.usage, field) >= limit:
            raise BudgetExceeded('CALL_LIMIT')
        cost = self._cost + Decimal(str(estimated_cost))
        if cost > Decimal(str(self.settings.radar_max_estimated_cost_usd)):
            raise BudgetExceeded('COST_LIMIT')
        setattr(self.usage, field, getattr(self.usage, field) + 1)
        self._cost = cost
        self.usage.estimated_cost_usd = float(cost)

    def record_tokens(self, prompt: int, completion: int):
        self.usage.prompt_tokens += prompt
        self.usage.completion_tokens += completion

    def snapshot(self):
        return self.usage.model_copy(deep=True)
