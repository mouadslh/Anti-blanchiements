"""Read-only API for the AML dashboard: live PostgreSQL outputs plus generated test labels."""

from __future__ import annotations

import csv
import json
import os
from collections import Counter, defaultdict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

SCENARIOS = {
    "structuring": ("Fractionnement", "Dépôts répétés de montants proches du seuil simulé."),
    "layering": ("Empilement de transferts", "Chaînes de transferts et branches destinées à brouiller l’origine."),
    "mule": ("Comptes relais", "Réception de fonds suivie d’un transfert ou retrait rapide."),
    "round_tripping": ("Flux circulaires", "Fonds transférés en boucle vers leur point de départ."),
    "shell_company": ("Sociétés écran", "Sociétés à activité de façade et flux sans justification visible."),
}

app = FastAPI(title="AML Dashboard API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def connect() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "postgres"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "aml"),
        user=os.getenv("POSTGRES_USER", "aml"),
        password=os.getenv("POSTGRES_PASSWORD", "aml_local_dev"),
        connect_timeout=3,
    )


def jsonable(value: Any) -> Any:
    if isinstance(value, (datetime,)):
        return value.isoformat()
    if isinstance(value, (dict, list, tuple)):
        return json.loads(json.dumps(value, default=str))
    return value


def load_test_labels() -> tuple[list[dict[str, str]], list[str]]:
    rows: list[dict[str, str]] = []
    files: list[str] = []
    labels_dir = Path(os.getenv("LABELS_DIR", "/app/data/labels"))
    seed = os.getenv("LABELS_SEED", "44")
    for path in sorted(labels_dir.glob(f"labels-light-seed{seed}.csv")):
        with path.open(encoding="utf-8", newline="") as handle:
            rows.extend(csv.DictReader(handle))
        files.append(path.name)
    return rows, files


@lru_cache(maxsize=1)
def load_labelled_transactions() -> tuple[dict[str, dict[str, str]], dict[str, list[dict[str, str]]]]:
    """Read generated test events for labelled accounts once, for drill-down only."""
    labels, _ = load_test_labels()
    account_ids = {row["account_id"] for row in labels if row.get("account_id")}
    transaction_ids = {row["tx_id"] for row in labels if row.get("tx_id")}
    seed = os.getenv("LABELS_SEED", "44")
    path = Path(os.getenv("TRANSACTIONS_DIR", "/app/data/transactions")) / f"dataset-light-seed{seed}.csv"
    by_tx: dict[str, dict[str, str]] = {}
    by_account: dict[str, list[dict[str, str]]] = defaultdict(list)
    if not path.exists():
        return by_tx, by_account
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source = row.get("source_account_id", "")
            target = row.get("target_account_id", "")
            tx_id = row.get("tx_id", "")
            if tx_id in transaction_ids or source in account_ids or target in account_ids:
                by_tx[tx_id] = row
                if source in account_ids:
                    by_account[source].append(row)
                if target in account_ids and target != source:
                    by_account[target].append(row)
    return by_tx, by_account


def alert_detail(tx_id: str, account_id: str) -> dict[str, Any]:
    try:
        with connect() as db:
            row = db.execute(
                """SELECT tx_id, account_id, risk_score, model_versions, explanation, alerted_at
                   FROM alerts WHERE tx_id = %s AND account_id = %s
                   ORDER BY alerted_at DESC LIMIT 1""",
                (tx_id, account_id),
            ).fetchone()
    except Exception as exc:  # pragma: no cover - depends on live service state
        raise HTTPException(status_code=503, detail="Résultat d’alerte indisponible") from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Alerte introuvable dans PostgreSQL")

    labels, _ = load_test_labels()
    exact = [item for item in labels if item.get("tx_id") == tx_id]
    by_tx, by_account = load_labelled_transactions()
    transaction = by_tx.get(tx_id)
    if transaction is None:
        relevant = by_account.get(account_id, [])
        transaction = next((item for item in relevant if item.get("tx_id") == tx_id), None)
    context = exact
    if not context:
        context = [item for item in labels if item.get("account_id") == account_id]
    typologies = sorted({item["scenario"] for item in context if item["scenario"] in SCENARIOS})

    related = []
    if transaction:
        event_time = datetime.fromisoformat(transaction["timestamp"])
        related = sorted(
            by_account.get(account_id, []),
            key=lambda item: abs((datetime.fromisoformat(item["timestamp"]) - event_time).total_seconds()),
        )[:8]

    explanation_data = row[4] if isinstance(row[4], dict) else {}
    return {
        "tx_id": row[0], "account_id": row[1], "risk_score": float(row[2]),
        "threshold": explanation_data.get("threshold"),
        "model": row[3], "explanation": explanation_data, "timestamp": jsonable(row[5]),
        "typologies": typologies,
        "label_context": [
            {key: item.get(key) for key in ("scenario", "role", "case_id", "sophistication", "start_ts", "end_ts")}
            for item in context[:5]
        ],
        "transaction": transaction,
        "related_transactions": related,
        "detail_source": "alerte PostgreSQL, transaction et labels issus du simulateur de test",
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    try:
        with connect() as db:
            db.execute("SELECT 1")
    except Exception as exc:  # pragma: no cover - depends on live service state
        raise HTTPException(status_code=503, detail="PostgreSQL indisponible") from exc
    return {"status": "ok", "source": "postgresql"}


@app.get("/api/alerts/{tx_id}")
def get_alert_detail(tx_id: str, account_id: str) -> dict[str, Any]:
    return alert_detail(tx_id, account_id)


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    try:
        with connect() as db:
            existing = {
                table: db.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0] is not None
                for table in ("alerts", "scores", "account_features_stream")
            }
            alert_rows = db.execute(
                """SELECT tx_id, account_id, risk_score, model_versions, explanation, alerted_at
                   FROM alerts ORDER BY alerted_at DESC"""
            ).fetchall() if existing["alerts"] else []
            score_rows = db.execute(
                """SELECT tx_id, account_id, risk_score, model_versions, scored_at
                   FROM scores ORDER BY scored_at DESC"""
            ).fetchall() if existing["scores"] else []
            totals = tuple(
                db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] if exists else 0
                for table, exists in existing.items()
            )
    except Exception as exc:  # pragma: no cover - depends on live service state
        raise HTTPException(status_code=503, detail="Résultats du pipeline indisponibles") from exc

    labels, files = load_test_labels()
    labelled_tx_ids = sorted({row["tx_id"] for row in labels if row.get("tx_id")})
    if labelled_tx_ids:
        try:
            with connect() as db:
                tested_scores = db.execute(
                    """SELECT tx_id, account_id, risk_score FROM scores
                       WHERE tx_id = ANY(%s)""",
                    (labelled_tx_ids,),
                ).fetchall()
                tested_alerts = db.execute(
                    """SELECT tx_id, account_id, risk_score, explanation, alerted_at
                       FROM alerts WHERE tx_id = ANY(%s)""",
                    (labelled_tx_ids,),
                ).fetchall()
        except Exception as exc:  # pragma: no cover - depends on live service state
            raise HTTPException(status_code=503, detail="Scores du jeu de test indisponibles") from exc
    else:
        tested_scores, tested_alerts = [], []

    score_keys = {(tx_id, account_id) for tx_id, account_id, _ in tested_scores}
    alert_by_key = {(tx_id, account_id): (risk, explanation, timestamp)
                    for tx_id, account_id, risk, explanation, timestamp in tested_alerts}
    labels_by_scenario: dict[str, list[dict[str, str]]] = defaultdict(list)
    for label in labels:
        if label.get("tx_id") and label.get("scenario") in SCENARIOS:
            labels_by_scenario[label["scenario"]].append(label)
    case_types: dict[str, set[str]] = defaultdict(set)
    for label in labels:
        if label.get("scenario") in SCENARIOS:
            case_types[label.get("case_id", label["scenario"])].add(label["scenario"])
    tested_by_scenario: dict[str, dict[str, Any]] = {}
    for scenario in SCENARIOS:
        scenario_labels = labels_by_scenario[scenario]
        score_labels = [
            item for item in scenario_labels
            if (item["tx_id"], item["account_id"]) in score_keys
        ]
        alert_labels = [
            item for item in scenario_labels
            if (item["tx_id"], item["account_id"]) in alert_by_key
        ]
        tested_by_scenario[scenario] = {
            "test_transactions": len({item["tx_id"] for item in scenario_labels}),
            "scored_transactions": len({item["tx_id"] for item in score_labels}),
            "alerted_transactions": len({item["tx_id"] for item in alert_labels}),
            "cases": len({item["case_id"] for item in scenario_labels}),
            "alerted_cases": len({item["case_id"] for item in alert_labels}),
        }
    by_tx: dict[str, list[dict[str, str]]] = defaultdict(list)
    by_account: dict[str, list[dict[str, str]]] = defaultdict(list)
    for label in labels:
        if label.get("tx_id"):
            by_tx[label["tx_id"]].append(label)
        by_account[label["account_id"]].append(label)

    def classify(tx_id: str, account_id: str, ts: datetime) -> list[dict[str, str]]:
        found = by_tx.get(tx_id, [])
        if not found:
            for label in by_account.get(account_id, []):
                try:
                    start = datetime.fromisoformat(label["start_ts"])
                    end = datetime.fromisoformat(label["end_ts"])
                    if start <= ts.replace(tzinfo=ts.tzinfo or UTC) <= end:
                        found.append(label)
                except (TypeError, ValueError):
                    continue
        return found

    alerts: list[dict[str, Any]] = []
    detected: Counter[str] = Counter()
    for tx_id, account_id, risk, versions, explanation, alerted_at in alert_rows:
        explanation_data = explanation if isinstance(explanation, dict) else {}
        labels_for_alert = classify(tx_id, account_id, alerted_at)
        types = sorted({item["scenario"] for item in labels_for_alert})
        detected.update(types)
        alerts.append({
            "tx_id": tx_id,
            "account_id": account_id,
            "risk_score": float(risk),
            "threshold": explanation_data.get("threshold"),
            "model": versions,
            "explanation": explanation_data,
            "timestamp": jsonable(alerted_at),
            "typologies": types,
            "label_source": "jeu de test généré" if types else None,
        })

    typologies = [
        {
            "id": scenario,
            "name": title,
            "description": description,
            **tested_by_scenario[scenario],
            "alerts": detected[scenario],
        }
        for scenario, (title, description) in SCENARIOS.items()
    ]

    scores_by_day: Counter[str] = Counter()
    alerts_by_day: Counter[str] = Counter()
    for row in score_rows:
        scores_by_day[row[4].date().isoformat()] += 1
    for row in alert_rows:
        alerts_by_day[row[5].date().isoformat()] += 1
    daily = [
        {"date": day, "scores": scores_by_day[day], "alerts": alerts_by_day[day]}
        for day in sorted(set(scores_by_day) | set(alerts_by_day))[-30:]
    ]

    return {
        "updated_at": datetime.now(UTC).isoformat(),
        "source": "PostgreSQL + fichiers de labels du simulateur light",
        "totals": {
            "alerts": totals[0], "scores": totals[1], "features": totals[2],
            "test_labels": len(labelled_tx_ids), "test_cases": len(case_types),
            # Compare transaction counts to transaction counts (one tx can yield
            # separate feature/score rows for both participant accounts).
            "test_scored": len({tx_id for tx_id, _, _ in tested_scores}),
            "test_alerts": len({tx_id for tx_id, *_ in tested_alerts}),
        },
        "label_files": files,
        "typologies": typologies,
        "alerts_list": alerts,
        "daily": daily,
        "scores_list": [
            {
                "tx_id": tx_id, "account_id": account_id, "risk_score": float(risk),
                "model": versions, "timestamp": jsonable(scored_at),
            }
            for tx_id, account_id, risk, versions, scored_at in score_rows
        ],
    }
