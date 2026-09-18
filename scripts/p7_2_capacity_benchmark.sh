#!/usr/bin/env bash
set -euo pipefail

# P7.2 has a deliberately unique project, database, bucket, ports, and volumes.
# The exact guard values are also enforced inside the Python benchmark process.
export SMC_CAPACITY_CONFIRM=isolated-capacity-benchmark
export SMC_AUTOMATION_POSTGRES_DB=smc_capacity_test
export SMC_AUTOMATION_S3_BUCKET=smc-capacity-private-media-test
export SMC_AUTOMATION_POSTGRES_PORT=65432
export SMC_AUTOMATION_GARAGE_PORT=33900
export SMC_AUTOMATION_BACKEND_PORT=38100
export SMC_AUTOMATION_MAILPIT_SMTP_PORT=31025
export SMC_AUTOMATION_MAILPIT_UI_PORT=38025
export SMC_AUTOMATION_PUBLIC_APP_URL=http://127.0.0.1:14300

project=scale-model-collection-capacity
compose=(docker compose -p "$project" -f compose.automation.yaml)
output_dir=${SMC_CAPACITY_OUTPUT_DIR:-/tmp/smc-p7-2-capacity}
duration=${SMC_CAPACITY_LOAD_SECONDS:-60}
backend_script=/app/scripts/p7_2_capacity_benchmark.py

case "$output_dir" in
  /tmp/smc-p7-2-capacity|/tmp/smc-p7-2-capacity/*) ;;
  *) echo "Refusing output directory outside /tmp/smc-p7-2-capacity" >&2; exit 2 ;;
esac

mkdir -p "$output_dir"

cleanup() {
  "${compose[@]}" down --volumes --remove-orphans
}
trap cleanup EXIT

"${compose[@]}" down --volumes --remove-orphans
"${compose[@]}" up --detach --wait postgres garage mailpit
"${compose[@]}" build backend
"${compose[@]}" run --rm --no-TTY backend uv run alembic upgrade head

run_benchmark() {
  local name=$1
  shift
  "${compose[@]}" run --rm --no-TTY \
    -e SMC_CAPACITY_CONFIRM="$SMC_CAPACITY_CONFIRM" \
    -v "$output_dir:/results" \
    backend uv run python "$backend_script" --output "/results/$name.json" "$@"
}

run_benchmark self-check self-check
run_benchmark environment environment

startup_started=$(date +%s)
"${compose[@]}" up --detach --wait backend worker
startup_finished=$(date +%s)
printf '{"backend_worker_startup_seconds":%s}\n' "$((startup_finished - startup_started))" \
  > "$output_dir/startup.json"

sleep 10
"${compose[@]}" ps --format json > "$output_dir/compose-ps.json"
docker stats --no-stream --format '{{json .}}' \
  "$project-backend-1" "$project-worker-1" "$project-postgres-1" "$project-garage-1" \
  > "$output_dir/idle-docker-stats.jsonl"

run_benchmark seed seed --items 5000

for rows in 100 500 1000; do
  run_benchmark "import-$rows" import --rows "$rows"
  run_benchmark "export-$rows" export --rows "$rows"
done
run_benchmark import-5000-preview import --rows 5000 --preview-only

run_benchmark image-fixtures make-image-fixtures --directory /results/image-fixtures
run_benchmark image-typical-phone image \
  --path /results/image-fixtures/typical-phone.jpg --media-type image/jpeg
run_benchmark image-large-phone image \
  --path /results/image-fixtures/large-phone.jpg --media-type image/jpeg
run_benchmark image-typical-png image \
  --path /results/image-fixtures/typical.png --media-type image/png
if [[ -f "$output_dir/image-fixtures/typical.heic" ]]; then
  run_benchmark image-typical-heic image \
    --path /results/image-fixtures/typical.heic --media-type image/heif
fi
run_benchmark image-concurrency image-concurrency \
  --path /results/image-fixtures/large-phone.jpg --media-type image/jpeg

load_started=$(date +%s)
"${compose[@]}" run --rm --no-TTY \
  -e SMC_CAPACITY_CONFIRM="$SMC_CAPACITY_CONFIRM" \
  -v "$output_dir:/results" \
  backend uv run python "$backend_script" --output /results/api-load.json load \
  --duration "$duration" --concurrency 1,5,10,25,50 &
load_pid=$!
while kill -0 "$load_pid" 2>/dev/null; do
  docker stats --no-stream --format '{{json .}}' \
    "$project-backend-1" "$project-worker-1" "$project-postgres-1" \
    >> "$output_dir/load-docker-stats.jsonl"
  sleep 2
done
wait "$load_pid"
load_finished=$(date +%s)
printf '{"load_suite_wall_seconds":%s}\n' "$((load_finished - load_started))" \
  > "$output_dir/load-wall.json"

"${compose[@]}" stop worker
run_benchmark queue-seed queue-seed --jobs 40
"${compose[@]}" up --detach worker
queue_started=$(date +%s)
run_benchmark queue-drain queue-wait --timeout 180 &
queue_wait_pid=$!
run_benchmark queue-api-load load --duration 30 --concurrency 10
wait "$queue_wait_pid"
queue_finished=$(date +%s)
printf '{"queue_and_load_wall_seconds":%s}\n' "$((queue_finished - queue_started))" \
  > "$output_dir/queue-wall.json"
curl --fail --silent "http://127.0.0.1:$SMC_AUTOMATION_MAILPIT_UI_PORT/api/v1/messages" \
  > "$output_dir/mailpit-messages.json"

run_benchmark database-inventory database-inventory
docker stats --no-stream --format '{{json .}}' \
  "$project-backend-1" "$project-worker-1" "$project-postgres-1" "$project-garage-1" \
  > "$output_dir/final-docker-stats.jsonl"

echo "P7.2 isolated results: $output_dir"
