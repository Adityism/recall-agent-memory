# Run with another model

This page covers changing the **inference provider** used for new questions and benchmark trials.

## Start without a provider

```sh
uv run --frozen --python 3.12 python demo.py
uv run --frozen --python 3.12 python -m pytest -q tests/test_portability.py
```

Run the second command in another terminal or after stopping the app. The test uses a mock HTTP transport. It verifies request fields, key separation, parsing, claim validation and the behavior of a paused run after a model switch. It spends nothing. No commercial endpoint or local model server was used in the published results.

## Compatibility checklist

The endpoint must implement **Chat Completions**, accept a Bearer credential, `temperature: 0`, a JSON-object response format and a 350-token output limit. Responses must include a JSON string in `choices[0].message.content` and nonnegative integer `usage.prompt_tokens` and `usage.completion_tokens`. Native APIs with different shapes need a compatible gateway or a separate adapter in [app/model.py](../app/model.py).

The decoded model content for a successful single-date spend question might be

```json
{
  "status": "answered",
  "claims": [{"date": "2026-03-12", "person": "Ravi", "id": "spend-v2"}],
  "style": "Three bullets"
}
```

Use `answered`, `clarify` or `abstain`. Return up to two claims in the requested date order, with no claims for a clarification or abstention. Include `style`, one of `Three bullets`, `Detailed`, `Concise`, `Paragraph` or JSON null. Extra fields are rejected. The application decides whether evidence supports a proposal.

## Choose one endpoint

Only use an endpoint you trust with the fictional test content. Live requests can include the normalized plan, selected style, authorized excerpts, permitted history and skill instructions. A custom provider has its own key. The optional public guest demo also supports an in-memory visitor key for the fixed Gemini or OpenAI endpoint. The launcher reads shell environment variables directly. Compose can also read a local `.env`.

**Default OpenAI endpoint.** In a fresh Bash terminal, enter the key at a hidden prompt. Check that the default snapshot `gpt-4.1-mini-2025-04-14` is available to your account or set `RECALL_MODEL` to a supported alternative.

```bash
read -rsp "OpenAI key " OPENAI_API_KEY
echo
export OPENAI_API_KEY
uv run --frozen --python 3.12 python demo.py --live
```

**Alternative compatible provider.** Use its actual API base and model ID in place of the examples. Include the version path required by the provider. The client appends `/chat/completions`. If the endpoint expects the older output-length parameter, set `RECALL_TOKEN_FIELD=max_tokens`. The default is `max_completion_tokens`.

```bash
export RECALL_BASE_URL="https://provider.example/v1"
export RECALL_MODEL="your-exact-model-id"
export RECALL_TOKEN_FIELD="max_completion_tokens"
read -rsp "Provider key " RECALL_API_KEY
echo
export RECALL_API_KEY
uv run --frozen --python 3.12 python demo.py --live
```

**PowerShell equivalent** for the custom endpoint

```powershell
$env:RECALL_BASE_URL = "https://provider.example/v1"
$env:RECALL_MODEL = "your-exact-model-id"
$env:RECALL_TOKEN_FIELD = "max_completion_tokens"
$secret = Read-Host "Provider key" -AsSecureString
$env:RECALL_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
uv run --frozen --python 3.12 python demo.py --live
```

HTTPS is required for remote endpoints. For a local server, use its actual loopback base, for example `http://127.0.0.1:11434/v1`. A non-empty `RECALL_API_KEY` is still required. Use a dummy value only if that local server explicitly ignores authorization. Keep real OpenAI credentials out of custom settings. A container's loopback points to the container itself.

**Check a new question.** The seeded chats and Benchmark page stay offline. Look for **Live model**, start a fresh chat, ask “Who approves spend?” and expand **Run details**. Inspect the recorded host, model ID, token counts, disposition and source. Comparisons and retries can issue new requests. Interactive mode has no total spend cap. Use a provider-side limit. Close the terminal when done. Start without `--live` to return to offline mode.

## Budgeted benchmark

For authorized paid runs, set `INPUT_USD_PER_M` and `OUTPUT_USD_PER_M` to verified positive prices in USD per million tokens, and `APPROVED_USD` to the run ceiling in your shell. The CLI checks a conservative reservation before running. It does not control provider billing. It requires positive rates even for local inference, so use the interactive launcher for a free local endpoint unless you have an explicit pricing convention to report.

```bash
uv run --frozen python -m bench.cli run --mode live --config S1 --split dev --budget-usd "$APPROVED_USD" --out results/live-dev
```

This schedules 24 measured turns. Inspect `settings.json` and `cases.jsonl`. A full five-system study needs a separate approved budget for 1,440 measured turns.

```bash
uv run --frozen python -m bench.cli run --mode live --config primary --split test --repeats 3 --budget-usd "$APPROVED_USD" --out results/live-primary
```

Use a separate directory and budget for ablations. Keep each model, mode and corpus separate when comparing. The client does not follow redirects. A timeout, missing usage counts, invalid JSON or unsupported proposal results in a visible failure or blocked answer. It never silently substitutes the offline rule system. Keep provider keys out of code, logs, screenshots, prompts and archives.
