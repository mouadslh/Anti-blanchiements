#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

SEED=44
RUN_ID="$(date -u +%Y%m%d%H%M%S)"
TOPIC="aml-light-seed-${SEED}-${RUN_ID}-transactions"
PYTHON="${PYTHON:-.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo "Python introuvable : crée d'abord l'environnement .venv, ou passe PYTHON=/chemin/vers/python" >&2
  exit 1
fi

echo "[1/5] Build et démarrage de l'interface et de l'API PostgreSQL"
docker compose up -d --build dashboard-api frontend

echo "[2/5] Création d'un topic isolé pour les transactions de test AML"
docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create --if-not-exists --topic "$TOPIC" --partitions 1 --replication-factor 1

echo "[3/5] Démarrage de Spark sur le topic isolé et du scorer sur 'features'"
export AML_STREAMING_SOURCE_TOPIC="$TOPIC"
export AML_STREAMING_FEATURES_TOPIC=features
export AML_STREAMING_CHECKPOINT_LOCATION="/state/dashboard-light-seed${SEED}-${RUN_ID}"
export AML_SCORING_INPUT_TOPIC=features
export AML_SCORING_SCORES_TOPIC=scores
export AML_SCORING_ALERTS_TOPIC=alerts
"$PYTHON" manage.py stream
"$PYTHON" manage.py score

echo "Attente du démarrage réel de Spark et du scorer"
ready=0
for _ in {1..120}; do
  spark_logs="$(docker compose --profile streaming logs --no-color --tail=80 spark 2>/dev/null || true)"
  scorer_logs="$(docker compose --profile scoring logs --no-color --tail=80 scorer 2>/dev/null || true)"
  if grep -q "started query=.*source=${TOPIC}" <<<"$spark_logs" \
    && grep -q "started input=features" <<<"$scorer_logs"; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" != 1 ]]; then
  echo "Spark ou le scorer n'est pas prêt; arrêt avant publication pour ne pas perdre le rejeu." >&2
  docker compose --profile streaming --profile scoring logs --tail=80 spark scorer >&2
  exit 1
fi

echo "[4/5] Publication à débit modéré des seuls événements de scénario du jeu light"
"$PYTHON" scripts/replay_light_scenarios.py --seed "$SEED" --topic "$TOPIC" --rate 10

echo "[5/5] Attente du traitement Spark des derniers micro-batches"
echo "L'interface se rafraîchit automatiquement : http://localhost:8080"
echo "Logs utiles : docker compose --profile streaming --profile scoring logs -f spark scorer"
echo "État du pipeline : docker compose ps"
