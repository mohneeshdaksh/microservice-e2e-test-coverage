# source this file (bash) before using docker compose on this stack
SYSTEM_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export JACOCO_DIR=$(cd "$SYSTEM_DIR/../.." && pwd)/jacoco
export COMPOSE_FILE=docker-compose.yml:docker-compose.override.telemetry.yml:$SYSTEM_DIR/stack/docker-compose.override.jaeger.yml:$SYSTEM_DIR/stack/docker-compose.override.jacoco.yml
export COMPOSE_PARALLEL_LIMIT=2
