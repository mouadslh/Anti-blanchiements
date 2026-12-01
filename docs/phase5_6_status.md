# Relecture des phases 5 et 6 — état de finalisation

**Date :** 28 novembre 2026  
**Base documentaire :** `MASTER_PROMPT_PFA_AML.md` phases 5–6, `Roadmap_PFA_Detection_Blanchiment.md` semaines 5–6, `docs/evaluation_plan.md`, `docs/data_contract.md`, `docs/phase4_model_baselines.md`.

## Phase 5 — Graphe, explications et dashboard

| Responsable | Exigence | État dans le dépôt |
|---|---|---|
| Mouad | Dashboard Grafana provisionné par fichiers | Implémenté et chargé en runtime. Vues : alertes récentes, alertes/jour, features/heure et scores récents. Le filtre temporel couvre le jeu léger (janvier–mars 2027 simulé). |
| Mouad | Alertes live et captures | Le scorer persiste maintenant scores et alertes de façon idempotente dans PostgreSQL; la table des alertes est vérifiée dans Grafana. Une capture visuelle a été vérifiée dans l'interface de la session, mais n'a pas été exportée en fichier PNG dans `docs/`. |
| Mounir | Graphe (cycles, communautés, centralité, flux) | Sept variables d'ego graphe à 7 jours (degrés entrant/sortant, contreparties mutuelles, cycle à deux comptes, réciprocité, volumes entrants/sortants) sont intégrées aux features du modèle et à Spark. Le score règles ajoute des signaux de cycle et de degré élevé. `src/aml/scoring/graph.py` calcule en plus PageRank et communautés pour une analyse NetworkX hors ligne; ceux-ci ne sont pas encore ajoutés au modèle de flux. |
| Mounir | SHAP et explication locale | Le worker XGBoost produit les contributions locales TreeSHAP avec `pred_contribs` (top variables signées). La démo courante utilise la couche règles et indique les règles déclenchées. Compatibilité testée avec l'ancien artefact de démo. |
| Ensemble | Score graphe, explications et alertes au flux | Les variables ego graphe et les règles cycle/degré sont intégrées au score; SHAP et la persistance sont intégrés. PageRank et communautés restent hors du score en ligne. |

**Gate phase 5 : partiellement satisfait.** La démo légère affiche un cas synthétique étiqueté « société écran » (compte `acct-004357`, transaction `tx-00290087`), score règles `0,900`, règles `rapid_in_out` et `high_risk_channel`. Les labels ne sont pas transmis au topic Kafka. PageRank/communautés ne sont pas encore combinés au score, et une capture PNG doit encore être enregistrée dans `docs/`.

## Phase 6 — Évaluation, tests et dérive

| Responsable | Exigence | État dans le dépôt |
|---|---|---|
| Mouad | Tests, CI | Workflow GitHub Actions présent (`.github/workflows/ci.yml`). Exécution locale actuelle : 143 tests réussis, 1 test Spark d'intégration ignoré faute du runtime/dépendances Spark. La CI distante n'a pas été interrogée. |
| Mouad | Débit soutenu, latence p95, redémarrage | Une mesure de démonstration antérieure figure dans `docs/journal.md` (6 000 transactions; latence publiée→score p95 97,557 s, avec rattrapage de lot). Ce n'est pas le protocole de `docs/evaluation_plan.md` (10 minutes, trois répétitions à 100 et 500 événements/s); ce protocole reste à exécuter. |
| Mounir | Métriques finales, plusieurs graines | L'évaluation comparative existe pour le baseline, mais le rapport léger à une graine (`reports/model_comparison_light_seed44.md`) n'est pas une évaluation finale probante. Le lancement full multi-graines a été interrompu à la demande de l'équipe pour éviter un calcul long sur le gros jeu. |
| Mounir | Ablation sans graphe / sans variables de vitesse | Exécutée sur `light`, graine 44. Résultats XGBoost : complet PR-AUC `0,00393`, rappel@50 `0,286`, 1/1 cas; sans graphe PR-AUC `0,00129`, rappel@50 `0`, 0/1; sans vitesse PR-AUC `0,00391`, rappel@50 `0,286`, 1/1. Rapports dans `reports/phase56-light-seed44-ablation.{json,md}`. |
| Mounir | Test adversarial et réentraînement | Exécuté sur `light`, graine 44. Après perturbation du test positif uniquement, le modèle gelé a PR-AUC `0,00403`, rappel@50 `0,286`, 1/1 cas; après adaptation avec positifs d'entraînement perturbés et validation inchangée, PR-AUC `0,00923`, rappel@50 `0,357`, 1/1. Rapport dans `reports/phase56-light-seed44-drift.{json,md}`. |
| Ensemble | Rapport français, version stable | Rapport final de phase 6 et version 1.0 non établis tant que les mesures et les gates ci-dessus manquent. |

**Gate phase 6 : partiellement satisfait pour la démo légère.** Les comparaisons d'ablation et de dérive ci-dessus ne couvrent qu'une graine et un cas de test; elles ne permettent pas de conclure à une performance générale. Le protocole débit/latence p95 et reprise reste à exécuter, de même que la validation multi-graines prévue pour le rapport final. Aucun recalcul `full` n'a été lancé.

## Vérifications effectuées pendant cette relecture

- `.venv/bin/python -m json.tool grafana/provisioning/dashboards/aml-overview.json` — succès.
- Vérification finale : `ruff check .` OK, `compileall` OK, `pytest -q` : `143 passed, 1 skipped`; `docker compose config --quiet` et `git diff --check` OK.
- Exécution demandée sur le profil léger : réentraînement seed 44 avec 27 features en 41,1 s (feature build 36,7 s; fit/calibration 4,1 s); ablation en environ 80 s et dérive en environ 60 s. Mesures machine locale, non comparables à un benchmark de performance stream.
- Compatibilité TreeSHAP vérifiée sur l'artefact de démo historique (20 variables) malgré l'ajout des variables graphe dans le code actuel.
- Docker Desktop : les services Kafka, PostgreSQL, Grafana, Spark et scorer sont démarrés; l'image scorer a été reconstruite sur `linux/aarch64`.
- L'API Grafana confirme le dashboard `aml-overview`; PostgreSQL contient le score et l'alerte du cas `tx-00290087`; l'explication en base liste les deux règles déclenchées. Une feature de contrôle artificielle a été supprimée, seule l'alerte correspondant au cas du simulateur est conservée.
- Jeu léger utilisé pour cette démonstration : 397 k transactions locales existantes. Aucune nouvelle génération ni entraînement full n'a été lancé; le job full multi-graines a été interrompu dès que l'équipe a précisé d'éviter les gros volumes.
- Smoke benchmark local exécuté sur 600 transactions synthétiques, cible 100/s : 600/600 scores (couverture 100 %), durée 29,341 s, débit effectif bout en bout 20,449 scores/s, latence depuis l'accusé producteur p50 23,882 s / p95 27,186 s. Mesure courte, démarrage à chaud et une répétition; elle montre que 100/s n'est pas soutenu par cette configuration. JSON brut : `reports/benchmark-light-seed44.json`.
- `python manage.py up` validé avec Spark et le scorer déjà démarrés après correction de son attente de healthchecks Compose : Kafka round-trip PASS, datasource PostgreSQL Grafana PASS, `Database Connection OK`.
- `ruff check .` — succès; `pytest -q` — 141 réussis, 1 ignoré (test d'intégration Spark).

## Actions restantes avant signature des phases

1. Mounir : interpréter avec prudence les comparaisons une graine/un cas; répéter sur davantage de graines légères si le temps le permet, puis décider si PageRank/communautés valent leur coût.
2. Mouad : enregistrer une capture PNG Grafana sous `docs/` et garder la configuration de démonstration légère reproductible depuis un clone propre.
3. Mounir : exécuter l'évaluation `full` sur au moins 3 graines (5 visées), puis les ablations et le scénario adversarial avec mesures avant/après réentraînement; produire les figures sous `docs/figures/`.
4. Mouad : exécuter le protocole de débit/latence et de reprise décrit dans `docs/evaluation_plan.md`, sur le stack local; joindre les commandes, versions, ressources et résultats.
5. Ensemble : corriger les écarts révélés, relancer CI/tests sur Python 3.11, rédiger le rapport français et valider les phases 5 et 6.

## Commandes locales à faible volume

Ces commandes ciblent la graine 44 du profil `light` déjà généré. Elles n'exécutent pas le profil `full`.

```bash
python -m pip install -e ".[dev,models,streaming]"
AML_SCORING_CONFIG=config/scoring_demo.yaml python manage.py train-scoring
python scripts/run_phase56_light.py ablation --seed 44
python scripts/run_phase56_light.py drift --seed 44
```

Le réentraînement ci-dessus est nécessaire après le changement du vecteur d'entrée vers les nouvelles features graphe. Pour expliquer localement un message C-06 sauvegardé en JSON :

```bash
python scripts/explain_feature.py examples/feature_suspicious.json --model xgboost
```

Pour mesurer un petit lot sur la chaîne Kafka → Spark → scorer, démarrer au préalable le stack et les deux workers dans le même terminal afin que les variables d'environnement s'appliquent :

```bash
python manage.py up
export AML_STREAMING_SOURCE_TOPIC=transactions
export AML_STREAMING_FEATURES_TOPIC=features
export AML_SCORING_INPUT_TOPIC=features
export AML_SCORING_SCORES_TOPIC=scores
export AML_SCORING_ALERTS_TOPIC=alerts
python manage.py stream
python manage.py score
python scripts/benchmark_stream.py --count 600 --rate 100 > reports/benchmark-light.json
```

Sur Windows PowerShell, remplacer `export NAME=value` par `$env:NAME = "value"`. Le benchmark produit 600 transactions synthétiques sans labels; c'est un smoke test court, pas le protocole final 10 minutes × 3 répétitions. Le run seed 44 de cette session n'a tenu que 20,449 scores/s à une cible de 100/s; latence p95 observée 27,186 s. Augmenter les limites de volume ne corrigera pas ce débit : il faut optimiser Spark/scoring ou réduire le trigger/batch, puis mesurer selon le protocole.

L'ablation et la dérive ont été exécutées sur `light` seed 44. La commande `scripts/benchmark_stream.py` mesure une petite exécution locale (600 transactions, 100/s par défaut), mais elle requiert que les topics `transactions` et `scores` existent, ainsi que les workers Spark/scorer configurés pour ces mêmes topics. Ce smoke test n'a pas été exécuté dans cette session; il n'est pas le protocole final 10 minutes × 3 répétitions.
