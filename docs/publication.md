# Publication du laboratoire expérimental

La recette R06 vérifie les sources, les tests, le portail, les dépendances, la sécurité et les deux profils Docker. Les résultats sont conservés localement dans `reports/R06/`. Les contrôles de typage et de sécurité ne remplacent pas une qualification industrielle.

Avant toute publication : vérifier les droits sur le code et les diagrammes, choisir explicitement une licence, relire les fichiers suivis et leurs versions historiques. Ne jamais publier les rapports locaux, secrets ou données d'exécution. Créer un dépôt distant vide sous le compte personnel, configurer le remote et pousser uniquement après validation. Activer GitHub Pages avec GitHub Actions comme source. Vérifier les workflows sur GitHub puis créer le tag et la release. Aucun déploiement industriel ni CD réelle n'est revendiqué.

## Périmètre et traçabilité

Les lanceurs expérimentaux historiques sont conservés localement hors du périmètre Git ; les commandes publiques sont celles du Makefile. Les ADR décrivent les décisions à leur date et peuvent évoquer des chemins devenus obsolètes. Les tests sont nommés par responsabilité, sans modification de leurs assertions. Les deux anciens fichiers Compose de compatibilité sont remplacés par les profils de `compose.yaml`.

La licence du projet doit être choisie par le titulaire des droits. Vérifier également la provenance du modèle synthétique, les sources Mermaid et les conditions des dépendances Python et des images de base. Une analyse automatisée de secrets ou de vulnérabilités ne constitue pas une attestation juridique ni une garantie de sécurité.

Avant le push, examiner `git diff --cached --name-status` et `git ls-files`, puis exécuter `make validate-release` avec le Python du dépôt. Après publication, vérifier les workflows CI et Pages et ne créer une release qu’après validation distante.
