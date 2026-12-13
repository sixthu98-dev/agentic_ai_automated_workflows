#!/usr/bin/env bash
set -euo pipefail
export ORCHESTRATOR_API_KEY="ci-orchestrator-key-not-for-production"
export TELEMETRY_API_KEY="ci-telemetry-key-not-for-production"
export PERPLEXITY_API_KEY=""

cleanup() { docker compose down --volumes --remove-orphans; }
trap cleanup EXIT
docker compose up --detach --no-build

for attempt in $(seq 1 45); do
  if curl --fail --silent http://127.0.0.1:8000/healthz >/dev/null     && curl --fail --silent http://127.0.0.1:8001/healthz >/dev/null; then
    break
  fi
  if [ "$attempt" -eq 45 ]; then
    docker compose ps
    docker compose logs --no-color
    exit 1
  fi
  sleep 2
done

payload='{"provider":"perplexity","model":"perplexity/glm-5.3","task_type":"chat_completion","elapsed_ms":1.25,"transport_success":true,"operation_success":true}'
status=$(curl --silent --output /tmp/telemetry-ingest-response.json --write-out '%{http_code}'   --request POST http://127.0.0.1:8001/v1/itgsnp/ingest   --header "Authorization: Bearer ${TELEMETRY_API_KEY}"   --header "Content-Type: application/json" --data "$payload")
test "$status" = "202"

curl --fail --silent --header "Authorization: Bearer ${TELEMETRY_API_KEY}"   http://127.0.0.1:8001/v1/itgsnp/events | python -c   "import json,sys; d=json.load(sys.stdin); assert d['count'] == 1; assert d['events'][0]['provider'] == 'perplexity'"

model_status=$(curl --silent --output /tmp/orchestrator-no-provider.json --write-out '%{http_code}'   --request POST http://127.0.0.1:8000/v1/models/complete   --header "Authorization: Bearer ${ORCHESTRATOR_API_KEY}"   --header "Content-Type: application/json"   --data '{"provider":"perplexity","model":"perplexity/glm-5.3","messages":[{"role":"user","content":"CI smoke test"}]}')
test "$model_status" = "503"
echo "Compose deployment smoke test passed."
