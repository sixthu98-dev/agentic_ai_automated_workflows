# Orchestrator and Telemetry Collector Runtime

## Runtime boundaries

- `orchestration/model_router.py` remains the IPL-governed model-routing library.
- `orchestration/runtime_app.py` is the independent HTTP entrypoint for model requests.
- `integrations/llm/model_telemetry.py` remains the metadata-only telemetry library.
- `integrations/telemetry_collector/app.py` is the independent HTTP ingestion and SQLite persistence service.
- Model-provider authorization is performed by the existing IPL policy and provider capability boundary. Telemetry delivery is a separate, best-effort evidence path; the collector never authorizes provider execution.

The collector accepts only provider/model/task metadata, elapsed time, transport and operation outcomes, and a constrained error class identifier. Prompts, completions, credentials, and arbitrary fields are rejected.

## Local execution

1. Copy `.env.example` to `.env` and replace both service keys with long random values.
2. Set `PERPLEXITY_API_KEY` only when a real provider call is required.
3. Start both services:

   ```bash
   docker compose --env-file .env up --build
   ```

4. Check `http://127.0.0.1:8000/healthz` and `http://127.0.0.1:8001/healthz`.
5. The model endpoint is `POST /v1/models/complete`, authenticated with the Orchestrator bearer key. The collector endpoint is `POST /v1/itgsnp/ingest`, authenticated with the independent telemetry bearer key.
6. Telemetry events are stored in the named `telemetry-data` volume. They contain metadata only.

Without `PERPLEXITY_API_KEY`, the Orchestrator remains live but model execution returns HTTP 503. This is intentional fail-closed behavior, not a simulated provider.

## Tests

Install `requirements-ci.txt` and `requirements-runtime.txt`, then run:

```bash
python -m pytest -q
docker compose config --quiet
docker compose build
```

The HTTP regression suite injects a fake provider and verifies the real IPL router, HTTP authentication, metadata-only telemetry delivery, and collector persistence. It does not contact an external model provider.

## Secret handling

The included Compose defaults are local-development conveniences only. Never reuse them outside an isolated local environment. Do not commit `.env`, provider credentials, or production secrets. Use a managed secret store for shared deployments.
