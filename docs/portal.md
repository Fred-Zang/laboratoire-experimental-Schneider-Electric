# Portail statique autonome

Le portail rend lisibles l'architecture, les preuves expérimentales, les limites et les pistes d'industrialisation. Il n'exécute pas le laboratoire et ne présente pas de télémétrie en direct.

## Consultation et validation

```bash
make portal           # vérifie le contenu et les assets
make validate-portal  # contrôles statiques, Ruff et tests
make serve            # http://127.0.0.1:8080/ (Ctrl+C pour arrêter)
```

Seul le dossier `portal/` est servi. Ne jamais servir la racine du dépôt : elle contient potentiellement des fichiers locaux privés. Le site fonctionne sans dépendance JavaScript distante. Les commandes sont copiables, les diagrammes zoomables, déplaçables et consultables dans une fenêtre agrandie. La matrice est filtrable. Les sources Python sont identifiées par leur chemin et deviennent des liens vers le dépôt sur son GitHub Pages standard.

## Mermaid et maintenance

Les six fichiers `portal/diagrams/*.mmd` sont les sources. Les SVG sont des rendus de ces diagrammes, produits à partir de la bibliothèque de rendu présente dans le laboratoire historique, sans redistribution de cette bibliothèque. Le portail contient le SVG et la source Mermaid correspondante ; une modification du diagramme implique la mise à jour des deux fichiers ainsi que du bloc source visible dans `index.html`. Utiliser un outil Mermaid approuvé et vérifier le rendu avant de valider la modification. Les licences des outils tiers restent à vérifier avant redistribution de leurs binaires ; aucun bundle Mermaid n'est fourni ici.

`evidence.json` contient des valeurs agrégées des recettes R04 et R06 du 26 novembre 2026. Si les métriques sont mises à jour, les chiffres affichés dans `index.html` doivent être mis à jour avec la même date et le même périmètre. Ne pas copier les logs bruts, identifiants, fichiers de configuration locaux ou données d'exécution dans le site.

## Publication GitHub Pages

Le workflow `.github/workflows/pages.yml` vérifie le contenu puis publie uniquement `portal/` sur GitHub Pages. Après création du dépôt et vérification de son contenu public, choisir **Settings > Pages > Source: GitHub Actions**, puis déclencher le workflow manuellement ou lors d'un push sur `main`. L'URL est indiquée par le déploiement réussi. Le site ne nécessite pas de serveur Python distant.

Une intégration ultérieure dans un portfolio peut simplement héberger ce même dossier statique sous un sous-répertoire ou pointer vers GitHub Pages. Les assets utilisent des chemins relatifs. Hors du GitHub Pages standard, les chemins de code restent visibles sans liens automatiques. Aucun compte, secret, nom de domaine ou déploiement externe n'est configuré par le patch.
