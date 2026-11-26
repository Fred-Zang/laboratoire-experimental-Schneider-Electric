# Qualité logicielle et reproductibilité

Un code conforme aux règles de Ruff peut être dysfonctionnel : Pytest vérifie son comportement.

| Contrôle | Objectif | Commande |
|---|---|---|
| Ruff | Analyse statique et formatage | `make lint`, `make format-check` |
| Mypy | Cohérence des types | `make types`, `make types-all` |
| Pytest | Contrats fonctionnels | `make test` |
| Coverage | Lignes et branches exercées | `make coverage` |
| Bandit | Risques dans le code Python | `make security` |
| pip-audit | Vulnérabilités connues des dépendances | `make audit` |

## Environnement

Linux, Python 3.10+, Git et Make. `make install` crée un environnement `.venv` indépendant et installe les groupes `dev` et `opcua`. Docker est requis pour les scénarios conteneurisés, pas pour les tests unitaires.

Les versions sont bornées dans `pyproject.toml`. `make validate` produit une photographie des versions réellement installées dans `reports/R02/constraints-local.txt`. Sur un environnement compatible, `LAB_CONSTRAINTS=reports/R02/constraints-local.txt make install` réutilise ces contraintes. Ce fichier n'est pas encore un verrou multiplateforme testé ni une preuve de reproductibilité bit à bit.

## Critères de recette

Contrôles bloquants : dépendances, compilation, Ruff, formatage, Mypy sur configuration et logs, Pytest et maintien du nombre minimal de tests. La couverture est mesurée sans seuil arbitraire. Mypy global et audits de sécurité sont exploratoires à ce stade ; les résultats non nuls doivent être examinés avant publication. pip-audit consulte un service de vulnérabilités externe ; aucune donnée industrielle ne lui est fournie.

`make validate` génère des rapports locaux ignorés par Git. La validation de Docker et du pipeline distant est distincte.
