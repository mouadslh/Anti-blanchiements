# Détection AML en flux — PFA

Projet de simulation et de détection de typologies de blanchiment sur un flux de transactions synthétiques. Les données sont simulées; aucun flux ni label bancaire réel n'est utilisé.

## Démarrage local

Prérequis : Docker avec Docker Compose, et Python 3.11. Sur Windows, Docker Desktop avec WSL2.

Copier `.env.example` vers `.env`, puis lancer :

```text
python manage.py up
```

La commande démarre Kafka (KRaft), PostgreSQL, Grafana et le frontend React. Le tableau de bord est sur http://localhost:8080; Grafana reste accessible sur http://localhost:3000 (identifiants locaux par défaut `admin` / `admin_local_dev`). Changez-les avant tout usage partagé. PostgreSQL est exposé sur le port hôte 5433 par défaut (`POSTGRES_PORT`), afin d'éviter le conflit courant avec une installation locale.

Pour démarrer les workers du pipeline complet (Spark puis le scorer), utiliser :

```text
python manage.py stream
python manage.py score
```

Le scorer lit le topic Kafka `features`, qui est le topic de sortie de Spark. Le frontend lit les scores/alertes réels dans PostgreSQL et actualise les cartes automatiquement. Les catégories de blanchiment sont rapprochées après scoring avec le fichier de vérité terrain du profil de test léger; elles ne sont pas utilisées par le modèle. La section d'évaluation lit le rapport JSON généré par les tests de modèle s'il existe.

Si les fichiers du jeu de test léger ne sont pas encore générés :

```text
python manage.py simulate --profile light --seed 44 --report
```

Pour la démonstration enrichie, lancer `bash scripts/start_demo_light.sh`. Le script reconstruit le frontend et l'API, crée un topic isolé, redémarre Spark avec un checkpoint dédié, lance le scorer sur le topic `features`, puis ne rejoue que les transactions effectivement étiquetées du profil light seed 44 (255 événements, environ 26 secondes à 10 événements/s). Les vrais résultats peuvent mettre plusieurs micro-batches à apparaître. Un rejeu répété réutilise les mêmes identifiants, et les scores/alertes en base sont enregistrés de façon idempotente.

Dans l'interface, sélectionner une ligne de la liste **Alertes récentes** ouvre une fenêtre de détail lue depuis PostgreSQL et les fichiers synthétiques : transaction, montant, canal, source/destination, score, justification du modèle, règles déclenchées et contexte de label de test. Les étiquettes sont explicitement marquées comme vérité terrain synthétique.

Le dashboard affiche uniquement les alertes et scores écrits par le pipeline, les cinq catégories présentes dans les labels réellement générés, et les résultats du rapport de test présent dans `reports/`. Il ne crée pas de fausses alertes de démonstration.

Commandes : `python manage.py down`, `python manage.py reset` (supprime aussi les volumes), `python manage.py test`, `python manage.py simulate`, `python manage.py train-scoring`, `python manage.py evaluate-scoring`.

Les limites mémoire Compose de cette phase totalisent 3,5 Gio (Kafka 2 Gio, PostgreSQL 1 Gio, Grafana 512 Mio), sous le plafond visé de 6 Gio pour la pile. Le dernier relevé local (`docker stats`) était d’environ 519 Mio au total.
