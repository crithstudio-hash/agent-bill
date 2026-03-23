"""Built-in demo: simulates a multi-model agent run and prints the receipt."""

from __future__ import annotations

from .tracker import Bill


def run_demo() -> None:
    print("Simulating a 10-call agent run across 3 models...")
    print("(No real API calls — using bundled pricing data.)")
    print()

    bill = Bill(budget_usd=5.00)

    # Simulated agent workflow: research → analyze → write
    bill.record("gpt-4o", input_tokens=2100, output_tokens=800, label="plan task")
    bill.record("gpt-4o", input_tokens=1800, output_tokens=600, label="search query")
    bill.record("claude-sonnet-4", input_tokens=3200, output_tokens=1200, label="analyze doc 1")
    bill.record("claude-sonnet-4", input_tokens=2900, output_tokens=1100, label="analyze doc 2")
    bill.record("claude-sonnet-4", input_tokens=3500, output_tokens=1500, label="analyze doc 3")
    bill.record("gpt-4o-mini", input_tokens=800, output_tokens=200, label="summarize findings")
    bill.record("gpt-4o", input_tokens=2400, output_tokens=900, label="draft report")
    bill.record("claude-sonnet-4", input_tokens=4000, output_tokens=2000, label="review report")
    bill.record("gpt-4o-mini", input_tokens=600, output_tokens=150, label="format output")
    bill.record("gpt-4o", input_tokens=1500, output_tokens=500, label="final check")

    receipt = bill.receipt()
    print(bill.receipt_text())

    # Show the before/after
    print("Before agent-bill: total cost = ???")
    print(f"After  agent-bill: total cost = ${receipt.total_cost_usd:.4f}")
    print(f"                   {receipt.call_count} calls across {len(receipt.by_model)} models")
    print(f"                   {receipt.total_tokens:,} total tokens")
    if receipt.budget_usd is not None:
        status = "EXCEEDED" if receipt.budget_exceeded else "within budget"
        print(f"                   Budget: ${receipt.budget_usd:.2f} -- {status}")
