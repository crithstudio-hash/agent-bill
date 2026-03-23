# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-03-23

### Added

- `Bill` class with `record()` for explicit per-call cost tracking.
- `Bill.session()` context manager -- receipt auto-prints on exit.
- `Bill.record_response()` -- auto-extract tokens from OpenAI/Anthropic SDK responses.
- `Bill.checkpoint()` -- one-line mid-run cost snapshot.
- `Receipt` with `to_json()` and `to_dict()` for structured export.
- Bundled pricing for 45+ models: OpenAI (GPT-5, GPT-4.1, GPT-4o, o1/o3/o4), Anthropic (Claude Opus/Sonnet/Haiku 3-4.6), Google (Gemini 2.5/2.0/1.5), Meta (Llama 3), Mistral, DeepSeek V3.2, Cohere.
- Model alias resolution (dated versions, full names, deprecated names).
- `register_price()` for custom/corrected prices at runtime.
- Budget warnings via Python `warnings` module (fires once on crossing).
- Thread-safe `record()` with `threading.Lock`.
- `math.fsum()` for accurate receipt totals.
- Input validation: negative tokens, negative cost_override, non-positive budget all rejected.
- Prefix matching with delimiter guard (requires `-_:/` after match).
- CLI: `demo` and `prices` subcommands.
- 42 tests covering pricing, aliases, budget, threading, context manager, response parsing, checkpoint, CLI.
- Zero runtime dependencies.
