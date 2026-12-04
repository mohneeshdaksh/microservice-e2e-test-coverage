#!/bin/bash
# Deletes this stack's containers and data volumes, then starts everything fresh in batches.
BASE=$(cd "$(dirname "$0")/.." && pwd)                 # repository root, wherever it is cloned
T=$BASE/systems/${SYSTEM:-trainticket-aitest}         # the system under test
source $T/stack/stack-env.sh
source $T/stack/tracing-env.sh
cd "$BASE/repositories/train-ticket-aitest" || exit 1
docker compose config -q || exit 1

echo "This DELETES all containers of train-ticket-aitest and these volumes:"
for c in $(docker compose ps -aq); do docker inspect $c --format '{{range .Mounts}}{{if eq .Type "volume"}}{{println .Name}}{{end}}{{end}}'; done | grep . | sort -u
read -p "Type yes to continue: " answer
[ "$answer" = "yes" ] || { echo "Nothing changed."; exit 0; }

start_batch() {
  docker compose up -d --no-build "$@"
  for s in "$@"; do
    c=train-ticket-aitest-$s-1
    for i in $(seq 1 60); do docker logs $c 2>&1 | grep -q " Started " && break; sleep 5; done
    docker logs $c 2>&1 | grep -q " Started " && echo "  $s started" || echo "  $s NOT STARTED"
  done
}

date -u +"reset began %H:%M:%S UTC"
docker compose down -v
docker compose up -d --no-build consul mysql rabbitmq jaeger otelcol prometheus grafana opensearch
echo "waiting for MySQL..."
for i in $(seq 1 60); do [ "$(docker inspect -f '{{.State.Health.Status}}' mysql_db 2>/dev/null)" = "healthy" ] && break; sleep 5; done
sleep 30
start_batch ts-auth-service ts-user-service ts-new-gateway ts-config-service ts-station-service ts-route-service
start_batch ts-order-service ts-order-related-service ts-travel-service ts-contacts-service ts-price-service ts-security-service ts-assurance-service ts-food-service
start_batch ts-admin-service ts-cancel-service ts-consign-service ts-delivery-service ts-notification-service ts-preserve-service ts-rebook-service
docker compose up -d --no-build ts-ui-service
sleep 30

echo "== checks"
echo "containers running: $(docker ps -q | wc -l)   (expect 30)"
bad=0; for c in $(docker ps --format '{{.Names}}' | grep -- '-ts-'); do n=$(docker logs $c 2>&1 | grep -c 'Invalid trace method config'); bad=$((bad+n)); done
echo "invalid tracing-list warnings: $bad   (expect 0)"
echo "admin controller in admin tracing list: $(docker inspect train-ticket-aitest-ts-admin-service-1 --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -c 'AdminBasicInfoController\[')   (expect 1)"
curl -s -o /dev/null -w "admin login: HTTP %{http_code}   (expect 200)\n" -X POST http://localhost:8888/api/v1/users/login -H "Content-Type: application/json" -d '{"username":"admin","password":"222222"}'
echo "== rows per database (approximate)"
docker exec mysql_db mysql -uroot -p'admin@123#' -N -e "SELECT table_schema, SUM(table_rows) FROM information_schema.tables WHERE table_schema LIKE 'ts-%' GROUP BY table_schema ORDER BY table_schema;" 2>/dev/null
date -u +"reset finished %H:%M:%S UTC"
