# Déploiement local et livraison

`make up` démarre la source MQTT synthétique ; `make up-opcua` sélectionne la source OPC UA. Les deux utilisent la même chaîne Edge, SQLite, API, flotte et dashboard. `make down` arrête tous les profils du nouveau projet. Les volumes persistants sont dans `data/runtime/`.

Services accessibles sur la boucle locale : MQTT 1883, OPC UA 4840 (profil OPC UA), API Edge 8002, Control Plane 8003, dashboard 8008. Le broker anonyme et le jeton de démonstration ne sont pas adaptés à la production. Aucun accès Docker.sock, aucune commande OT.

`make validate-delivery` lance deux recettes Docker avec des données vierges et un nom de projet unique. Les tests vérifient la provenance des événements, les trois machines, une anomalie, les trois agents et le dashboard. Les logs sont conservés et les conteneurs de recette arrêtés. Les tests unitaires couvrent la simulation de rollback OTA ; aucun binaire réel n’est déployé.

GitHub Actions exécute la recette à chaque push ou pull request. Publication GHCR, scan Trivy et CD réelle restent à valider séparément ; aucune publication automatique n’est activée. Les anciens lanceurs par patch sont historiques ; utiliser Makefile.

L’image Python commune est construite une seule fois par lancement (`docker compose build edge`), puis les services démarrent avec `up --no-build`. Cette séparation évite les collisions d’export concurrentes vers un même tag.
