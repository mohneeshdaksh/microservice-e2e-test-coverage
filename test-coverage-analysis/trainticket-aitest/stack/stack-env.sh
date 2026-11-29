export COMPOSE_FILE=docker-compose.yml:docker-compose.override.telemetry.yml:$HOME/research-assistant-work/test-coverage-analysis/trainticket-aitest/stack/docker-compose.override.jaeger.yml:$HOME/research-assistant-work/test-coverage-analysis/trainticket-aitest/stack/docker-compose.override.jacoco.yml
export COMPOSE_PARALLEL_LIMIT=2
