# Journal de bord

## 2026-11-07 — Phase 0 (bootstrap)

- Création de la structure initiale, de la CLI Python, du squelette CI, de la configuration Docker et du README.
- Décisions détaillées dans `docs/decisions.md`.
- `python3 manage.py test` : 3 tests réussis.
- `python3 manage.py up` : pile lancée; topics `transactions`, `features`, `scores`, `alerts` créés; publication/consommation Kafka réussie; datasource PostgreSQL provisionnée et connexion Grafana confirmée (`Database Connection OK`).
- `docker buildx imagetools inspect` confirme les plateformes `linux/amd64` et `linux/arm64` pour chaque tag retenu.
- Mesure `docker stats --no-stream` : dernier relevé à environ 519 Mio (Kafka 385,3 Mio, PostgreSQL 29,5 Mio, Grafana 104,5 Mio; limites cumulées configurées : 3,5 Gio). La consommation varie selon l’activité du broker.
- Premier démarrage bloqué par le port hôte 5432 déjà utilisé; PostgreSQL est donc publié en 5433 par défaut, configurable via `POSTGRES_PORT`.
- Dépôt local initialisé et `origin` configuré vers l'URL fournie. Le commit de bootstrap `e6d5b3e` a été poussé sur `main`. L'accès GitHub a d'abord échoué par DNS dans l'environnement restreint, puis le push a réussi avec l'accès réseau autorisé.

## 2026-11-08 — Phase 1 : notions Kafka et Spark (Mouad)

- Créé `docs/phase1_streaming_fundamentals.md` sur une branche de tâche dédiée `task/mouad-kafka-spark-fundamentals`, à partir du dernier `origin/main`.
- Résumé des topics, partitions, clés, offsets, consumer groups, temps événementiel, fenêtres glissantes, watermarks, micro-batches et checkpoints, avec application au pipeline AML.
- Sources consultées : documentation officielle Apache Kafka 4.3 et Apache Spark 4.3 / API PySpark.
- Relevé les questions à résoudre avant de figer le contrat : divergence de schéma et de clé entre le prompt maître et `specification_technique_aml.md`, sémantique temporelle, forme des fenêtres, retard watermark, idempotence PostgreSQL et nombre de partitions.
- Aucune modification de Docker ou de `.env`; aucun choix de contrat v1 n'a été figé. Travail documentaire seulement; aucun test de code n'était applicable.
- Mise à jour de la note avec une introduction expliquant son importance et le rôle de Mouad, puis ajout de réponses au regard du prompt maître pour le schéma, l'horodatage, les fenêtres, le watermark, les checkpoints, les doublons PostgreSQL et les partitions.
- La vérification CI de la pull request existante a révélé un échec Ruff préexistant sur l'ordre des imports de `manage.py`; ordre corrigé dans la branche propre pour obtenir une CI vérifiable avant fusion.
- Le contrôle CI de la PR #2 a ensuite révélé que pytest ne trouvait pas `manage` lors de la collecte des tests. Ajout de la racine du dépôt à `pythonpath` dans la configuration pytest pour rendre la collecte déterministe en CI.

## 2026-11-08 — Phase 1 (sources AML et catalogue des typologies)

**Phase :** Phase 1 (semaine 1, côté Mounir). Ticket Jira « Sources AML et catalogue des typologies ».

**Travail réalisé**

- Création de `docs/typologies.md` (v1.1) : cadre de référence, fiches des cinq scénarios (fractionnement, layering, comptes relais, flux circulaires, sociétés écran) avec fonctionnement simulé, signaux observables rattachés aux variables du projet et paramètres (plage et valeur par défaut), trois niveaux de sophistication (faible, moyen, élevé), état de l'art règles / apprentissage automatique / graphes, jeux de données synthétiques publics avec licences et limites, hypothèses, points ouverts.
- Relecture du texte consolidé de la loi 43-05 (modifiée par la loi 12-18) sur le site du ministère de la Justice. Constats utiles au projet :
  - la loi ne fixe aucun montant minimal pour la déclaration de soupçon (art. 9) ;
  - les seuils chiffrés présents (30 000 MAD casinos, 150 000 MAD négociants en pierres et métaux précieux, art. 5) ne concernent pas les dépôts bancaires ;
  - l'organe national est l'ANRF, qui remplace la dénomination UTRF (art. 14 et 39).
- Décision de rédaction : `REPORTING_THRESHOLD` (100 000 MAD) est documenté comme **hypothèse de simulation, non comme obligation légale**.
- Sources GAFI relues : annexe E du rapport GAFI/Egmont de 2018 (indicateurs de sociétés écran et de transactions cycliques), résumé exécutif du rapport *Professional Money Laundering* (2018), numérotation des Recommandations (R.10, R.20, R.24, R.25).
- Références marocaines complémentaires : liste officielle des textes de vigilance de Bank Al-Maghrib, rapport d'évaluation mutuelle de 2019 (existence), statut du Maroc auprès du GAFI (liste grise de février 2021 à février 2023, à confirmer sur fatf-gafi.org).
- Licences vérifiées : AMLworld/IBM (données CDLA-Sharing-1.0), SAML-D (CC BY-NC-SA 4.0), AMLSim (Apache-2.0), AMLGentex (code Apache-2.0, licence des données non établie).
- Décision proposée sur les taux et volumes (à valider par l'équipe) : à 0,5 % de 5 000 comptes, les tailles de cas du catalogue ne permettent d'injecter qu'environ 3 cas au total, donc pas un cas par scénario. Proposition : piloter par nombre de cas, profil `light` (5 000 clients, 1 cas par scénario, environ 0,76 % des comptes) et profil `full` (20 000 clients, 15 cas, environ 0,57 % des comptes), au moins 3 graines (5 visées), intervalles de Wilson. Le « 0,1 % » de la feuille de route se lit comme un taux de transactions (même ordre que SAML-D et IBM).

**Sources consultées** (liens dans `docs/typologies.md`, section 9)

- Loi 43-05 consolidée après loi 12-18, ministère de la Justice (lue en entier).
- Bank Al-Maghrib : page « Rôle de Bank Al-Maghrib dans le cadre du dispositif LBC-FT » et communiqué du Comité des établissements de crédit du 22 octobre 2026.
- GAFI : page des Recommandations, rapport GAFI/Egmont 2018 et annexe E, *Professional Money Laundering* (résumé exécutif), page du rapport d'évaluation mutuelle du Maroc (2019).
- Altman et al. (NeurIPS 2023, AMLworld) ; Weber et al. (KDD 2019, Elliptic) ; Oztas et al. (SAML-D, IEEE ICEBE 2023, et thèse) ; AMLGentex (arXiv 2506.13989) ; dépôts GitHub IBM/AML-Data, IBM/AMLSim, aidotse/AMLGentex.

**Points à vérifier**

- Contenu des circulaires et directives de Bank Al-Maghrib (PDF scannés, illisibles automatiquement) : à lire à la main pour confirmer l'absence ou la présence de seuils chiffrés.
- Textes d'application de l'art. 9.1 (déclarations systématiques) : non trouvés.
- Corps du rapport GAFI *Professional Money Laundering* (téléchargement bloqué) et rapport d'évaluation mutuelle du Maroc de 2019 : à lire.
- Licence des données AMLGentex : aucune réponse publique trouvée.
- Décision sur les taux et volumes : à valider par les deux membres, puis à reporter dans `MASTER_PROMPT_PFA_AML.md` (ligne 54) et `Roadmap_PFA_Detection_Blanchiment.md` (lignes 50 et 96).
- Articles de loi cités : à conserver avec leur source et leur date dans le rapport final, conformément à la consigne du MASTER_PROMPT.
- Remplacer « UTRF » par « ANRF (ex-UTRF) » dans `MASTER_PROMPT_PFA_AML.md` après accord de l'équipe.
- Champ « bénéficiaire effectif » absent du contrat de données v1 : à discuter avant le gel du contrat (phase 2).
- Validation du catalogue par le Pr Chergui.

## 2026-11-09 — Phase 1 (hypothèses du simulateur v1)

**Phase :** Phase 1 (semaine 1, côté Mounir). Ticket Jira « Hypothèses du simulateur v1 ».

**Travail réalisé**

- Création de `docs/simulator_assumptions.md` (v1, brouillon) : population (profils salariés, étudiants, commerçants, entreprises), volumes, montants, canaux, contreparties, rythmes quotidiens, hebdomadaires et mensuels, saisonnalité Ramadan et Aïd, comportements normaux « piégeux » (source de fausses alertes), taux de comptes et de transactions suspects, résumé des paramètres des scénarios, limites des données simulées.
- Chaque valeur est marquée **[H]** (hypothèse) avec sa justification ; les hypothèses H-01 à H-07 de `docs/typologies.md` gardent leur numéro, les nouvelles vont de H-08 à H-23.
- Distinction explicite entre **proportion de comptes impliqués** (contrainte < 1 %) et **proportion de transactions suspectes** (comparable aux jeux publics). Profils : `light` 0,76 % de comptes et 0,08 % de transactions ; `full` 0,57 % et 0,06 %.
- Volumes calculés à partir des hypothèses : moyenne pondérée de 79,7 transactions par client sur 90 jours, soit environ 398 500 transactions pour 5 000 clients et 1,59 million pour 20 000.
- Tableau des écarts entre `MASTER_PROMPT_PFA_AML.md` (ligne 54) et `Roadmap_PFA_Detection_Blanchiment.md` (lignes 50 et 96) avec résolution proposée (reprise de D-1 à D-6).
- Dates du Ramadan 1448 (8 février 2027) et de l'Aïd el-Fitr (9 ou 10 mars 2027) issues de **prévisions astronomiques de presse**, non officielles : marquées [À vérifier] ; utilisées uniquement comme dates fictives de simulation.

**Décisions (à valider par l'équipe)**

- Période simulée du 2027-01-15 au 2027-04-14 (90 jours) pour contenir un Ramadan et un Aïd.
- Densité de 80 transactions par client conservée entre `light` et `full`.
- Les valeurs de population, de volume, de montant et de rythme sont toutes des hypothèses, aucune source marocaine n'ayant été trouvée.
- Chaque cas doit tenir dans un seul bloc d'évaluation (H-23).

**Questions ouvertes**

- Validation de la résolution des volumes et des taux, puis alignement de `MASTER_PROMPT_PFA_AML.md` et de la feuille de route.
- Avec la date de début retenue, le Ramadan tombe dans le bloc d'entraînement et pas dans le test : décalage à assumer ou à corriger.
- Les durées par défaut de certains cas (flux circulaires : 30 jours ; fractionnement : 14 jours) sont longues par rapport aux blocs d'évaluation ; raccourcir ou allonger la période (par exemple 120 jours pour `full`).
- Réalisme des cas normaux « piégeux » et poids des profils : relecture par le Pr Chergui.
- Champs absents du contrat v1 (solde, bénéficiaire effectif, pays de destination), tailles de cas H-07 à recalculer avec le vrai simulateur, textes de Bank Al-Maghrib à lire à la main.
- Travail documentaire seulement ; aucun test de code n'était applicable.

## 2026-11-09 — Phase 1 (plan d'évaluation v1 et matrice de coûts)

**Phase :** Phase 1 (semaine 1, côté Mounir). Ticket Jira « Plan d'évaluation v1 et matrice de coûts ».

**Travail réalisé**

- Création de `docs/evaluation_plan.md` (v1, brouillon), rédigé avant tout entraînement : unité d'alerte (compte, jour), définition d'un cas détecté, découpage temporel, règles anti-fuite, métriques, matrice de coûts, analyse de sensibilité, protocole d'exécution, limites.
- **Découpage temporel** (jours 1 à 90) : échauffement 1–7, entraînement 8–56, validation 57–72, test 73–90 ; aucun mélange aléatoire ; test unique par graine après gel des choix ; test d'invariance au futur prévu en phase 4.
- **Métriques** : precision@k et recall@k par jour (k = 50 par défaut, configurable dans `config/scoring.yaml`), rappel par typologie et par niveau avec intervalles de Wilson, délai de détection, courbe précision-rappel, coût total, latence p50/p95/p99 et débit.
- **Matrice de coûts** (hypothèses) : `c_FP` = 1 unité (une revue d'alerte), `c_FN` = 200 unités ; sensibilité sur `r = c_FN / c_FP` ∈ {10, 50, 100, 200, 500, 1000} et sur `k` ∈ {10, 25, 50, 100, 200}. Coûts relatifs, non chiffrés en MAD faute de source.

**Constats importants**

- **Plafond de la precision@k** : avec une dizaine à une trentaine de comptes positifs par jour dans le test `full` (estimation à recalculer), une precision@50 est plafonnée à environ 0,2 à 0,6 même pour un détecteur parfait. Proposition : rapporter aussi le plafond et la precision@k normalisée.
- **Peu de positifs d'entraînement** : environ 38 comptes par graine dans le bloc d'entraînement `full`. Deux options proposées (modèle par graine, ou entraînement sur les autres graines).

**Décisions (à valider par l'équipe)**

- Les cinq scénarios placent chacun un cas dans chaque bloc, avec une permutation des niveaux tirée de la graine : 5 cas de test par graine, 25 avec 5 graines.
- Latence technique mesurée de la publication Kafka à l'alerte ; délai de détection métier mesuré à part.

**Questions ouvertes**

- Option A ou B pour l'entraînement ; durée maximale des cas (16 jours selon la règle L-6) ; présentation de la precision@k avec son plafond.
- Formulation « temps événementiel jusqu'à l'alerte » du prompt maître non mesurable avec un rejeu accéléré ; `top-k` calculé en fin de journée ou en ligne.
- Valeurs de `c_FN` et de `k` à discuter avec le Pr Chergui ; fixer les paramètres du test de dérive avant l'évaluation finale.
- Travail documentaire seulement ; aucun test de code n'était applicable.

## 2026-11-10 — Phase 2 : contrat et schémas (Mouad)

- Rédigé `docs/data_contract.md` selon la section 6 du prompt maître; le statut reste « proposition à valider » par Mouad et Mounir.
- Implémenté les validateurs Python pour `transactions`, `features`, `scores` et `alerts` dans `src/aml/common/schemas.py`; le schéma de transaction rejette notamment les champs de label.
- Créé `sql/schema.sql` pour transactions brutes, features, scores, alertes et labels séparés, avec clés et index proposés pour faciliter les reprises idempotentes.
- Noté que le DDL n'attribue pas de rôles PostgreSQL; le compte utilisé par le scoring devra être privé de lecture sur `labels` lors de l'intégration.
- Ajouté les tests de contrat dans `tests/test_schemas.py`. Avec Python 3.11.17 : `pytest tests/test_schemas.py -q` réussit (16 tests) et la suite complète `pytest -q` réussit (19 tests); `ruff check .`, `compileall` et `git diff --check` réussissent également. Pytest et Ruff ont été installés temporairement sous `/private/tmp`, sans modification de l'environnement global.
- Le démon Docker n'était pas actif, donc le DDL n'a pas été appliqué à la base locale; `sql/schema.sql` est livré comme script de création idempotent, à appliquer et vérifier lorsque PostgreSQL sera disponible.
- La spécification `docs/specification_technique_aml.md` attribuée à Mounir n'est pas présente dans le `origin/main` actuel; sa comparaison reste ouverte. Les livrables de phase 1 présents dans `origin/main` soulèvent aussi deux points pour la revue commune : unité d'alerte compte/jour versus score transactionnel, et champs candidats (solde, bénéficiaire effectif, pays de destination) absents du prompt maître. Aucun fichier Docker ou `.env` n'a été modifié.

## 2026-11-10 — Phase 2 : spécification technique du contrat v1 (Mounir)

**Phase :** **Phase 2** (contrat et schémas, côté Mounir). Ticket Jira « Spécification technique du contrat v1 ».

**Changements effectués**

- Création de `docs/specification_technique_aml.md` : proposition de contrat v1 pour les topics `transactions`, `features`, `scores` et `alerts`, pour les labels et pour les écritures PostgreSQL. Elle contient un tableau de comparaison (prompt maître, ancienne spécification, proposition de Mouad), les décisions C-01 à C-14, les questions ouvertes Q-01 à Q-10, des exemples de messages et une liste de contrôle pour la revue de Mouad.
- Ajout de cette entrée au journal.
- **Aucun autre fichier modifié.** Ni `docker-compose.yml`, ni `.env`, ni `.env.example`, ni `schemas.py`, ni `sql/schema.sql`, ni les tests : ces fichiers dépendent des choix proposés et ne seront modifiés qu'après validation commune.

**Décisions proposées et justification**

- **Noms du prompt maître conservés** (`tx_id`, `timestamp`, `source_account_id`, `target_account_id`), avec une table de correspondance depuis `transaction_id`, `event_time`, `account_id`. Justification : le prompt est la référence commune, et Mouad a déjà implémenté ces noms.
- **`timestamp` = heure d'exécution simulée en UTC ; le jitter ne modifie que l'ordre d'arrivée.** Justification : les fenêtres Spark et les tests de fuite reposent sur le temps événementiel (note de Mouad).
- **Montant strictement positif, 2 décimales, `currency` = `MAD`.** Justification : le sens du flux est porté par le canal, et les commissions du layering se lisent dans la différence de montant.
- **Convention des comptes (`acct-`, `ext-`, `ext-cash`) et direction des flux par canal.** Justification : le prompt ne dit pas qui est la source d'un dépôt ou d'un retrait d'espèces ; une convention centrée sur le compte client garde une bonne clé de partition et donne un sens aux ratios entrées/sorties.
- **`features` émis par (compte, transaction déclenchante), clé `(account_id, tx_id)`, fenêtres arrière arrêtées à `as_of`.** Justification : cela relie directement `features` à `scores` (clé du prompt), exclut toute fuite par construction et borne l'état Spark. Remplace `window_start` / `window_end` de la proposition actuelle.
- **`scores` : clé `(tx_id, account_id)`, `ts` simulé.** Justification : une transaction concerne deux comptes, donc la clé `tx_id` seule de `sql/schema.sql` provoquerait des collisions ; un `ts` simulé rend le message rejouable à l'identique.
- **`alerts` : unité (compte, jour UTC), seuil en ligne, top-k calculé en évaluation, upsert qui garde le score maximal.** Justification : alignement avec `evaluation_plan.md` ; le maximum est commutatif, donc l'ordre de rejeu n'a pas d'effet.
- **Labels : ajout de `case_id` et `sophistication`, énumérations `scenario` et `role`.** Justification : nécessaires pour définir un « cas détecté » et le rappel par niveau (`evaluation_plan.md`). Labels toujours hors des topics.
- **Idempotence : une règle d'écriture par table, tx_id déterministe, une graine par base.**
- **1 partition Kafka conservée**, clés définies pour passer plus tard à plusieurs partitions sans changer le contrat.

**Divergences résolues dans la proposition**

- `card` contre `card_payment` : `card` retenu (à corriger dans `simulator_assumptions.md`).
- Unité d'alerte compte/jour contre score par transaction : deux niveaux (score par compte et transaction, alerte par compte et jour).
- Clés `tx_id` seules dans le DDL : remplacées par des clés contenant le compte.

**Divergences et questions signalées pour décision commune** (détail en section 10 du document)

- Format d'émission des `features` (Q-01) : faisabilité Spark à confirmer par Mouad ; alternative décrite (instantané horaire).
- Valeur du watermark et jitter (Q-02) ; extension `layer_scores` (Q-03) ; champs solde, bénéficiaire effectif, pays absents en v1 (Q-04, recommandation : ne pas les ajouter) ; fuseau du rythme journalier (Q-07) ; énumération `role` (Q-08) ; graines multiples hors ligne (Q-09) ; rôle PostgreSQL du scoring, qui exigera une modification de Docker donc un accord commun (Q-10).

**Limites et points non vérifiés**

- **La spécification d'origine `specification_technique_aml.md` n'était pas dans le dépôt.** La comparaison avec elle se limite aux trois noms de champs connus par la note de Mouad (`transaction_id`, `event_time`, `account_id`). Autres écarts à reporter depuis la copie locale (Q-05) avant l'envoi en revue.
- Travail documentaire : aucun code ni DDL modifié. Vérifications faites : les 4 exemples de transactions du document passent `validate_transaction`, les 7 blocs JSON sont syntaxiquement valides, `pytest -q` (19 tests) et `ruff check .` réussissent sur le dépôt inchangé. Les exemples `features`, `scores` et `alerts` **ne passent pas** le validateur actuel : c'est voulu, leur forme diffère de la proposition de Mouad (section 11 du document).
- Les valeurs des exemples de `features`, de scores et de l'explication sont illustratives, pas issues d'une exécution.
- Docker non testé : aucune modification de la pile.

**Prochaine étape :** revue de Mouad (réponses Q-01 à Q-10, puis `VALIDATED phase 2` ou corrections). Mise à jour de `schemas.py`, de `sql/schema.sql`, des tests et de `docs/decisions.md` seulement après cet accord.

## 2026-11-12 — Phase 3 : simulateur normal et rejeu (Mouad)

**Périmètre :** uniquement les tâches individuelles de Mouad. Les scénarios de blanchiment, leurs labels, la sélection éventuelle d'un jeu public et la génération finale commune ne sont pas inclus.

- Ajout de `src/aml/simulator/normal.py` : génération reproductible des profils clients, comptes, transactions normales, contreparties, montants, canaux, villes, heures et dates de simulation; ordre global chronologique et identifiants stables par graine. Les événements passent par le validateur existant et n'embarquent aucun label.
- Extension de `manage.py simulate` : profils `light`/`full`, `--seed`, `--output`, `--report`, `--replay`, `--store-raw` et `--rate` (100 par défaut, plafond 500).
- Ajout de l'extra optionnel `.[streaming]` (Confluent Kafka et psycopg) ; publication idempotente vers `transactions` et insertion PostgreSQL avec `ON CONFLICT (tx_id) DO NOTHING`.
- Ajout de `docs/simulator_usage.md` avec commandes, hypothèses et limites. Les statistiques scénario/taux suspect ne sont pas inventées avant intégration de la tâche Mounir.
- Aucun changement de Docker Compose, `.env`, schéma SQL, contrat partagé, fichier de roadmap, scénario ou label. La roadmap locale de l'utilisateur demeure hors de ce commit.

**Validation d'intégration :** services Docker non démarrés ici; Kafka/PostgreSQL ne sont donc pas contactés. Les opérations `--replay` et `--store-raw` nécessitent les dépendances optionnelles et les services déjà prêts. (À compléter après revue/validation de l'équipe.)

## 2026-11-13 — Phase 3 : injection des scénarios AML et labels (Mounir)

**Phase :** Phase 3 (simulateur, côté Mounir). Ticket Jira « Injecter les scénarios AML et produire les labels ».

**Travail réalisé**

- Ajout de `src/aml/simulator/scenario_config.py` (défauts, plages du catalogue, validation, tirage des paires `[min, max]`), `scenarios.py` (les cinq constructeurs : fractionnement, layering, comptes relais, flux circulaires, sociétés écran), `dataset.py` (plan des cas, placement, fusion avec le flux normal, `tx_id`, labels, manifeste) et `labels.py` (schéma, validation, CSV, rapport). Ajout de `config/simulator.yaml` (copie exacte des défauts, vérifiée par test).
- `python manage.py simulate` injecte maintenant les scénarios par défaut et écrit les labels à part (`data/labels/`) ; `--normal-only` conserve l'ancien comportement ; `--scenario-config` charge des surcharges YAML ; `--labels-output` choisit la sortie des labels. Le rapport `--report` remplace les trois champs « non générés » par des valeurs mesurées.
- Labels : `account_id, tx_id, scenario, role, start_ts, end_ts, case_id, sophistication` (contrat C-11 de `specification_technique_aml.md`). Lignes compte-rôle (`tx_id` vide) et lignes transaction. Aucun label dans le CSV de transactions ni dans Kafka : `validate_transaction` rejette tout champ inconnu et un test rejoue des transactions de scénario via `publish_kafka` (producteur simulé) pour vérifier les messages.
- Pilotage par nombre de cas (D-2), niveaux `low`/`medium`/`high` (section 5 de `typologies.md`), déterminisme par graine, un compte au plus par cas. `light` : 1 cas par scénario au niveau `medium` ; `full` : 15 cas, un cas par bloc et par scénario avec permutation des niveaux tirée de la graine (`evaluation_plan.md` 2.5). La génération échoue si le taux de comptes étiquetés atteint 1 %.
- Fenêtres de silence du comportement normal : comptes relais (`account_age_days`) et sociétés écran (`dormancy_days`) n'ont plus de transactions normales avant leur activité.
- Hypothèses ajoutées (H-24 à H-29, `docs/simulator_assumptions.md`, section 9 bis) : montant et fenêtre de réception des comptes relais, montant initial et mélange des flux circulaires, durée du pic et façade des sociétés écran, sources entrantes = vrais clients dédiés au cas, camouflage non étiqueté au niveau transaction, virements d'entreprise en jours ouvrés.

**Corrections du simulateur normal (nécessaires, hors périmètre initial)**

- `generate_transactions` plantait dès la première transaction : `TypeError` sur le tirage de l'heure (`hour, hour_range = ...` dépaquetait un tuple) puis `IndexError` pour les clients sans contrepartie externe (canal `card`, environ 40 % des étudiants). Corrigé dans `normal.py` (deux modifications minimales) et couvert par un test. Le journal du 2026-11-12 ne signalait pas ce plantage : à relire avec Mouad. Les flux générés avant ce correctif n'existent donc pas.

**Résultats mesurés (graine 42)**

| Profil | Transactions | Comptes étiquetés | Taux de comptes | Transactions de scénario | Taux de transactions | Camouflage |
| --- | --- | --- | --- | --- | --- | --- |
| `light` (5 cas) | 399 631 | 35 | 0,70 % | 256 | 0,064 % | 101 |
| `full` (15 cas) | 1 592 647 | 103 | 0,52 % | 741 | 0,047 % | 471 |

Les estimations de H-07 (7,6 comptes et 63 transactions par cas) deviennent : environ 7 comptes et 50 transactions de scénario par cas. Les deux taux restent sous 1 % de comptes et dans l'ordre de grandeur des jeux publics (0,05 à 0,12 %). Sans cas configuré, le flux est identique à `generate_transactions` (vérifié sur `light`). Temps : `light` environ 12 s, `full` environ 66 s.

**Tests :** `pytest -q` : 78 tests réussis (19 existants + 59 nouveaux dans `tests/test_scenarios.py` et `tests/test_labels.py`), `ruff check .` réussit. Les tests couvrent la signature de chaque scénario (seuil, commission, retransmission, cycle fermé, flux des sociétés écran), les niveaux, les surcharges de paramètres et la validation, le placement par bloc, la séparation des labels et l'absence de label dans les messages `transactions`. `docker-compose.yml` et `.env` n'ont pas été modifiés (`.env.example` non plus).

**Décisions à valider / questions ouvertes**

- **Durée des cas (question ouverte 3, maintenant chiffrée).** Avec les durées du catalogue, 2 des 15 cas `full` sortent de leur bloc prévu et sont placés dans l'entraînement : fractionnement `medium` (17 jours, bloc validation de 16) et flux circulaires `high` (jusqu'à 30 jours, bloc test de 18). Aucune valeur n'a été modifiée en silence : le manifeste le signale (`placement_summary.cases_outside_assigned_block`). Avec `window_days: 10` (fractionnement) et `period_days: 10` (flux circulaires), les 15 cas tiennent dans leur bloc (testé). À trancher : raccourcir ces durées ou passer à 120 jours.
- La marge de report aux jours ouvrés (3,5 jours) rend le placement prudent : un cas peut être jugé trop long alors que sa durée réelle tient.
- Les labels ne sont **pas** chargés dans PostgreSQL : `sql/schema.sql` n'a pas les colonnes `case_id` et `sophistication` (C-11), et le contrat attend la validation de l'équipe. À faire à l'intégration : ajouter les colonnes, charger par `TRUNCATE` puis insertion, créer le rôle de scoring sans `SELECT` sur `labels`.
- Les niveaux par défaut de `light` (tous `medium`) et les valeurs H-24 à H-29 sont mes choix ; à relire avec Mouad puis le Pr Chergui.
- Non testé : Kafka, PostgreSQL et Docker réels (le producteur est simulé dans les tests). `psycopg`/`confluent-kafka` non installés ici.

## 2026-11-15 — Phase 3 : intégration et génération du dataset v1

- Récupération de `origin/main` après fusion des PR Mouad (simulateur normal) et Mounir (injecteur de scénarios/labels); branche de travail issue du dernier `origin/main`. La modification locale de la roadmap est conservée hors des changements de code.
- Choix documenté pour le dataset demandé par le professeur : simulateur local comme **source principale**, SAML-D comme **benchmark/référence bibliographique de calibration** uniquement; aucun fichier externe téléchargé, aucune ligne ou étiquette fusionnée, aucun rejeu SAML-D dans Kafka. Ce point répond à l'exigence de choisir un dataset externe tout en gardant le dataset du projet simulé en MAD. La confirmation de l'encadrant reste ouverte si sa consigne voulait un import effectif.
- Génération réalisée : `light`, graine 42; 399 631 événements dans `data/transactions/dataset-light-seed42.csv`, labels séparés dans `data/labels/labels-light-seed42.csv`, manifeste adjacent et rapport `reports/dataset_v1_light_seed42.json`. Le flux contient les quatre profils synthétiques, des comptes `acct-`/`ext-`, des villes marocaines de simulation et `currency=MAD`.
- Statistiques mesurées : salariés 169 854, étudiants 30 145, commerçants 126 728, entreprises 72 904 événements; 5 scénarios (un par typologie, niveau medium); 35 comptes de scénario (0,70 %), 256 transactions étiquetées (0,0641 %) et 101 opérations de camouflage. Le taux de comptes est inférieur à la limite de 1 %.
- **Rejeu réel vérifié :** la commande a terminé avec 399 631 événements publiés/flushés vers le topic Kafka `transactions` à 500 événements/s; un consommateur Kafka a lu un JSON v1 valide, clé `source_account_id`, sans colonne de label. Docker, Kafka et PostgreSQL étaient sains au moment de l'exécution. Les labels ne sont pas écrits dans Kafka ni dans PostgreSQL par cette tâche.
- Limites/décisions : MAD et villes sont des hypothèses simulées, non calibrées sur des données bancaires marocaines; aucun jeu externe n'a été téléchargé. La comparaison chiffrée à SAML-D demanderait un importateur/mapping distinct et la validation de la licence; rôle benchmark à confirmer avec le Pr Chergui. Le profil `light` permet un contrôle fonctionnel, pas une évaluation robuste par typologie. Les labels PostgreSQL restent dépendants du contrat/DDL commun.

## 2026-11-15 — Phase 4 : job Spark Structured Streaming (implémentation locale)

- Ajout du calcul déterministe des variables par compte/transaction : nombres et montants sur 1 h, 24 h et 7 jours, contreparties, ratio au montant historique, proximité du seuil, entrées/sorties, délai entrant-sortant, part d'espèces et diversité des villes. Les intervalles sont `(as_of-H, as_of]`; les données futures sont écartées.
- Ajout de la lecture Kafka `transactions`, validation du contrat v1, déduplication par `tx_id` sous watermark, état par compte via `applyInPandasWithState`, checkpoint persistant, publication Kafka `features` et upsert idempotent PostgreSQL dans `account_features_stream`.
- Paramètres regroupés dans `config/streaming.json`; dépendances Spark/Pandas/PyArrow dans l'extra `streaming`. Ajout du profil Compose optionnel `streaming`, de `Dockerfile.spark`, d'un listener Kafka interne `kafka:29092` et de `python manage.py stream`. La configuration `.env` n'a pas été modifiée. La roadmap locale préexistante n'a pas été touchée.
- Tests ajoutés pour des cas calculés à la main, absence de fuite temporelle, expansion source/cible et reprise du checkpoint Spark avec source fichier et sink durable. Le test de reprise est marqué `integration` et nécessite Java, Spark, Pandas et PyArrow.
- **Vérifications effectuées :** `python3.11 -m compileall` passe, `docker compose config --quiet` passe et des assertions de calcul exécutées avec Python 3.11 seul passent. Les tests pytest et le lint n'ont pas pu être exécutés dans cette session : Python 3.14 ne contient pas pytest; Python 3.11 est disponible mais l'installation de pytest/Ruff depuis PyPI échoue (DNS indisponible). PySpark/Pandas/PyArrow ne sont pas installés. L'accès au socket Docker a été refusé précédemment, donc pas de lancement Spark/Kafka/PostgreSQL réel.
- **Débit/latence : non mesurés.** Le job journalise les lignes/s entrantes et traitées, la durée `addBatch`, le watermark et le nombre de lignes écartées par le watermark à chaque micro-batch. Consigner les valeurs réelles après exécution sur le stack Docker avant de valider le critère de performance; aucune valeur n'est inventée.
- **Décisions à confirmer :** watermark 2 h; forme C-06 par `(compte, transaction, côté)` et coexistence avec le DDL historique; définition du délai entrant-sortant. Le sink Kafka est au moins une fois (doublons possibles après reprise); l'upsert PostgreSQL est idempotent et les consommateurs aval doivent dédupliquer avec la clé logique.
- **Limite de branche :** le workspace courant est encore sur `task/phase3-dataset-v1`; mise à jour Git refusée par les permissions du dossier `.git`. Ces fichiers sont des changements locaux non poussés, à transférer vers une branche Phase 4 avant PR.

### Correction CI — branche `task/phase4-spark-streaming`

- Après publication de la branche Phase 4, le contrôle Ruff de la PR a signalé des variables inutilisées, un remplacement de fuseau horaire devenu inutile et un ordre d'import dans le test Spark. Corrections appliquées dans `feature_job.py`, `features.py` et `tests/test_streaming_features.py`.
- Vérification locale après correction : `ruff check .` réussit; `pytest` : 82 réussis, 1 ignoré. Le test ignoré est le test de reprise Spark, car les extras `pyspark`, `pandas` et `pyarrow` ne sont pas installés dans l'environnement de validation. Le contrôle runtime Docker et la mesure de débit/latence restent à faire.

## 2026-11-15 — Phase 4 : règles de base et modèles sans fuite temporelle (Mounir)

**Phase :** Phase 4 (modèles, côté Mounir). Tickets Jira « Implémenter la baseline de détection par règles » et « Entraîner Isolation Forest et XGBoost sans fuite temporelle ». Détail : `docs/models_baseline.md`.

**Fichiers créés ou modifiés**

- Créés : `config/scoring.yaml`, `src/aml/models/` (`config.py`, `rules.py`, `features.py`, `splits.py`, `labels.py`, `isolation_forest.py`, `xgboost_layer.py`, `metrics.py`, `leakage.py`, `pipeline.py`), `tests/test_rules.py`, `test_models_features.py`, `test_leakage.py`, `test_splits.py`, `test_models_training.py`, `tests/synthetic_data.py`, `docs/models_baseline.md`, `reports/phase4_baseline_full-seed{1,2,3}.json`, `reports/phase4_baseline_light-seed42.json`.
- Modifiés : `manage.py` (commande `train`), `pyproject.toml` (extra `models`), `.github/workflows/ci.yml` (installe `.[dev,models]`), ce journal.
- **`docker-compose.yml`, `.env` et `.env.example` non modifiés** (comparés à l'archive d'origine).

**Commandes exécutées**

```text
python manage.py simulate --profile light --seed 42
python manage.py simulate --profile full --seed 1   # puis 2, 3
python manage.py train --profile full --seed 1      # puis 2, 3 ; light/42 en contrôle
pytest -q            -> 137 réussis, 1 ignoré (test Spark d'intégration) ; ruff check . -> OK
```

**Résultats (réels, `full`, test, indicatifs)**

| Couche | PR-AUC moyenne | precision@50 | recall@50 | Cas détectés (g1, g2, g3) |
| --- | --- | --- | --- | --- |
| Règles | 0,0066 | 0,025 | 0,19 | 4/4, 5/5, 4/4 |
| Isolation Forest | 0,0123 | 0,021 | 0,15 | 3/4, 2/5, 0/4 |
| XGBoost | 0,104 | 0,055 | 0,40 | 2/4, 3/5, 0/4 |

Prévalence ≈ 0,05 % ; plafond de la precision@50 ≈ 0,15. Seuils choisis sur la validation (coût c_FN/c_FP = 200, au plus 50 alertes/jour en moyenne), puis gelés. XGBoost : `scale_pos_weight` ≈ 1 107 à 1 306, arrêt précoce sur la validation (5 à 26 arbres retenus).

**Vérifications**

- Parité avec `aml.streaming.features` : 0 écart (contrôle sur 1 659 événements du jeu `light` puis test automatisé sur données synthétiques).
- Test d'invariance au futur : réussi pour les variables du projet, échoue sur deux témoins fautifs.
- Reproductibilité : deux exécutions de `train --profile full --seed 1` donnent un rapport identique (hors durées). Ce second passage sur le test n'a modifié aucun choix.
- Durée d'une exécution `full` : environ 1 minute (1 cœur).

**Écarts et risques**

- Python 3.12 dans cet environnement (le projet exige 3.11) ; à revalider sur 3.11 et en CI.
- Deux variables hors contrat v1 (`tx_count_7d_to_30d`, `international_share_24h`) : à valider avec Mouad avant tout branchement Spark ; sans elles R-DORM-01 et R-CHAN-01 ne se déclenchent pas.
- Seuils des règles non optimisés ; XGBoost sur-apprend vite ; seuil trop strict pour la graine 3. Résultats non concluants pour comparer les modèles (4 à 5 cas de test).
- Non fait : branchement des règles/modèles au flux Kafka, option B d'entraînement, exécution des graines 4 et 5.
- Le profil `light` donne des métriques sans valeur (validation sans cas) ; contrôle fonctionnel seulement.

## 2026-11-18 — Phase 4 : modèles de base, préparation de la comparaison

- Ajout de l'extraction causale des lignes compte/jour dans `src/aml/scoring/dataset.py`, avec fenêtres calculées jusqu'au dernier événement observé de la journée; les variables restent alignées sur le calcul Spark. L'identifiant, la typologie, le rôle, le niveau et le cas ne sont pas des entrées modèle. Les cibles sont jointes uniquement hors ligne à partir des intervalles de labels.
- Ajout de quatre règles configurables, du pipeline de formation temporelle par graine Isolation Forest/XGBoost, du choix de seuil sur validation, des métriques (PR-AUC, ROC-AUC, precision/recall@k, détection cas/typologie/niveau, coût et sensibilité) et du worker Kafka `features` → `scores`/`alerts`. Le seuil XGBoost de validation est celui utilisé par défaut par le scorer.
- Génération réelle des jeux complets pour les graines 42, 43 et 44. Résultats: graine 42 = 1 592 647 transactions, 103 comptes étiquetés (0,515 %), 741 transactions de scénario (0,0465 %); graine 43 = 1 594 320 transactions, 100 comptes (0,500 %), 764 transactions de scénario (0,0479 %); graine 44 = 1 590 908 transactions, 102 comptes (0,510 %), 775 transactions de scénario (0,0487 %). Chaque rapport `reports/dataset_full_seed*.json` détaille les distributions et le rôle de SAML-D. Les fichiers CSV source/labels restent dans `data/` (ignorés par Git); empreintes SHA-256 seront conservées au manifeste d'entraînement.
- Vérification réelle de l'extraction sur la graine 42: 1 146 168 lignes compte/jour; 621 687 train, 204 596 validation, 230 702 test, correspondant aux jours 8–56/57–72/73–90; 570 lignes positives au total (383/96/91 par bloc). Temps de calcul des lignes: 142,39 s sur cette machine. Ces comptes-journées ne constituent pas encore des résultats de modèles.
- **Comparaison des modèles non exécutée.** L'environnement ne contient ni NumPy, scikit-learn ni XGBoost; l'installation échoue sur la résolution DNS PyPI (`NameResolutionError`). Le code refuse donc de simuler ou fabriquer les scores. Aucun tableau `model_comparison_full` chiffré n'est produit tant que `manage.py train` et `manage.py evaluate` n'ont pas réellement terminé.
- **Démonstration Kafka/Spark/scoring non exécutée ici.** `docker compose ps` est refusé par le socket Docker; les topics et les sorties `scores`/`alerts` ne sont donc pas vérifiés en runtime. Le Compose et les commandes d'exécution sont préparés dans `docs/phase4_model_baselines.md`; le gate de phase reste ouvert jusqu'à la mesure sur Docker.
- Tests du dépôt avant les dernières additions de documentation/configuration: Ruff passe; pytest 85 réussis, 1 ignoré (test Spark de reprise). Une revalidation après tout le changement de scoring est requise avant commit. Graphe, SHAP et dashboard complet restent explicitement hors de cette phase.

## 2026-11-18 — Phase 4 : démonstration légère exécutée (mise à jour qui remplace les statuts ci-dessus)

- À la demande de garder la simulation simple, entraînement/évaluation effectués sur `light`, graine 44 seulement (XGBoost 2.1.4 CPU). Jeu : 396 803 transactions, 33 comptes de scénario (0,66 %), 255 transactions AML (0,0643 %), 5 cas. Blocs : 155 199 train (105 journées positives), 51 162 validation, 57 505 test. Durée observée entraînement/calibration : 36,1 s; extraction de features : 31,4 s.
- Résultats réels du bloc test, un seul cas : règles PR-AUC 0,00050 / ROC-AUC 0,5188 / rappel@50 0,0714 / cas 1/1; Isolation Forest 0,00243 / 0,9154 / 0,1429 / 1/1; XGBoost 0,00129 / 0,8888 / 0 / 0/1. Chaque coût au seuil calibré est 200 dans ce test. Ce point de test unique rend la comparaison exploratoire, non probante.
- Démonstration Docker : 6 000 transactions publiées au topic `transactions_phase4`; Spark a émis 7 998 instantanés `features_phase4`, 7 998 lignes vérifiées dans PostgreSQL `account_features_stream`; XGBoost a produit 7 998 messages `scores_phase4`; `alerts_phase4` = 0. Un topic séparé a été utilisé; aucun `.env` n'a été modifié. Un premier démarrage Spark a échoué parce que les topics n'existaient pas encore; après leur création, le même lot conservé dans Kafka a été consommé. Le premier appel scorer a mis en évidence `fired` non initialisé dans la branche XGBoost; correction faite avant le rejeu et les 7 998 scores vérifiés.
- Mesures Docker observées : lots Spark non vides entre 56 et 106 lignes/s, `addBatch` 9,2–17,6 s; watermark final `2027-01-16T11:20:27Z`, aucune ligne tardive écartée. Latence d'arrivée Kafka à sortie score p50 80,645 s / p95 97,557 s sur 7 998 messages, incluant l'attente de rattrapage du lot; ce chiffre indique que la configuration locale n'est pas en temps réel à ce volume.
- Corrections d'exécution : `Dockerfile.spark` ne force plus un chemin Java amd64 (Docker Desktop utilise arm64 ici); l'extra streaming borne NumPy à `<2` pour rester compatible avec PyArrow 12; XGBoost est borné à `<3` pour ne pas tirer le paquet GPU NVIDIA inutile. Le modèle a été réentraîné avec la version CPU qui est chargée par le conteneur scorer.
- Rapports ajoutés : `reports/model_comparison_light_seed44.{json,md}` et `reports/dataset_light_seed44.json`; méthode et mesures dans `docs/phase4_model_baselines.md`. Les full seeds générées plus tôt ne sont pas utilisées par ce comparatif léger. SAML-D reste une référence de calibration envisagée, non entraînée; le jeu principal reste synthétique MAD.
- Points ouverts : augmenter les cas test/multiples graines avant d'interpréter les métriques; optimiser Spark/latence; obtenir l'accord d'équipe sur les signaux ajoutés à C-06 et sur le rôle de la dataset externe. Graphe, SHAP et dashboard complet restent en phase 5.
- Vérification finale : Ruff passe; pytest : 85 réussis, 1 ignoré (test d'intégration Spark). `Roadmap_PFA_Detection_Blanchiment.md` est une modification locale préexistante, non incluse dans cette tâche.
## 2026-11-28 — Phase 5 : alerte simulée visible dans Grafana

- Après démarrage de Docker Desktop, accès au stack local autorisé. Vérifié les services Kafka, PostgreSQL, Grafana, Spark et scorer. Grafana a importé `aml-overview` depuis le provisionnement de fichiers.
- Le dashboard a été corrigé pour utiliser les tables réellement alimentées (`account_features_stream`, `scores`, `alerts`) et la plage temporelle simulée. La file d'alertes affiche le compte et la transaction, le score, et le texte français d'explication.
- Correction du chemin scoring : le worker publie toujours vers Kafka et réalise maintenant un upsert idempotent des scores/alertes dans PostgreSQL. Clé de stockage `(account_id, tx_id)` pour conserver les deux côtés d'une transaction. Le scorer attend également PostgreSQL sain dans Compose.
- Les explications XGBoost utilisent les contributions locales TreeSHAP produites par XGBoost (`pred_contribs`), avec signe et magnitude; ce ne sont plus les importances globales du modèle. Ajout d'une fonction NetworkX pour des statistiques de graphe dirigé sur fenêtre glissante et d'un test cycle/futur.
- Démo avec les features calculées depuis l'événement du jeu synthétique léger : société écran, compte `acct-004357`, transaction `tx-00290087`, score règles `0,900`, règles déclenchées `rapid_in_out` et `high_risk_channel`. Le payload envoyé à Kafka ne contenait pas les labels. PostgreSQL et le tableau Grafana montrent cette alerte; une ligne de contrôle non liée à la vérité terrain a été supprimée.
- Le scorer de démonstration utilise les règles. Un essai XGBoost local sur la même instance a donné un score inférieur au seuil; il n'a pas déclenché d'alerte. Aucun score n'a été forcé pour fabriquer une détection.
- Respect du budget de calcul demandé : aucun nouveau dataset volumineux généré. Le lancement `train-scoring` full 3 graines a été interrompu à la demande de l'équipe; une extraction de features légère a été utilisée pour reprendre un cas simulé déjà existant.
- Vérifications : `ruff check .` OK; `pytest -q` : 141 passed, 1 skipped (intégration Spark). En runtime, dashboard visible dans Grafana, une ligne alerte réelle du simulateur en PostgreSQL et dans la file Grafana.
- Portée restante : ablation, dérive adversariale et protocole performance 10 minutes/3 répétitions restent à exécuter. Une capture PNG n'a pas encore été exportée dans `docs/`.
- Suite à la demande de privilégier un calcul local léger : ajout des variables graphe ego dirigé dans `calculate_features` et au vecteur de l'évaluation account-day, déclenchement de règles cycle/degré, compatibilité des modèles existants par leur liste de features sauvegardée.
- Ajout de `scripts/run_phase56_light.py` pour réentraîner les variantes complète/sans graphe/sans vitesse et comparer le test adversarial avant/après adaptation sur une graine `light`. Les résultats ne sont pas exécutés ici; la commande locale est documentée dans `docs/phase5_6_status.md`.
- Ajout de `scripts/benchmark_stream.py`, smoke test Kafka→Spark→scorer limité à 600 transactions; la mesure officielle (10 min × 3) reste à effectuer localement.
- Ajout de `scripts/explain_feature.py` pour obtenir localement un score et ses contributions TreeSHAP à partir d'un seul message C-06 JSON.
- Vérification finale : Ruff et compilation OK; 143 tests réussis, 1 test Spark d'intégration ignoré; ancien artefact XGBoost compatible avec les contributions TreeSHAP et le nouveau vecteur de features.
- Ablation et dérive ensuite exécutées uniquement sur le profil léger, seed 44. Ablation XGBoost complet/sans graphe/sans vitesse : PR-AUC 0,00393/0,00129/0,00391; rappel@50 0,286/0/0,286; cas détectés 1/1, 0/1, 1/1. Dérive : PR-AUC normal/modèle gelé sous perturbation/réentraîné = 0,00393/0,00403/0,00923; rappel@50 = 0,286/0,286/0,357; cas = 1/1 dans chaque situation. Rapports JSON et Markdown dans `reports/phase56-light-seed44-*`.
- Limite statistique : ce jeu de test ne comprend qu'un cas; les changements sont descriptifs et ne permettent pas d'affirmer un gain robuste. Le benchmark de débit streaming reste à lancer localement avec les topics/consommateurs alignés; aucune mesure n'est inventée.
- Smoke benchmark ensuite exécuté dans Docker avec 600 transactions synthétiques à 100/s, 600 scores reçus (couverture 100 %), débit mesuré 20,449 scores/s, p50 23,882 s et p95 27,186 s à partir de l'accusé producteur. Rapport JSON : `reports/benchmark-light-seed44.json`; un seul run court à chaud, distinct du protocole final 10 min × 3.
- Correction découverte et validée : `manage.py up` attendait le statut healthy des services optionnels sans healthcheck; il attend maintenant uniquement Kafka/PostgreSQL/Grafana. Avec Spark/scorer déjà actifs, Kafka round-trip et datasource Grafana/PostgreSQL passent.
