# État de livraison

## Référence mesurée le 26 novembre 2026

- R01 : 97 tests métier après restructuration, sans régression sur ce périmètre.
- R02 : 102 tests, contrôles qualité obligatoires réussis ; couverture 65 %.
- R03 : 118 tests, couverture 66 %, benchmark local LangGraph 5/5 (initialement 4/5).
- R04 : 22 contrôles réussis, deux scénarios Docker E2E validés, 3 machines et 3 agents Edge dans chaque scénario. Modèle `ml-v0.5.0` utilisé, aucune action OT, nettoyage réussi.
- R05 : 124 tests réussis avant les retouches finales ; portail R05.3 revu visuellement. La recette finale automatisée a ensuite été réussie lors de R06.

La synthèse publique des résultats R04 et R06 est dans [portal/evidence.json](../portal/evidence.json). Les chiffres sont des observations de recette, pas des garanties de production.

## Recette finale R06 — 26 novembre 2026

- 12/12 contrôles locaux réussis ; 129/129 tests Python, 4,07 s.
- Couverture globale lignes et branches : 66 % (arrondie).
- Mypy : aucune erreur dans 44 fichiers sources.
- Bandit : aucune alerte moyenne ou élevée ; une alerte faible demeure.
- pip-audit : aucune vulnérabilité connue signalée lors de la recette.
- Benchmark LangGraph local : 5/5 ; les deux profils Docker ont de nouveau passé la recette.
- Audit de confidentialité : aucune correspondance aux signatures et chemins recherchés. Ce contrôle n'est pas exhaustif.

## Publication publique — 26 novembre 2026

- Premier commit public indépendant : `04a8f73`, 136 fichiers, licence MIT.
- CI GitHub réussie en 2 min 15 s ; première publication Pages échouée avant activation, puis réussie en 30 s après relance manuelle.
- Affichage public confirmé par le porteur du projet : https://fred-zang.github.io/laboratoire-experimental-Schneider-Electric/
- Les preuves concernent ce commit de référence ; toute nouvelle modification doit passer ses propres contrôles.
- Tag et release GitHub à créer après validation du dernier commit documentaire.

## Limites et industrialisation

Revue exhaustive des droits et licences tierces à finaliser. GHCR, CD applicative, LLM, GPU et Computer Vision restent hors périmètre validé. MQTT anonyme et identifiants de démonstration sont réservés au laboratoire local.
