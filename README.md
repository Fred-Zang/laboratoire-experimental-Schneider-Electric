# Laboratoire expérimental Edge AI — Schneider Electric

**Explorer, concevoir, expérimenter, valider.**

Prototype personnel indépendant, non affilié à Schneider Electric. Ce laboratoire étudie les architectures logicielles Edge AI industrielles, depuis l'acquisition de données synthétiques jusqu'au diagnostic supervisé. Aucun équipement industriel réel, aucune commande OT.

## Découvrir le projet

- **Portail interactif** : [portal/index.html](portal/index.html), ou `make serve` en local (http://127.0.0.1:8080/). Le site statique est prêt pour GitHub Pages ; son URL publique sera disponible après activation et déploiement.
- [Architecture](docs/architecture.md) · [Software Engineering](docs/software-engineering.md) · [Agentic AI](docs/agentic-ai.md) · [Déploiement](docs/deployment.md) · [État de livraison](docs/release-status.md).

## Recette finale R06 — 26 novembre 2026

**129 tests réussis, 12/12 contrôles locaux, aucune erreur Mypy sur 44 fichiers sources.** Bandit : zéro alerte moyenne ou élevée (une faible) ; pip-audit : aucune vulnérabilité connue signalée. Couverture globale : 66 %. CI distante, GitHub Pages et revue des licences restent à confirmer.

[Guide de maintenance et interfaces Python](docs/maintenance.md).

## Résultats historiques R04 — 26 novembre 2026

| Mesure | Résultat historique vérifié |
|---|---:|
| Tests Python R04 | 118/118 |
| Contrôles de recette R04 | 22/22 |
| Scénarios Docker E2E | 2/2 (MQTT et OPC UA) |
| Benchmark local LangGraph | 5/5, contre 4/5 initialement |
| Couverture globale R03 (lignes et branches) | 66 % (arrondie) |

Ces chiffres sont issus des recettes locales, pas d'une qualification industrielle ni d'une CI distante. Voir [synthèse des preuves](portal/evidence.json). Les tests du portail font partie de la recette finale. LangSmith distant, CD, LLM génératif et GPU ne sont pas validés dans cette version.

## Architecture

```mermaid
flowchart TD
  A[Automate OPC UA simulé] --> B[Passerelle OPC UA vers MQTT]
  C[Simulateur MQTT] --> D[Broker Mosquitto]
  B --> D --> E[Python Edge : règles et ML CPU]
  E --> F[(SQLite)] --> G[API REST] --> H[Dashboard]
  subgraph Expérimentations complémentaires
    I[Diagnostic LangGraph supervisé] --> J[Évaluation locale]
    K[Control Plane local] <--> L[3 agents Edge virtuels]
    M[Outbox / synchronisation] --> K
  end
```

Les deux sources de données industrielles sont testées séparément. Le diagnostic LangGraph est déclenché séparément, en mémoire, et ne constitue pas un agent LLM automatique abonné au broker. Les mises à jour OTA sont simulées.

## Démarrage rapide (Linux)

Prérequis : Git, Make, Python 3.12 recommandé (venv/pip), Docker avec Compose v2 et accès Internet pour installer les dépendances et construire les images. Les ports 1883, 4840, 8002, 8003, 8008 doivent être disponibles pour la recette.

Depuis la racine du dépôt :

```bash
make install
make lint
make test
make benchmark
```

Choisir une seule source à la fois :

```bash
make up          # simulation MQTT
make demo        # attendre les données et vérifier les services
make down        # arrêter tous les profils
```

Pour le scénario OPC UA :

```bash
make up-opcua
make demo
make down
```

Le dashboard est accessible sur http://127.0.0.1:8008/ après démarrage ; API Edge sur http://127.0.0.1:8002/docs ; Control Plane sur http://127.0.0.1:8003/docs. `make install` installe également l'extra `opcua` pour les essais hors Docker.

```bash
make diagnostic-demo    # interruption et refus humain simulé
make validate-delivery  # tests et recettes E2E isolées
make portal             # vérification statique du site
make serve              # portail seul, sur la boucle locale
```

Les recettes Docker construisent une image commune, utilisent des données vierges et arrêtent leurs propres conteneurs. `make down` ne supprime pas les données d'exécution ordinaires. Voir `make help` pour les autres commandes.

## Organisation

| Dossier | Responsabilité |
|---|---|
| `src/industrial_edge_lab/` | Sources Python modulaires |
| `tests/` | Tests fonctionnels et contrats du portail |
| `data/ml/` | Modèle synthétique de démonstration |
| `infra/` | Configuration des services |
| `scripts/` | Automatisation, recettes et export local |
| `docs/` | Documentation et décisions d'architecture |
| `portal/` | Site statique autonome, sources Mermaid et SVG |
| `.github/workflows/` | CI et publication statique GitHub Pages |

## Limites et perspectives

Le laboratoire explore une architecture, il ne qualifie pas un système industriel. MQTT anonyme, identifiants de démonstration, checkpointer mémoire, règles non calibrées, dépendances non verrouillées pour toutes les plateformes et audits de sécurité à approfondir. Une production exige notamment authentification, TLS, segmentation OT/IT, robustesse réseau, mesures de latence et ressources, tests sur données représentatives, déploiement signé et rollback réel. Computer Vision, GPU, LLM, Kubernetes et Terraform sont des pistes, non des fonctionnalités du prototype.

Aucune clé API n'est nécessaire pour les démonstrations locales. Ne pas publier de secrets ni de données industrielles. Voir le [portail](portal/index.html) pour la matrice des technologies et les perspectives.
