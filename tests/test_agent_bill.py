from __future__ import annotations

import json
import threading
import warnings
from types import SimpleNamespace

import pytest

from agent_bill import Bill, BudgetWarning, PRICES, cost_usd, lookup, register_price
from agent_bill.prices import resolve_model


# ---------------------------------------------------------------------------
# Pricing
# ---------------------------------------------------------------------------

def test_cost_calculation():
    cost = cost_usd("gpt-4o", input_tokens=1000, output_tokens=1000)
    assert cost is not None
    assert abs(cost - 0.0125) < 1e-6


def test_unknown_model_returns_none():
    assert cost_usd("totally-fake-model", 100, 100) is None


def test_alias_resolution():
    price = lookup("gpt-4o-2024-08-06")
    assert price is not None
    assert price.model == "gpt-4o"


def test_deepseek_alias():
    assert lookup("deepseek-v3").model == "deepseek-chat"
    assert lookup("deepseek-r1").model == "deepseek-reasoner"


def test_case_insensitive_lookup():
    assert lookup("GPT-4o").model == "gpt-4o"
    assert lookup("CLAUDE-SONNET-4").model == "claude-sonnet-4"


def test_prefix_matching_longest_wins():
    assert resolve_model("gpt-4o-2025-custom") == "gpt-4o"
    assert resolve_model("gpt-4o-mini-custom") == "gpt-4o-mini"
    assert resolve_model("gpt-4-finetuned") == "gpt-4"


def test_prefix_requires_delimiter():
    """'gpt-4turbo' (no hyphen) must NOT match 'gpt-4'."""
    resolved = resolve_model("gpt-4turbo")
    assert resolved == "gpt-4turbo"  # unresolved, returns as-is
    assert lookup("gpt-4turbo") is None


def test_register_price():
    key = "_test_register_price_tmp"
    had = key in PRICES
    try:
        register_price(key, provider="test", model=key, input_per_1k=0.005, output_per_1k=0.020)
        assert cost_usd(key, 1000, 1000) is not None
        assert abs(cost_usd(key, 1000, 1000) - 0.025) < 1e-6
    finally:
        if not had:
            PRICES.pop(key, None)


# ---------------------------------------------------------------------------
# Bill basics
# ---------------------------------------------------------------------------

def test_bill_tracks_calls():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    bill.record("claude-sonnet-4", input_tokens=800, output_tokens=300)
    assert bill.call_count == 2
    assert bill.total_input_tokens == 1800
    assert bill.total_output_tokens == 800
    assert bill.total_tokens == 2600
    assert bill.total_cost > 0


def test_bill_repr():
    bill = Bill(budget_usd=5.0)
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    r = repr(bill)
    assert "calls=1" in r
    assert "budget=$5.00" in r


def test_calls_property():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=100, output_tokens=50)
    calls = bill.calls
    assert len(calls) == 1
    assert calls[0].model == "gpt-4o"
    calls.append(None)  # mutating the copy must not affect Bill
    assert bill.call_count == 1


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def test_negative_input_tokens_rejected():
    bill = Bill()
    with pytest.raises(ValueError, match="input_tokens"):
        bill.record("gpt-4o", input_tokens=-100, output_tokens=50)


def test_negative_output_tokens_rejected():
    bill = Bill()
    with pytest.raises(ValueError, match="output_tokens"):
        bill.record("gpt-4o", input_tokens=100, output_tokens=-50)


def test_negative_cost_override_rejected():
    bill = Bill()
    with pytest.raises(ValueError, match="cost_override"):
        bill.record("gpt-4o", input_tokens=100, output_tokens=50, cost_override=-1.0)


def test_negative_budget_rejected():
    with pytest.raises(ValueError, match="budget_usd"):
        Bill(budget_usd=-1.0)


def test_zero_budget_rejected():
    with pytest.raises(ValueError, match="budget_usd"):
        Bill(budget_usd=0.0)


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

def test_budget_warning():
    bill = Bill(budget_usd=0.001)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        bill.record("gpt-4o", input_tokens=10000, output_tokens=5000)
        assert len(w) == 1
        assert issubclass(w[0].category, BudgetWarning)


def test_budget_warning_fires_only_once():
    """Budget warning should fire on the crossing call only, not every subsequent call."""
    bill = Bill(budget_usd=0.001)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        bill.record("gpt-4o", input_tokens=10000, output_tokens=5000)  # crosses
        bill.record("gpt-4o", input_tokens=10000, output_tokens=5000)  # already over
        budget_warnings = [x for x in w if issubclass(x.category, BudgetWarning)]
        assert len(budget_warnings) == 1


def test_no_budget_no_warning():
    bill = Bill()
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        bill.record("gpt-4o", input_tokens=10000, output_tokens=5000)
        assert not any(issubclass(x.category, BudgetWarning) for x in w)


def test_budget_exceeded_in_receipt():
    bill = Bill(budget_usd=0.001)
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("always")
        bill.record("gpt-4o", input_tokens=10000, output_tokens=5000)
    assert bill.receipt().budget_exceeded is True


# ---------------------------------------------------------------------------
# Receipt
# ---------------------------------------------------------------------------

def test_receipt_structure():
    bill = Bill(budget_usd=10.00)
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    bill.record("gpt-4o", input_tokens=2000, output_tokens=800)
    bill.record("claude-sonnet-4", input_tokens=1500, output_tokens=600)
    receipt = bill.receipt()
    assert receipt.call_count == 3
    assert len(receipt.by_model) == 2
    assert receipt.by_model["gpt-4o"].calls == 2
    assert not receipt.budget_exceeded


def test_receipt_zero_calls():
    bill = Bill()
    text = bill.receipt_text()
    assert "no calls recorded" in text


def test_receipt_text_output():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500, label="test call")
    text = bill.receipt_text()
    assert "AGENT BILL" in text
    assert "gpt-4o" in text
    assert "test call" in text


def test_receipt_text_single_provider():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    assert "Provider Breakdown" not in bill.receipt_text()


def test_receipt_text_unknown_model_warning():
    bill = Bill()
    bill.record("mystery-llm", input_tokens=100, output_tokens=50)
    text = bill.receipt_text()
    assert "WARNING" in text
    assert "mystery-llm" in text
    assert "?" in text  # unknown cost marker


def test_receipt_text_long_model_name():
    bill = Bill()
    bill.record("meta-llama/llama-3.3-70b-instruct", input_tokens=100, output_tokens=50)
    text = bill.receipt_text()
    assert "..." in text  # truncated with ellipsis


def test_receipt_to_json():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    parsed = json.loads(bill.receipt().to_json())
    assert parsed["call_count"] == 1
    assert parsed["total_cost_usd"] > 0


def test_receipt_to_dict():
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    d = bill.receipt().to_dict()
    assert isinstance(d, dict)
    assert "total_cost_usd" in d


def test_cost_override():
    bill = Bill()
    bill.record("custom", input_tokens=100, output_tokens=50, cost_override=0.42)
    assert bill.total_cost == 0.42
    assert bill.receipt().calls[0].cost_known is True


def test_unknown_model_tracked():
    bill = Bill()
    bill.record("unknown-xyz", input_tokens=500, output_tokens=200)
    receipt = bill.receipt()
    assert receipt.calls[0].cost_known is False
    assert "unknown-xyz" in receipt.unknown_models


# ---------------------------------------------------------------------------
# Reset
# ---------------------------------------------------------------------------

def test_reset():
    bill = Bill(budget_usd=5.00)
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    bill.reset()
    assert bill.call_count == 0
    assert bill.total_cost == 0
    assert bill.total_input_tokens == 0
    bill.record("gpt-4o", input_tokens=500, output_tokens=200)
    assert bill.receipt().calls[0].step == 1


# ---------------------------------------------------------------------------
# CallRecord
# ---------------------------------------------------------------------------

def test_call_record_total_tokens():
    bill = Bill()
    call = bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    assert call.total_tokens == 1500


# ---------------------------------------------------------------------------
# Feature: record_response
# ---------------------------------------------------------------------------

def test_record_response_openai_style():
    bill = Bill()
    response = SimpleNamespace(usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=500))
    call = bill.record_response("gpt-4o", response)
    assert call.input_tokens == 1000
    assert call.output_tokens == 500
    assert call.cost_usd > 0


def test_record_response_anthropic_style():
    bill = Bill()
    response = SimpleNamespace(usage=SimpleNamespace(input_tokens=800, output_tokens=300))
    call = bill.record_response("claude-sonnet-4", response)
    assert call.input_tokens == 800
    assert call.output_tokens == 300


def test_record_response_no_usage():
    bill = Bill()
    with pytest.raises(AttributeError, match="no .usage"):
        bill.record_response("gpt-4o", {"not": "a response"})


def test_record_response_missing_tokens():
    bill = Bill()
    response = SimpleNamespace(usage=SimpleNamespace(total_tokens=1500))
    with pytest.raises(AttributeError, match="Cannot extract"):
        bill.record_response("gpt-4o", response)


# ---------------------------------------------------------------------------
# Feature: checkpoint
# ---------------------------------------------------------------------------

def test_checkpoint(capsys):
    bill = Bill()
    bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    result = bill.checkpoint("after step 1")
    assert "after step 1" in result
    assert "$" in result
    assert "1 calls" in result
    captured = capsys.readouterr()
    assert "after step 1" in captured.err


# ---------------------------------------------------------------------------
# Feature: context manager
# ---------------------------------------------------------------------------

def test_context_manager(capsys):
    with Bill.session(budget_usd=10.0) as bill:
        bill.record("gpt-4o", input_tokens=1000, output_tokens=500)
    captured = capsys.readouterr()
    assert "AGENT BILL" in captured.err


def test_context_manager_empty(capsys):
    with Bill.session() as bill:
        pass  # no calls
    captured = capsys.readouterr()
    assert captured.err == ""  # no output for empty bill


# ---------------------------------------------------------------------------
# Thread safety
# ---------------------------------------------------------------------------

def test_concurrent_records():
    bill = Bill()
    errors = []

    def worker(n: int) -> None:
        try:
            for _ in range(100):
                bill.record("gpt-4o", input_tokens=100, output_tokens=50)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert bill.call_count == 400
    receipt = bill.receipt()
    assert receipt.call_count == 400


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def test_cli_demo(capsys):
    from agent_bill.cli import main
    ret = main(["demo"])
    assert ret == 0
    captured = capsys.readouterr()
    assert "AGENT BILL" in captured.out or "AGENT BILL" in captured.err


def test_cli_prices(capsys):
    from agent_bill.cli import main
    ret = main(["prices"])
    assert ret == 0
    out = capsys.readouterr().out
    assert "gpt-4o" in out
    assert "models available" in out
