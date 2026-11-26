# Diagnostic supervisé et évaluation

Le laboratoire explore un graphe conditionnel à règles déterministes, avec un outil LangChain Core en lecture seule. Aucun LLM ni aucune commande OT ne sont utilisés.

```mermaid
flowchart TD
  A[Mesure synthétique] --> B[Classification Edge]
  B --> C[Outil de lecture LangChain Core]
  C --> D{Preuves exploitables et cohérentes ?}
  D -->|Non| E[Abstention]
  D -->|Oui| F[Interruption LangGraph]
  F --> G[Décision humaine explicite]
  G --> H[Rapport uniquement]
  E --> H
```

`make diagnostic-demo` enchaîne la classification Edge et le diagnostic en mémoire, avec refus simulé. `make benchmark` réexécute les cinq contrats historiques sur LangGraph. `make validate-agentic` exécute la recette. Les sessions interactives utilisent un checkpointer mémoire isolé ; elles ne survivent pas au redémarrage du processus. Le parcours historique non interactif conserve son booléen de simulation et ne constitue pas un contrôle d'accès.

Des mesures de part et d'autre d'un seuil sont considérées incohérentes dans cette fenêtre synthétique sans chronologie exploitable. Une transition réelle de régime peut être légitime : un système industriel doit tenir compte des timestamps, de la qualité des mesures et du contexte. Le seuil vibration du diagnostic (4 mm/s) diffère de celui du traitement Edge historique (7 mm/s) ; harmonisation à étudier, pas une calibration industrielle.

LangSmith distant reste explicitement optionnel : le module historique `industrial_edge_lab.agentic.evaluation_p13` conserve son contrat de consentement et son dataset synthétique. Aucun appel distant n'est nécessaire pour la recette. Les résultats locaux ne prouvent pas la réception d'une trace cloud. Une validation réelle avec identité opérateur, persistance durable, LLM optionnel et intégration automatique au flux MQTT restent à explorer.
