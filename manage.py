"""Cross-platform project command entry point (Python standard library only)."""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

ROOT = Path(__file__).resolve().parent
TOPICS = ("transactions", "features", "scores", "alerts")


def load_env() -> None:
    """Load simple KEY=VALUE entries so CLI checks share Compose's .env settings."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def run(command: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
    )


def compose(*args: str, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return run(["docker", "compose", *args], check=check, capture=capture)


def wait_for_services() -> None:
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline:
        result = compose("ps", "--format", "json", capture=True)
        try:
            services = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
            required = {"kafka", "postgres", "grafana"}
            healthy = {
                item.get("Service")
                for item in services
                if "healthy" in item.get("Health", "")
            }
            if required.issubset(healthy):
                return
        except json.JSONDecodeError:
            pass
        time.sleep(3)
    raise RuntimeError("Services did not all become healthy within 150 seconds")


def kafka(*args: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return compose("exec", "-T", "kafka", "/opt/kafka/bin/" + args[0], *args[1:], capture=capture)


def phase0_smoke() -> None:
    """Create topics, round-trip a message, and check Grafana's provisioned datasource."""
    for topic in TOPICS:
        kafka("kafka-topics.sh", "--bootstrap-server", "localhost:9092", "--create", "--if-not-exists", "--topic", topic)
    topic = "_phase0_smoke"
    kafka("kafka-topics.sh", "--bootstrap-server", "localhost:9092", "--create", "--if-not-exists", "--topic", topic)
    marker = "phase0-smoke-ok"
    producer = ["docker", "compose", "exec", "-T", "kafka", "/opt/kafka/bin/kafka-console-producer.sh", "--bootstrap-server", "localhost:9092", "--topic", topic]
    subprocess.run(producer, cwd=ROOT, input=marker + "\n", text=True, check=True, stdout=subprocess.DEVNULL)
    consumer = kafka("kafka-console-consumer.sh", "--bootstrap-server", "localhost:9092", "--topic", topic,
                     "--from-beginning", "--max-messages", "1", "--timeout-ms", "15000", capture=True)
    if marker not in consumer.stdout:
        raise RuntimeError("Kafka smoke message was not consumed")
    print("Kafka topic creation and publish/consume: PASS")
    request = urllib.request.Request("http://localhost:3000/api/datasources", headers={
        "Authorization": "Basic " + base64.b64encode(
            ("admin:" + os.environ.get("GRAFANA_ADMIN_PASSWORD", "admin_local_dev")).encode()
        ).decode()
    })
    with urllib.request.urlopen(request, timeout=10) as response:
        datasources = json.loads(response.read())
    datasource = next(
        (item for item in datasources if item.get("uid") == "aml-postgres"), None
    )
    if not datasource:
        raise RuntimeError("Grafana is healthy but has no provisioned PostgreSQL datasource")
    health_request = urllib.request.Request(
        "http://localhost:3000/api/datasources/uid/aml-postgres/health",
        headers=request.headers,
    )
    with urllib.request.urlopen(health_request, timeout=10) as response:
        health = json.loads(response.read())
    if health.get("status") != "OK":
        raise RuntimeError(f"Grafana PostgreSQL datasource check failed: {health}")
    print("Grafana PostgreSQL datasource provisioned: PASS")
    print(f"Grafana to PostgreSQL connection: {health['message']}")


def main() -> int:
    load_env()
    parser = argparse.ArgumentParser(description="AML project command line")
    parser.add_argument("command", choices=("up", "down", "simulate", "train", "train-scoring", "evaluate", "evaluate-scoring", "test", "reset", "stream", "score"))
    parser.add_argument("--report", action="store_true", help="Print a simulation statistics report")
    parser.add_argument("--report-output", type=Path, help="Also save the JSON report at this path")
    parser.add_argument("--profile", choices=("light", "full"), default="light", help="Simulation population profile")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    parser.add_argument("--output", type=Path, help="CSV output path (default: data/transactions/dataset-<profile>-seed<seed>.csv, or normal-... with --normal-only)")
    parser.add_argument("--normal-only", action="store_true", help="Generate normal behaviour only: no AML scenario, no labels")
    parser.add_argument("--scenario-config", type=Path, help="YAML overrides for the AML scenarios (see config/simulator.yaml)")
    parser.add_argument("--labels-output", type=Path, help="Ground-truth labels CSV (default: data/labels/labels-<profile>-seed<seed>.csv)")
    parser.add_argument("--replay", action="store_true", help="Replay the generated CSV to Kafka")
    parser.add_argument("--store-raw", action="store_true", help="Idempotently store generated events in PostgreSQL")
    parser.add_argument("--rate", type=int, default=100, help="Kafka replay rate, 1 to 500 events/second")
    parser.add_argument("--topic", default="transactions", help="Kafka topic for --replay")
    parser.add_argument("--duration", type=float, help="Stop Kafka replay after this many seconds")
    args = parser.parse_args()
    try:
        if args.command == "up":
            compose("up", "-d")
            wait_for_services()
            phase0_smoke()
            postgres_port = os.environ.get("POSTGRES_PORT", "5433")
            print(f"Stack is ready: dashboard http://localhost:8080; Grafana http://localhost:3000; PostgreSQL localhost:{postgres_port}; Kafka localhost:9092")
        elif args.command == "down":
            compose("down")
        elif args.command == "reset":
            compose("down", "-v")
        elif args.command == "stream":
            # The optional profile keeps the Spark worker out of the base stack.
            compose("--profile", "streaming", "up", "-d", "--build", "spark")
            print("Job Spark lancé. Logs : docker compose --profile streaming logs -f spark")
        elif args.command == "score":
            compose("--profile", "scoring", "up", "-d", "--build", "scorer")
            print("Scorer Kafka lancé. Logs : docker compose --profile scoring logs -f scorer")
        elif args.command == "test":
            suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
            return 0 if result.wasSuccessful() else 1
        elif args.command == "train":
            # Offline baseline: rules, Isolation Forest, XGBoost (needs `pip install -e ".[models]"`).
            from aml.models.pipeline import run_baseline, write_report

            stem = f"{args.profile}-seed{args.seed}"
            transactions_path = args.output or ROOT / "data" / "transactions" / f"dataset-{stem}.csv"
            labels_path = args.labels_output or ROOT / "data" / "labels" / f"labels-{stem}.csv"
            for required in (transactions_path, labels_path):
                if not Path(required).exists():
                    raise ValueError(
                        f"{required} not found: run `python manage.py simulate --profile "
                        f"{args.profile} --seed {args.seed}` first"
                    )
            report = run_baseline(
                transactions_path, labels_path, seed=args.seed, profile=args.profile,
                artifacts_dir=ROOT / "artifacts" / "models" / stem,
            )
            report_path = args.report_output or ROOT / "reports" / f"phase4_baseline_{stem}.json"
            write_report(report, report_path)
            print(f"Rapport enregistré : {report_path}")
            for layer, content in report["layers"].items():
                test = content["test"]
                print(
                    f"{layer:17s} PR-AUC test={test['ranking']['pr_auc']} "
                    f"cas détectés={test['operating_point']['cases_detected']}/"
                    f"{test['operating_point']['cases']}"
                )
        elif args.command == "train-scoring":
            from aml.scoring.models import load_config, train_all

            result = train_all(load_config(os.environ.get("AML_SCORING_CONFIG", "config/scoring_baselines.yaml")))
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif args.command in {"evaluate", "evaluate-scoring"}:
            from aml.scoring.models import evaluate_all, load_config

            config = load_config(os.environ.get("AML_SCORING_CONFIG", "config/scoring_baselines.yaml"))
            report = evaluate_all(config)
            print(f"Rapport d'évaluation : {ROOT / config['report_markdown']}")
            print(json.dumps(report["aggregate_test"], indent=2, ensure_ascii=False))
        elif args.command == "simulate":
            from aml.simulator.dataset import build_dataset, write_dataset
            from aml.simulator.labels import scenario_report
            from aml.simulator.normal import (
                generate_transactions,
                publish_kafka,
                report_json,
                store_postgres,
                summarize_csv,
                write_csv,
            )
            from aml.simulator.scenario_config import load_config_file

            stem = f"{args.profile}-seed{args.seed}"
            if args.normal_only:
                output = args.output or ROOT / "data" / "transactions" / f"normal-{stem}.csv"
                count = write_csv(generate_transactions(profile=args.profile, seed=args.seed), output)
                print(f"{count} transaction(s) normales écrites dans {output}")
                manifest = None
            else:
                output = args.output or ROOT / "data" / "transactions" / f"dataset-{stem}.csv"
                labels_output = args.labels_output or ROOT / "data" / "labels" / f"labels-{stem}.csv"
                manifest_output = labels_output.with_suffix(".manifest.json")
                config = load_config_file(args.scenario_config) if args.scenario_config else None
                dataset = build_dataset(args.profile, args.seed, config)
                manifest = write_dataset(dataset, output, labels_output, manifest_output)
                rates = manifest["rates"]
                print(f"{rates['total_transactions']} transaction(s) écrites dans {output} "
                      f"(dont {rates['labeled_transactions']} de scénario)")
                print(f"Labels séparés du flux : {labels_output} ; manifeste : {manifest_output}")
                print(f"Comptes étiquetés : {rates['labeled_accounts']} ({rates['account_rate']:.2%}) ; "
                      f"transactions de scénario : {rates['transaction_rate']:.3%}")
            if args.report:
                report = summarize_csv(output)
                if manifest is not None:
                    report.update(scenario_report(manifest))
                report["external_dataset"] = {
                    "name": "SAML-D",
                    "role": "benchmark_and_calibration_reference_only",
                    "primary_dataset": False,
                    "downloaded_or_included": False,
                    "used_to_generate_or_replay": False,
                    "note": (
                        "The v1 dataset is locally simulated in MAD with Moroccan city names; "
                        "SAML-D is a comparison reference only."
                    ),
                }
                rendered_report = report_json(report)
                print(rendered_report)
                if args.report_output:
                    args.report_output.parent.mkdir(parents=True, exist_ok=True)
                    args.report_output.write_text(rendered_report + "\n", encoding="utf-8")
                    print(f"Rapport JSON enregistré : {args.report_output}")
            if args.replay:
                bootstrap_servers = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
                sent = publish_kafka(output, rate=args.rate, bootstrap_servers=bootstrap_servers,
                                     duration=args.duration, topic=args.topic)
                print(f"{sent} transaction(s) publiées dans Kafka:{args.topic}")
            if args.store_raw:
                dsn = os.environ.get("DATABASE_URL") or (
                    f"host={os.environ.get('POSTGRES_HOST', 'localhost')} "
                    f"port={os.environ.get('POSTGRES_PORT', '5433')} "
                    f"dbname={os.environ.get('POSTGRES_DB', 'aml')} "
                    f"user={os.environ.get('POSTGRES_USER', 'aml')} "
                    f"password={os.environ.get('POSTGRES_PASSWORD', 'aml_local_dev')}"
                )
                inserted = store_postgres(output, dsn=dsn)
                print(f"{inserted} transaction(s) brutes insérées (les tx_id déjà présents sont ignorés)")
        else:
            print(f"'{args.command}' is a Phase 0 skeleton; implemented in its scheduled phase.", file=sys.stderr)
            return 2
    except (subprocess.CalledProcessError, RuntimeError, OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
