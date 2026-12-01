# Dérive adversariale légère

Les changements sont appliqués aux lignes positives du test uniquement; le modèle de récupération n'utilise que des positifs d'entraînement perturbés et la validation inchangée.

| Mesure | Test normal | Test adversarial, modèle gelé | Test adversarial, réentraîné |
|---|---:|---:|---:|
| PR-AUC | 0.003925366699458613 | 0.0040325497781614865 | 0.009231485748818097 |
| Rappel@k | 0.2857142857142857 | 0.2857142857142857 | 0.35714285714285715 |
| Cas détectés | 1/1 | 1/1 | 1/1 |

Résultat exploratoire sur une graine légère; voir le JSON pour les paramètres complets.
