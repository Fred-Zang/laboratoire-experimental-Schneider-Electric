# Laboratoire expérimental Edge AI — Schneider Electric

[![CI](https://github.com/Fred-Zang/laboratoire-experimental-Schneider-Electric/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Fred-Zang/laboratoire-experimental-Schneider-Electric/actions/workflows/ci.yml)
[![Portail](https://github.com/Fred-Zang/laboratoire-experimental-Schneider-Electric/actions/workflows/pages.yml/badge.svg?branch=main)](https://fred-zang.github.io/laboratoire-experimental-Schneider-Electric/)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-2ea44f)](LICENSE)

**De la donnée industrielle au diagnostic supervisé, au plus près des équipements.**

Projet personnel indépendant, sans affiliation à Schneider Electric. Toutes les mesures sont synthétiques ; aucune commande industrielle réelle n’est exécutée.

## Découvrir le laboratoire

### [Ouvrir le portail interactif Edge AI](https://fred-zang.github.io/laboratoire-experimental-Schneider-Electric/)

Six diagrammes interactifs, résultats expérimentaux, matrice des technologies et glossaire. Le portail est autonome : aucune installation Python ni clé API n’est nécessaire pour le consulter.

## Résultats vérifiés

| Indicateur | Recette locale R06 — 26 novembre 2026 |
|---|---:|
| Tests Python | 129/129 |
| Contrôles de recette | 12/12 |
| Couverture lignes et branches | 65,74 % (66 % arrondis) |
| Mypy | 0 erreur sur 44 fichiers |
| Bandit | 0 alerte moyenne ou élevée ; 1 faible |
| pip-audit | Aucune vulnérabilité connue signalée lors de la recette |
| Docker E2E | 2/2 : MQTT et OPC UA |
| Benchmark LangGraph | 5/5, contre 4/5 initialement |

**Validation distante du premier commit public `04a8f73` :** CI réussie en 2 min 15 s ; GitHub Pages réussi en 30 s après activation et relance manuelle. Le portail a été ouvert et contrôlé visuellement. Les badges indiquent l’état des workflows sur `main`, pas une certification industrielle.

[Historique des résultats](docs/release-status.md) · [Preuves JSON](portal/evidence.json) · [Exécutions GitHub Actions](https://github.com/Fred-Zang/laboratoire-experimental-Schneider-Electric/actions)

## Architecture

<p align="center"><img src="portal/diagrams/architecture.svg" alt="Deux sources industrielles simulées convergent vers le traitement Edge, le stockage et le dashboard" width="540"></p>

Les deux modes d’acquisition sont testés séparément. Le broker MQTT découple les producteurs et consommateurs ; Python valide les mesures et exécute un modèle ML léger sur CPU. SQLite conserve les données et FastAPI les expose au dashboard.

### Diagnostic supervisé et gestion de flotte

| Expérimentation | Fonctionnement |
|---|---|
| LangGraph | Graphe déterministe, abstention si les preuves sont insuffisantes, pause volontaire pour validation humaine. |
| LangChain | Outil de consultation en lecture seule ; aucun LLM génératif nécessaire. |
| Flotte Edge | Trois agents virtuels, Control Plane local, synchronisation et mises à jour OTA simulées. |

<p align="center"><img src="portal/diagrams/agentic.svg" alt="Graphe du diagnostic supervisé" width="510"></p>

Le diagnostic est déclenché séparément, en mémoire, et n’est pas automatiquement abonné au broker. Les six diagrammes complets sont disponibles dans le [portail interactif](https://fred-zang.github.io/laboratoire-experimental-Schneider-Electric/).

## Démarrage rapide (Linux)

Prérequis : Git, Make, Python 3.12 recommandé, venv/pip, Docker Compose v2 et accès Internet pour les dépendances et images. Ports 1883, 4840, 8002, 8003 et 8008 disponibles pour les recettes.

```bash
make install
make lint
make types-all
make test
make benchmark
```

Choisir une seule source à la fois :

```bash
make up          # simulation MQTT
make demo        # vérifier les données et services
make down        # arrêter les services
```

```bash
make up-opcua    # simulation OPC UA et passerelle MQTT
make demo
make down
```

Dashboard : `http://127.0.0.1:8008/` ; API Edge : `http://127.0.0.1:8002/docs` ; Control Plane : `http://127.0.0.1:8003/docs` (après démarrage).

```bash
make diagnostic-demo
make validate-delivery
make portal
make serve        # portail local : http://127.0.0.1:8080/
```

Les recettes Docker utilisent des données vierges et arrêtent leurs propres conteneurs. `make down` ne supprime pas les données ordinaires. Voir `make help`.

## Documentation et maintenance

| Ressource | Contenu |
|---|---|
| [Architecture](docs/architecture.md) | Flux, composants et interfaces |
| [Agentic AI](docs/agentic-ai.md) | Diagnostic, évaluation et limites |
| [Software Engineering](docs/software-engineering.md) | Qualité, sécurité et tests |
| [Déploiement](docs/deployment.md) | Services et recettes Docker |
| [Maintenance](docs/maintenance.md) | Modules, interfaces et tests associés |
| [Décisions architecturales](docs/decisions/) | 14 ADR |
| [Publication](docs/publication.md) | Processus de livraison |

## Automatisation GitHub

Deux workflows distincts : `ci.yml` contrôle la qualité et l’intégration ; `pages.yml` valide puis publie uniquement `portal/`. La publication statique n’est pas un déploiement industriel des services Python. Aucun registre GHCR ni CD applicative n’est validé.

## Limites et licence

Prototype non qualifié pour la production : MQTT anonyme, identifiants de démonstration, état LangGraph en mémoire, modèle non calibré sur données réelles et dépendances non verrouillées pour toutes les plateformes. TLS, authentification, segmentation OT/IT, performance, déploiement signé et rollback réel restent à approfondir. GPU, Computer Vision, LLM génératif et LangSmith distant restent hors périmètre validé.

Code original sous [licence MIT](LICENSE). Les composants tiers conservent leurs propres licences ; leur revue exhaustive reste à finaliser avant redistribution d’images ou de dépendances embarquées.
