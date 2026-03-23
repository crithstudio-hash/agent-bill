"""Receipt formatting -- the hero output."""

from __future__ import annotations

from .models import Receipt


def format_receipt(receipt: Receipt) -> str:
    """Format a Receipt as a human-readable itemized bill."""
    lines: list[str] = []

    if not receipt.calls:
        return "  (no calls recorded)\n"

    lines.append("=" * 66)
    lines.append("  AGENT BILL - Itemized Cost Receipt")
    lines.append("=" * 66)
    lines.append("")

    # Itemized calls
    lines.append("  Step  Model                     In Tok   Out Tok    Cost")
    lines.append("  " + "-" * 62)
    for call in receipt.calls:
        if len(call.model) > 24:
            model_display = call.model[:21] + "..."
        else:
            model_display = call.model.ljust(24)
        label = f" ({call.label})" if call.label else ""
        marker = " ?" if not call.cost_known else ""
        lines.append(
            f"  {call.step:>4}  {model_display} {call.input_tokens:>9,}  {call.output_tokens:>8,}  ${call.cost_usd:.4f}{marker}{label}"
        )

    lines.append("  " + "-" * 62)
    lines.append("")

    # Model breakdown
    lines.append("  Model Breakdown:")
    sorted_models = sorted(receipt.by_model.values(), key=lambda m: m.cost_usd, reverse=True)
    for ms in sorted_models:
        bar = "#" * max(1, int(ms.pct_of_total / 5)) if ms.pct_of_total > 0 else ""
        lines.append(
            f"    {ms.model:<26} {ms.calls:>3} calls  ${ms.cost_usd:.4f}  ({ms.pct_of_total:>5.1f}%)  {bar}"
        )
    lines.append("")

    # Provider breakdown
    if len(receipt.by_provider) > 1:
        lines.append("  Provider Breakdown:")
        for provider, cost in sorted(receipt.by_provider.items(), key=lambda x: x[1], reverse=True):
            pct = (cost / receipt.total_cost_usd * 100) if receipt.total_cost_usd > 0 else 0
            lines.append(f"    {provider:<26} ${cost:.4f}  ({pct:>5.1f}%)")
        lines.append("")

    # Totals
    lines.append("  " + "=" * 62)
    lines.append(f"  Total calls:          {receipt.call_count}")
    lines.append(f"  Total input tokens:   {receipt.total_input_tokens:,}")
    lines.append(f"  Total output tokens:  {receipt.total_output_tokens:,}")
    lines.append(f"  Total tokens:         {receipt.total_tokens:,}")
    lines.append(f"  TOTAL COST:           ${receipt.total_cost_usd:.4f}")

    if receipt.budget_usd is not None:
        status = "EXCEEDED" if receipt.budget_exceeded else "OK"
        remaining = receipt.budget_usd - receipt.total_cost_usd
        lines.append(f"  Budget:               ${receipt.budget_usd:.2f} [{status}]")
        lines.append(f"  Remaining:            ${max(0, remaining):.4f}")

    lines.append("  " + "=" * 62)

    if receipt.unknown_models:
        lines.append("")
        lines.append("  WARNING: Unknown models (cost recorded as $0.00):")
        for m in receipt.unknown_models:
            lines.append(f"    - {m}")
        lines.append("  Use register_price() or cost_override to fix.")

    lines.append("")

    return "\n".join(lines)
