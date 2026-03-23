"""Core billing tracker. Accumulates LLM call costs and produces receipts."""

from __future__ import annotations

import math
import sys
import threading
import warnings
from typing import Any

from .models import CallRecord, ModelSummary, Receipt
from .prices import cost_usd as _cost_usd, lookup


class BudgetWarning(UserWarning):
    """Issued when cumulative cost exceeds the configured budget."""


class Bill:
    """Accumulates LLM call costs for an agent run.

    Usage::

        bill = Bill(budget_usd=5.00)
        bill.record("gpt-4o", input_tokens=1200, output_tokens=400)
        bill.record("claude-sonnet-4", input_tokens=800, output_tokens=300)
        print(bill.receipt_text())

    As a context manager::

        with Bill.session(budget_usd=5.00) as bill:
            bill.record("gpt-4o", input_tokens=1200, output_tokens=400)
        # receipt prints automatically on exit
    """

    def __init__(self, budget_usd: float | None = None) -> None:
        if budget_usd is not None and budget_usd <= 0:
            raise ValueError(f"budget_usd must be positive, got {budget_usd}")
        self._calls: list[CallRecord] = []
        self._budget_usd = budget_usd
        self._step = 0
        self._unknown_models: set[str] = set()
        self._running_cost: float = 0.0
        self._running_input_tokens: int = 0
        self._running_output_tokens: int = 0
        self._lock = threading.Lock()

    def __repr__(self) -> str:
        budget = f", budget=${self._budget_usd:.2f}" if self._budget_usd else ""
        return f"Bill(calls={self.call_count}, cost=${self._running_cost:.4f}{budget})"

    # -- Context manager (Feature 1) ------------------------------------------

    def __enter__(self) -> Bill:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if self._calls:
            print(self.receipt_text(), file=sys.stderr)

    @classmethod
    def session(cls, **kwargs: Any) -> Bill:
        """Create a Bill intended for use as a context manager.

        ``with Bill.session(budget_usd=5.0) as bill:`` prints the receipt
        automatically on exit, even if an exception is raised.
        """
        return cls(**kwargs)

    # -- Recording ------------------------------------------------------------

    def record(
        self,
        model: str,
        *,
        input_tokens: int,
        output_tokens: int,
        cost_override: float | None = None,
        label: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> CallRecord:
        """Record a single LLM call.

        Args:
            model: Model name (e.g. ``"gpt-4o"``). Aliases are resolved automatically.
            input_tokens: Number of input/prompt tokens. Must be >= 0.
            output_tokens: Number of output/completion tokens. Must be >= 0.
            cost_override: Explicit cost in USD. Skips bundled pricing lookup.
                Must be >= 0 if provided.
            label: Optional human-readable label for this step.
            metadata: Arbitrary dict attached to the call. Values must be
                JSON-serializable if you plan to use ``receipt.to_json()``.

        Returns:
            The ``CallRecord`` for immediate inspection.
        """
        if input_tokens < 0:
            raise ValueError(f"input_tokens must be >= 0, got {input_tokens}")
        if output_tokens < 0:
            raise ValueError(f"output_tokens must be >= 0, got {output_tokens}")
        if cost_override is not None and cost_override < 0:
            raise ValueError(f"cost_override must be >= 0, got {cost_override}")

        just_exceeded = False

        with self._lock:
            self._step += 1

            if cost_override is not None:
                cost = cost_override
                known = True
            else:
                computed = _cost_usd(model, input_tokens, output_tokens)
                if computed is not None:
                    cost = computed
                    known = True
                else:
                    cost = 0.0
                    known = False
                    self._unknown_models.add(model)

            call = CallRecord(
                step=self._step,
                model=model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost,
                cost_known=known,
                label=label,
                metadata=metadata or {},
            )
            self._calls.append(call)

            prev_cost = self._running_cost
            self._running_cost += cost
            self._running_input_tokens += input_tokens
            self._running_output_tokens += output_tokens

            # Budget check inside lock: flag once on first crossing
            if (
                self._budget_usd is not None
                and self._running_cost > self._budget_usd
                and prev_cost <= self._budget_usd
            ):
                just_exceeded = True
                exceeded_cost = self._running_cost
                exceeded_step = self._step

        # Warn outside the lock to avoid holding it during I/O
        if just_exceeded:
            warnings.warn(
                f"Budget exceeded: ${exceeded_cost:.4f} > ${self._budget_usd:.2f} "
                f"(after step {exceeded_step}: {model})",
                BudgetWarning,
                stacklevel=2,
            )

        return call

    def record_response(
        self,
        model: str,
        response: Any,
        *,
        label: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> CallRecord:
        """Record a call by extracting token counts from an SDK response object.

        Supports OpenAI (``response.usage.prompt_tokens``),
        Anthropic (``response.usage.input_tokens``), and any object
        with a ``.usage`` attribute containing token count fields.

        Args:
            model: Model name.
            response: The raw SDK response object.
            label: Optional label.
            metadata: Optional metadata dict.

        Returns:
            The ``CallRecord``.

        Raises:
            AttributeError: If token counts cannot be extracted.
        """
        usage = getattr(response, "usage", None)
        if usage is None:
            raise AttributeError(
                f"Response object {type(response).__name__} has no .usage attribute"
            )

        # OpenAI: prompt_tokens / completion_tokens
        input_tok = getattr(usage, "prompt_tokens", None)
        output_tok = getattr(usage, "completion_tokens", None)

        # Anthropic: input_tokens / output_tokens
        if input_tok is None:
            input_tok = getattr(usage, "input_tokens", None)
        if output_tok is None:
            output_tok = getattr(usage, "output_tokens", None)

        if input_tok is None or output_tok is None:
            raise AttributeError(
                f"Cannot extract token counts from {type(usage).__name__}. "
                f"Expected prompt_tokens/completion_tokens or input_tokens/output_tokens."
            )

        return self.record(
            model,
            input_tokens=int(input_tok),
            output_tokens=int(output_tok),
            label=label,
            metadata=metadata,
        )

    def checkpoint(self, label: str = "") -> str:
        """Print a one-line mid-run cost snapshot and return it.

        Args:
            label: Optional description of the checkpoint.

        Returns:
            The formatted checkpoint string.
        """
        tag = f" {label}" if label else ""
        line = f"[checkpoint]{tag} -- ${self._running_cost:.4f} so far ({len(self._calls)} calls)"
        print(line, file=sys.stderr)
        return line

    # -- Properties -----------------------------------------------------------

    @property
    def total_cost(self) -> float:
        return self._running_cost

    @property
    def total_input_tokens(self) -> int:
        return self._running_input_tokens

    @property
    def total_output_tokens(self) -> int:
        return self._running_output_tokens

    @property
    def total_tokens(self) -> int:
        return self._running_input_tokens + self._running_output_tokens

    @property
    def call_count(self) -> int:
        return len(self._calls)

    @property
    def calls(self) -> list[CallRecord]:
        """Snapshot of all recorded calls."""
        with self._lock:
            return list(self._calls)

    @property
    def budget_exceeded(self) -> bool:
        if self._budget_usd is None:
            return False
        return self._running_cost > self._budget_usd

    # -- Receipt --------------------------------------------------------------

    def receipt(self) -> Receipt:
        """Produce a structured Receipt object (thread-safe snapshot)."""
        with self._lock:
            calls_snapshot = list(self._calls)
            unknown_snapshot = sorted(self._unknown_models)

        # Build model summaries from the snapshot
        by_model: dict[str, list[float]] = {}
        model_meta: dict[str, tuple[str, int, int, int]] = {}
        for call in calls_snapshot:
            if call.model not in by_model:
                by_model[call.model] = []
                price = lookup(call.model)
                provider = price.provider if price else ""
                model_meta[call.model] = (provider, 0, 0, 0)
            by_model[call.model].append(call.cost_usd)
            p, ci, ii, oi = model_meta[call.model]
            model_meta[call.model] = (p, ci + 1, ii + call.input_tokens, oi + call.output_tokens)

        total = math.fsum(c.cost_usd for c in calls_snapshot)

        model_summaries: dict[str, ModelSummary] = {}
        for key in by_model:
            provider, count, in_tok, out_tok = model_meta[key]
            model_cost = math.fsum(by_model[key])
            model_summaries[key] = ModelSummary(
                model=key,
                provider=provider,
                calls=count,
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=in_tok + out_tok,
                cost_usd=model_cost,
                pct_of_total=(model_cost / total * 100) if total > 0 else 0.0,
            )

        by_provider: dict[str, float] = {}
        for ms in model_summaries.values():
            provider = ms.provider or "unknown"
            by_provider[provider] = by_provider.get(provider, 0.0) + ms.cost_usd

        total_in = sum(c.input_tokens for c in calls_snapshot)
        total_out = sum(c.output_tokens for c in calls_snapshot)

        return Receipt(
            calls=calls_snapshot,
            total_cost_usd=total,
            total_input_tokens=total_in,
            total_output_tokens=total_out,
            total_tokens=total_in + total_out,
            call_count=len(calls_snapshot),
            by_model=model_summaries,
            by_provider=by_provider,
            budget_usd=self._budget_usd,
            budget_exceeded=self.budget_exceeded,
            unknown_models=unknown_snapshot,
        )

    def receipt_text(self) -> str:
        """Produce a formatted text receipt."""
        from .formatting import format_receipt

        return format_receipt(self.receipt())

    def reset(self) -> None:
        """Clear all recorded calls. Budget setting is preserved."""
        with self._lock:
            self._calls.clear()
            self._unknown_models.clear()
            self._step = 0
            self._running_cost = 0.0
            self._running_input_tokens = 0
            self._running_output_tokens = 0
