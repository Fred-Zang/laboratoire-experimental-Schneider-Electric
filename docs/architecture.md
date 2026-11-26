# Architecture fonctionnelle

Deux sources industrielles alternatives utilisent le même traitement Edge : simulation MQTT directe ou automate OPC UA virtuel, traduit en MQTT par une passerelle. Le broker assure le découplage publication/souscription.

```mermaid
flowchart TD
  PLC[Automate simulé] --> GW[Passerelle OPC UA vers MQTT]
  SIM[Simulateur MQTT] --> MQTT[Broker MQTT]
  GW --> MQTT --> EDGE[Validation, règles et inférence ML CPU]
  EDGE --> DB[(SQLite)] --> API[API REST] --> DASH[Dashboard]
  subgraph Plateforme Edge locale
    CP[Control Plane] <--> F[3 agents Edge virtuels]
    F --> O[OTA et rollback simulés]
    OUT[Outbox] --> S[Synchronisation différée]
    S --> CP
  end
  CP --> DASH
  subgraph Diagnostic séparé en mémoire
    D[Classification Edge] --> A[LangGraph supervisé]
    A --> E[Benchmark local]
  end
```

La classification Edge et le diagnostic sont enchaînés par `make diagnostic-demo` dans une expérimentation séparée : aucun abonnement MQTT automatique du graphe, aucun LLM génératif. Le contrôle humain est une interruption réelle avec décision simulée. La synchronisation et la gestion de flotte sont locales ; aucun cloud distant n'est nécessaire.

Le modèle ML synthétique est utilisé dans les deux recettes Docker. Le dashboard est accessible sur la boucle locale. Les interfaces de communication, contrats de données et responsabilités sont documentés dans le code. Voir [déploiement](deployment.md), [diagnostic](agentic-ai.md) et [portail](../portal/index.html).
