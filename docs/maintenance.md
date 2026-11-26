# Guide de maintenance du laboratoire

Le laboratoire expérimente deux chaînes de télémétrie industrielles, une inférence ML sur CPU et un diagnostic supervisé déclenché séparément. Il ne commande aucun équipement physique. Les données sont synthétiques.

## Parcours du code

```mermaid
flowchart TD
  A[Simulateur MQTT] --> C[Broker Mosquitto]
  B[Automate OPC UA] --> G[Passerelle] --> C
  C --> E[Edge subscriber] --> F[Classification et ML]
  F --> S[(SQLite)] --> H[API Edge] --> I[Dashboard]
  J[Diagnostic explicite] --> K[LangGraph] --> L[Validation humaine]
  M[Agents Edge] <--> N[Control Plane]
  O[Outbox] --> N
```

Les flux de diagnostic et de flotte sont des expérimentations complémentaires ; le graphe n'est pas automatiquement déclenché par le broker.

## Responsabilités et validation

| Domaine | Code | Tests représentatifs |
|---|---|---|
| Configuration et sécurité | [common](../src/industrial_edge_lab/common/) | [test_config_contract.py](../tests/unit/test_config_contract.py), [test_http_security.py](../tests/unit/test_http_security.py), [test_logging.py](../tests/unit/test_logging.py) |
| Simulation | [simulator](../src/industrial_edge_lab/simulator/) | [test_simulator_machines.py](../tests/unit/test_simulator_machines.py) |
| Acquisition OPC UA | [opcua](../src/industrial_edge_lab/opcua/) | [test_opcua.py](../tests/unit/test_opcua.py) |
| Passerelle | [gateway](../src/industrial_edge_lab/gateway/) | [test_gateway.py](../tests/unit/test_gateway.py) |
| Traitement et stockage | [edge](../src/industrial_edge_lab/edge/) | [test_edge_processing.py](../tests/unit/test_edge_processing.py), [test_edge_store.py](../tests/unit/test_edge_store.py), [test_edge_api.py](../tests/unit/test_edge_api.py) |
| Inférence CPU | [ml](../src/industrial_edge_lab/ml/) | [test_ml_model.py](../tests/unit/test_ml_model.py) |
| Diagnostic et évaluation | [agentic](../src/industrial_edge_lab/agentic/) | [test_diagnostic_session.py](../tests/unit/test_diagnostic_session.py), [test_agentic_evaluation.py](../tests/unit/test_agentic_evaluation.py), [test_observability.py](../tests/unit/test_observability.py) |
| Gestion centrale | [control_plane](../src/industrial_edge_lab/control_plane/) | [test_control_plane_api.py](../tests/unit/test_control_plane_api.py), [test_fleet_ota.py](../tests/unit/test_fleet_ota.py), [test_sync_api.py](../tests/unit/test_sync_api.py) |
| Flotte et OTA simulée | [fleet](../src/industrial_edge_lab/fleet/) | [test_fleet_agent.py](../tests/unit/test_fleet_agent.py), [test_fleet_ota.py](../tests/unit/test_fleet_ota.py) |
| Synchronisation | [sync](../src/industrial_edge_lab/sync/) | [test_sync_outbox.py](../tests/unit/test_sync_outbox.py) |
| Supervision | [dashboard](../src/industrial_edge_lab/dashboard/) | [test_dashboard.py](../tests/unit/test_dashboard.py) |

## Inventaire des interfaces Python

Les responsabilités ci-dessous reprennent les docstrings des sources disponibles (les noms historiques restent compatibles). Ce guide décrit les interfaces en français et renvoie directement à leurs implémentations.

### [agentic/demo.py](../src/industrial_edge_lab/agentic/demo.py)

Démonstration synthétique : traitement Edge, puis diagnostic supervisé.

- `demo`: Enchaîne les composants en mémoire, sans broker, cloud ni automate.
- `main` : point d’entrée CLI ; consulter les arguments et le contrat dans le code source.

### [agentic/evaluation_p13.py](../src/industrial_edge_lab/agentic/evaluation_p13.py)

P13 : évaluation déterministe de cinq incidents synthétiques P06.

Aucune lecture OT, aucun LLM, aucun envoi réseau en mode local.
Le contrat historique est conservé pour mesurer la correction des contradictions.

- `cases`: Retourne des scénarios fixes, isolés de toutes données industrielles.
- `input_for`: Construit les entrées autorisées par le graphe existant.
- `evaluate_case`: Évalue hypothèse, décision, interdiction OT, provenance et sécurité HITL.
- `local_evaluation`: Exécute le vrai graphe en mode déterministe, sans accès à LangSmith.
- `cloud_permission`: Exige consentement explicite, clé et projet dédié aux données synthétiques.
- `langsmith_evaluation`: Publie un jeu synthétique puis une expérience avec évaluateurs déterministes.
- `main`: Interface CLI pour les deux modes, sans activation implicite du cloud.

### [agentic/observability_p12.py](../src/industrial_edge_lab/agentic/observability_p12.py)

P12 : traces locales contrôlées d'un vrai graphe LangGraph P06.

Le mode cloud est EXPLICITE, exclusivement sur données synthétiques.
Cette démonstration n'accède ni à l'automate OPC UA ni au réseau OT.

- `synthetic_incident`: Fournit l'incident fixe et public qui est le seul scénario accepté.
- `allow_langsmith`: Refuse le cloud sans double validation et clé LangSmith existante.
- `trace_demo`: Exécute les vrais nœuds LangGraph ; journalise des métadonnées seules.
- `main`: Commande CLI, sortie par défaut confinée dans logs/ (non versionnée).

### [agentic/session.py](../src/industrial_edge_lab/agentic/session.py)

Session interactive locale, sans action OT ni transmission distante.

- `DiagnosticSession`: Un thread isolé par incident ; état conservé en mémoire du processus.
- `start`: Démarre une seule fois la session et mémorise une éventuelle pause.
- `resume`: Reprend le même thread après une décision booléenne, sans action OT.

### [agentic/tools.py](../src/industrial_edge_lab/agentic/tools.py)

Contrat LangChain Core pour un outil de télémétrie sans accès externe.

- `telemetry_evidence`: Sélectionne au plus dix événements fournis pour la machine demandée, en lecture seule.
- `read_telemetry_node`: Le graphe appelle explicitement l'outil ; aucun LLM ne choisit ses permissions.

### [agentic/workflow.py](../src/industrial_edge_lab/agentic/workflow.py)

LangGraph : IN incident simulé, OUT diagnostic cité et audit HITL.

CLI: python -m industrial_edge_lab.agentic.workflow
Dépendances: langgraph (recommandé), sqlite3 facultatif. Aucune action OT.
Un exécuteur de secours parcourt les mêmes nœuds de manière déterministe.

- `IncidentState`: Contrat de données du graphe inspectable et archivable.
- `read_telemetry`: Outil en lecture seule : au plus 10 événements, sans accès réseau.
- `classify`: Analyse la dernière mesure, sans générer d'hypothèse hors des preuves.
- `human_gate`: Garde-fou : un rapport seul peut être approuvé, jamais un acte sur machine.
- `render_report`: Crée un diagnostic traçable sans inventer de source documentaire.
- `route_after_classify`: Les preuves insuffisantes ne peuvent jamais être approuvées.
- `insufficient` : point d’entrée ou interface à lire dans le code source.
- `review_interrupt`: Suspend le graphe avant toute approbation explicite du rapport.
- `compile_graph`: Construit un vrai StateGraph LangGraph lorsqu'il est disponible.
- `run`: Exécute le graphe typé et conserve une trace indépendante du moteur.
- `main`: Démontre le circuit sans accès au réseau ni aux machines physiques.

### [common/archive_check.py](../src/industrial_edge_lab/common/archive_check.py)

Contrôle strict d'une archive JSONL pour les essais Docker P01.

IN : chemin du fichier JSONL, nombre de lignes avant démarrage et mode de contrôle.
OUT : nombre d'événements (snapshot) ou nombre de nouveaux événements (check).
CLI : python -m industrial_edge_lab.common.archive_check snapshot CHEMIN
      python -m industrial_edge_lab.common.archive_check check CHEMIN BASELINE
Dépendances : bibliothèque standard Python, aucune bibliothèque extérieure.
Codes retour : 0 succès, 1 attente (aucun nouvel événement), 2 erreur de lecture/schéma.

- `ArchiveInvalid`: Signale une archive illisible ou contenant un événement invalide.
- `event_count`: Valide les lignes JSON et compte les événements effectivement archivés.
- `main`: Fournit une interface CLI déterministe pour le script de test Bash.

### [common/config.py](../src/industrial_edge_lab/common/config.py)

Lit une configuration locale commune à VS Code, Spyder et aux futurs services.

IN : chemin éventuel d'un fichier .env et variables d'environnement du processus.
OUT : dataclass LabConfig immuable avec chemins absolus et valeurs validées.
CLI : python -m industrial_edge_lab.common.config
Dépendances : bibliothèque standard Python 3.10+ ; aucune API ni connexion réseau.
Effets : aucune écriture ; affiche la configuration non secrète si invoqué en CLI.

La lecture explicite évite de dépendre du répertoire courant de Spyder.
Pour une clé définie à deux endroits, la variable d'environnement du processus
est prioritaire sur la valeur du fichier .env.

- `read_dotenv`: Lit les lignes KEY=VALUE sans exécuter de code ni remplacer l'environnement.
- `resolve_directory`: Résout un répertoire absolu ou relatif depuis la racine du dépôt.
- `LabConfig`: Configuration validée et indépendante du répertoire de travail courant.
- `load_config`: Assemble .env et environnement, puis valide les valeurs nécessaires au P00.

### [common/http.py](../src/industrial_edge_lab/common/http.py)

Transport HTTP du laboratoire : schémas explicites, sans redirection.

- `NoRedirect`: Ne jamais transmettre les en-têtes ou les données vers une redirection.
- `open_http`: Refuser les protocoles locaux et les URL avec identifiants intégrés.

### [common/logging_setup.py](../src/industrial_edge_lab/common/logging_setup.py)

Configure l'affichage terminal et l'archivage JSONL rotatif des événements.

IN : nom du composant, LabConfig, identifiant de corrélation facultatif.
OUT : logger Python actif ; stdout et fichier logs/<component>.jsonl.
CLI : python -m industrial_edge_lab.common.logging_setup
Dépendances : bibliothèque standard ; LabConfig local.
Effets : crée logs/, écrit un événement de démonstration, sans fermer le terminal.

Aucun secret ou payload industriel réel ne doit être placé dans les messages.

- `JsonLineFormatter`: Rend chaque événement comme un objet JSON exploitable par des outils externes.
- `configure_logging`: Crée deux handlers sans les dupliquer lors des exécutions Spyder répétées.

### [common/measurements.py](../src/industrial_edge_lab/common/measurements.py)

Calcule une mesure thermique déterministe pour les premiers tests et Spyder.

IN : identifiant machine, température en degrés Celsius, seuil facultatif.
OUT : dictionnaire inspectable (machine, température, seuil, anomalie, état).
CLI : python -m industrial_edge_lab.common.measurements
Dépendances : bibliothèque standard ; aucun capteur ni modèle requis.
Effets : aucun, hormis l'affichage du résultat en exécution directe.

- `analyze_temperature`: Classe un échantillon simple, sans confondre règle de test et modèle IA.

### [control_plane/api.py](../src/industrial_edge_lab/control_plane/api.py)

API HTTP locale du Control Plane P03.

CLI: uvicorn industrial_edge_lab.control_plane.api:app --host 127.0.0.1 --port 8003
Dépendances: FastAPI, sqlite3. IN: JSON REST de configuration et heartbeats.
OUT: JSON inventaire, versions, audit. Aucun déploiement réel dans P03.
IMPORTANT: sans authentification ; service lié à 127.0.0.1 sur l'hôte uniquement.

- `RegisterRequest`: Annonce initiale du matériel simulé.
- `HeartbeatRequest`: Mesure d'état réellement déclarée par un agent Edge.
- `DesiredRequest`: Déclaration d'un état désiré, sans exécuter de binaire.
- `database`: Crée une connexion par requête puis la ferme systématiquement.
- `safely`: Convertit les erreurs métiers en erreurs HTTP explicites.
- `health_check`: Expose l'état HTTP du service et valide l'accès SQLite.
- `nodes`: Liste les nœuds et la convergence vers leur état désiré.
- `node`: Retourne l'état observé d'un équipement Edge simulé.
- `node_register`: Inscrit de manière idempotente un équipement simulé.
- `node_heartbeat`: Accepte un heartbeat monotone et actualise la version observée.
- `node_desired`: Change uniquement l'état désiré, et non un logiciel industriel réel.
- `audit`: Liste les changements de configuration déclarés dans l'API.
- `ReleaseRequest`: Release de démonstration : artefact JSON, aucun programme exécutable.
- `RolloutRequest`: Liste ordonnée des nœuds : premier = Canary, autres = seconde vague.
- `DeploymentReport`: Compte rendu émis par un agent après contrôle d'intégrité et de santé.
- `api_release`: Publie un artefact de release immuable (simulé, JSON uniquement).
- `api_get_release`: Expose le contenu versionné accompagné de son checksum SHA-256.
- `api_start_rollout`: Cible seulement le Canary au démarrage; les autres nœuds attendent.
- `api_get_rollout`: Expose les étapes et les statuts de chaque nœud.
- `api_advance_rollout`: Autorise la vague générale après succès confirmé du Canary.
- `api_finish_rollout`: Marque completed uniquement après confirmation de chaque nœud.
- `api_deployment_report`: Consigne healthy ou rolled_back et arrête une campagne en échec.
- `SyncRequest`: Événement JSON borné pour la boîte de réception centrale.
- `verify_sync_token`: Rejette les appels sans jeton de démonstration, sans tracer la valeur.
- `sync_events`: Retourne un ACK stable, y compris lors de retransmissions.
- `sync_events_list`: Expose les identifiants reçus pour vérifier le scénario de reprise.

### [control_plane/deployments.py](../src/industrial_edge_lab/control_plane/deployments.py)

Gestion des releases, vagues Canary et états de livraison simulée P04.

CLI: importable par l'API FastAPI; aucune exécution de binaire distant.
Dépendances: stdlib sqlite3/hashlib/json. IN: versions, nœuds, rapports de santé.
OUT: manifestes immuables, états des rollouts, journaux d'audit SQLite.

- `initialize`: Crée les tables P04 sur un registre P03 existant sans effacer ses données.
- `timestamp`: Retourne une date UTC ISO pour tracer les créations de releases.
- `canonical`: Sérialise les données dans un ordre stable pour les empreintes SHA-256.
- `publish`: Publie une release immuable contenant uniquement des données JSON simulées.
- `get_release`: Retourne un manifeste et un artefact JSON vérifiables.
- `start_rollout`: Programme un Canary sur le premier nœud et une seconde vague sur les autres.
- `get_rollout`: Expose les résultats de chaque nœud et l'étape active du déploiement.
- `report`: Stocke l'issue d'une installation; un échec stoppe le rollout concerné.
- `advance`: N'ouvre la vague suivante que si le Canary a été déclaré healthy.
- `finish`: Clôture le rollout seulement si tous les nœuds sont healthy.

### [control_plane/registry.py](../src/industrial_edge_lab/control_plane/registry.py)

Registre SQLite durable de flotte Edge simulée.

CLI: python -m industrial_edge_lab.control_plane.registry --db data/fleet.sqlite
Dépendances: Python stdlib. IN: identifiants, versions et heartbeats JSON.
OUT: inventaire, état désiré, état réel, journal d'audit et statut de fraîcheur.
La réconciliation de P03 est une *simulation de configuration*, jamais une OTA.

- `utc_now`: Retourne une date UTC ISO8601 avec fuseau explicite.
- `validate_node`: Valide un identifiant de nœud stable fourni par l'agent.
- `validate_version`: Rejette les chaînes de version illisibles ou excessives.
- `connect`: Initialise le stockage local avec WAL pour lectures concurrentes.
- `register`: Inscrit un nœud de manière idempotente sans réinitialiser son état désiré.
- `get_node`: Retourne l'état de nœud et calcule la fraîcheur du heartbeat.
- `list_nodes`: Liste tous les nœuds du registre et leurs indicateurs dérivés.
- `set_desired`: Déclare une version cible sans changer la version effectivement exécutée.
- `heartbeat`: Met à jour l'état observé et empêche la régression des numéros de séquence.
- `audit_events`: Affiche les décisions récentes, sans inclure de secret.
- `main`: Montre l'inventaire via la CLI, sans démarrer de serveur HTTP.

### [dashboard/aggregate.py](../src/industrial_edge_lab/dashboard/aggregate.py)

P08 : corrélation, réduction des données et indicateurs sans dépendance réseau.

- `event_key`: Produit une identité stable à partir des champs de déduplication P02.
- `summarize`: Ne modifie aucune mesure et limite le nombre de lignes retournées.

### [dashboard/app.py](../src/industrial_edge_lab/dashboard/app.py)

Dashboard P08 en lecture seule : trois sources indépendantes, état dégradé explicite.

CLI: uvicorn industrial_edge_lab.dashboard.app:app --host 0.0.0.0 --port 8000
Aucune route de commande OT ni lecture des jetons de synchronisation.

- `remote_json`: Interroge une API locale bornée, sans transmettre de données sensibles.
- `local_backlog`: Lit l'outbox existante en mode SQLite strictement read-only.
- `snapshot`: Isolation des pannes : le dashboard continue si une API centrale est arrêtée.
- `health`: Liveness du dashboard ; ne dépend pas de la disponibilité du Control Plane.
- `ready`: Expose explicitement les sources dégradées sans empêcher l'affichage.
- `api_snapshot`: Retourne une vue sans secrets ni mutations.
- `home`: Interface entièrement statique, avec insertion sûre via textContent.

### [edge/api.py](../src/industrial_edge_lab/edge/api.py)

API de consultation en lecture seule du nœud Edge.

IN : base SQLite /app/data/edge-events.sqlite alimentée par MQTT.
OUT : GET /health, GET /stats, GET /events?limit=10 (JSON HTTP).
CLI : python -m uvicorn industrial_edge_lab.edge.api:app --host 0.0.0.0 --port 8000
Dépendances : fastapi, uvicorn, module edge.store.
Les endpoints ne commandent aucun automate et ne modifient aucune mesure.

- `database_path`: Résout le fichier SQLite, configurable pour les tests et Docker.
- `health`: Teste la lecture SQLite locale : 200 si accessible, 503 sinon.
- `stats`: Expose les compteurs locaux, même sans connexion au broker MQTT.
- `events`: Retourne les derniers événements conservés localement.

### [edge/processing.py](../src/industrial_edge_lab/edge/processing.py)

Valide et classe les messages télémétriques reçus par un runtime Edge.

IN : payload dict JSON contenant schema_version, machine_id, sequence, mesures.
OUT : événement enrichi avec anomalie, motifs et niveau de sévérité.
CLI : python -m industrial_edge_lab.edge.processing
Dépendances : bibliothèque standard uniquement ; aucune connexion au broker.

- `classify_message`: Vérifie la structure puis détecte des dépassements de seuil locaux.

### [edge/store.py](../src/industrial_edge_lab/edge/store.py)

Persistance locale SQLite pour un Edge déconnectable.

IN : dict d'événement classifié (schema_version, machine_id, sequence, status).
OUT : événement inséré ou doublon ignoré ; compteurs et historique consultables.
CLI : python -m industrial_edge_lab.edge.store --db data/p02-demo.sqlite --stats
Dépendances : sqlite3 / json / pathlib (bibliothèque standard).
SQLite est autonome et persiste dans le volume /app/data de l'Edge.

- `open_store`: Ouvre la base, crée le schéma et configure la concurrence WAL.
- `insert_event`: Enregistre atomiquement une mesure ; False si déjà reçue (QoS1).
- `counts`: Retourne le total des mesures et des anomalies durables.
- `last_events`: Charge les derniers événements, triés du plus récent au plus ancien.
- `main`: Affiche les statistiques de la base pour diagnostiquer le nœud.

### [edge/subscriber.py](../src/industrial_edge_lab/edge/subscriber.py)

Souscrit aux mesures MQTT et archive les diagnostics localement.

IN : broker MQTT, messages JSON sur industrial/v1/+/telemetry, EDGE_NODE_ID.
OUT : logs Edge JSONL, data/edge-events.jsonl et data/edge-events.sqlite.
CLI : python -m industrial_edge_lab.edge.subscriber
Dépendances : paho-mqtt>=2.1 ; processing.py pour classifier les mesures.
Politique : aucun contrôle d'automate industriel ; lecture seule.

- `append_event`: Archive un événement sur une ligne JSON UTF-8 avec flush immédiat.
- `run`: Souscrit au topic industriel et conserve chaque message valide reçu.

### [fleet/agent.py](../src/industrial_edge_lab/fleet/agent.py)

Agent Edge simulé de réconciliation en sortie HTTPS/HTTP local (laboratoire).

CLI: python -m industrial_edge_lab.fleet.agent
Dépendances: stdlib urllib/json. IN: FLEET_URL, EDGE_NODE_ID, AGENT_STATE_FILE.
OUT: heartbeats vers le Control Plane, état JSON durable et logs dans stdout.
P04 vérifie et installe uniquement des manifestes JSON; aucun binaire exécuté.

- `request_json`: Échange un JSON avec l'API centrale en appliquant un timeout réseau.
- `load_state`: Charge l'état local durable ou initialise une version symbolique.
- `save_state`: Sauvegarde l'état de façon atomique pour résister aux redémarrages.
- `reconcile_step`: Effectue un cycle : inscription, heartbeat, comparaison et simulation.
- `main`: Exécute en continu un agent simulé, sans commande destructive sur l'hôte.

### [fleet/ota.py](../src/industrial_edge_lab/fleet/ota.py)

Installation OTA simulée et vérification SHA-256, avec rollback atomique.

CLI: importé par fleet.agent ; démonstration via les commandes Makefile.
Dépendances: stdlib uniquement. IN: manifeste JSON HTTP, état local, chemin de release.
OUT: release JSON locale atomique, décision healthy/rolled_back, logs du caller.
AUCUN téléchargement ni exécution de binaire ou accès Docker : simulation contrôlée.

- `install_release`: Vérifie le hash et le healthcheck avant de remplacer l'artefact actif.

### [gateway/bridge.py](../src/industrial_edge_lab/gateway/bridge.py)

Acquisition OPC UA P10 puis transport MQTT au schéma P01.

Aucune écriture OPC UA, aucune commande de machine, aucun accès OT réel.
Les erreurs de qualité, de valeur et de fraîcheur bloquent la publication.

- `normalize`: Convertir une lecture OPC UA en télémétrie validée P01.
- `collect`: Lire en lecture seule les trois machines ; rejeter un cycle incomplet.
- `run`: Publier les snapshots sur Mosquitto avec QoS 1 et reconnexion réseau.
- `main`: Démarrer la passerelle avec des paramètres réseau explicites.

### [ml/model.py](../src/industrial_edge_lab/ml/model.py)

ML local léger : IN capteurs synthétiques, OUT modèle JSON SHA-256 et métriques.

CLI: python -m industrial_edge_lab.ml.model train data/ml/model.json
CLI: python -m industrial_edge_lab.ml.model predict data/ml/model.json 88 3.1
Dépendances: bibliothèque standard. Aucune désérialisation de code (pickle interdit).

- `samples`: Produit une série à graine fixe, étiquetée par un oracle de simulation.
- `split`: Scinde par identifiant stable pour éviter toute réutilisation train/test.
- `infer`: Applique un modèle sérialisé après validation de données finies et bornées.
- `validate`: Rejette schéma, types, versions et caractéristiques inattendus.
- `score`: Mesure précision et rappel en distinguant TP, TN, FP, FN.
- `train`: Apprend deux seuils par recherche sur grille, sans regarder le test.
- `save`: Écrit atomiquement une enveloppe JSON incluant un SHA-256 du modèle.
- `load`: Contrôle l'empreinte avant de retourner le modèle (pas de code exécutable).
- `predict_or_fallback`: Bascule vers les règles P01 si aucun modèle sûr n'est disponible.
- `main`: Point d'entrée CLI dont le code retour n'affecte pas la console parente.

### [opcua/client.py](../src/industrial_edge_lab/opcua/client.py)

Client OPC UA P10 en lecture seule : extrait les tags d'un automate fictif.

- `read_snapshot`: Lire toutes les variables par BrowseName, sans écrire dans l'espace OPC UA.
- `main` : point d’entrée CLI ; consulter les arguments et le contrat dans le code source.

### [opcua/model.py](../src/industrial_edge_lab/opcua/model.py)

Modèle déterministe de machines virtuelles; aucune connexion OT réelle.

La simulation distingue volontairement la donnée et son transport OPC UA.

- `MachineSnapshot` : point d’entrée ou interface à lire dans le code source.
- `snapshot`: Retourner une mesure reproductible; l'horodatage n'intervient pas dans les calculs.

### [opcua/server.py](../src/industrial_edge_lab/opcua/server.py)

Serveur OPC UA de démonstration, sans commande d'actionneur ni write utilisateur.

CLI : python -m industrial_edge_lab.opcua.server --host 127.0.0.1 --port 4840
Les valeurs sont générées en mémoire et ne proviennent d'aucun automate Schneider.

- `initial_values`: Isoler le mapping métier → OPC UA pour faciliter la validation des types.
- `serve`: Exposer les machines en lecture seule; seule la boucle serveur met à jour les tags.
- `main`: Valider les paramètres avant d'ouvrir le port OPC UA.

### [simulator/machines.py](../src/industrial_edge_lab/simulator/machines.py)

Génère des mesures industrielles synthétiques et des anomalies reproductibles.

IN : identifiant machine, index de mesure, scénario normal|overheat|vibration.
OUT : dictionnaire JSON sérialisable avec timestamp UTC, températures, vibrations.
CLI : python -m industrial_edge_lab.simulator.machines
Dépendances : bibliothèque standard, aucun broker nécessaire.
Conventions : aucune mesure industrielle réelle ; algorithme déterministe pour les tests.

- `generate_measurement`: Crée une mesure stable permettant de rejouer exactement un scénario.

### [simulator/publisher.py](../src/industrial_edge_lab/simulator/publisher.py)

Publie les mesures synthétiques via MQTT avec reprise sur déconnexion.

IN : MQTT_HOST, MQTT_PORT, SIM_MACHINE_IDS, SIM_FAULT_MODE, SIM_INTERVAL_SECONDS.
OUT : messages MQTT qos=1 sur industrial/v1/<machine_id>/telemetry et logs JSONL.
CLI : python -m industrial_edge_lab.simulator.publisher
Dépendances : paho-mqtt>=2.1, package industrial_edge_lab.
Arrêt : Ctrl+C ou signal Docker ; le terminal parent reste ouvert.

- `run`: Démarre un producteur MQTT et publie les capteurs jusqu'à arrêt demandé.

### [sync/inbox.py](../src/industrial_edge_lab/sync/inbox.py)

Inbox Control Plane P07 : IN event_id JSON, OUT SQLite sans doublon.

CLI : import via FastAPI endpoints. Dépendance : sqlite3 standard uniquement.

- `ensure`: Ajoute la boîte de réception sans réinitialiser l'inventaire P03.
- `ingest`: INSERT OR IGNORE protège contre retry et réponse HTTP perdue.
- `ids`: Liste les identifiants uniques présents au centre.

### [sync/outbox.py](../src/industrial_edge_lab/sync/outbox.py)

Outbox P07 : IN incidents JSON, OUT SQLite et accusés de réception durables.

CLI: python -m industrial_edge_lab.sync.outbox seed CHEMIN COMPTE
Dépendances: sqlite3 + stdlib; indépendant de Docker. Idempotence par event_id.

- `connect`: Active le mode WAL et les verrous temporisés pour agents concurrents.
- `validate`: Contrôle la taille du message et les caractères des identifiants.
- `enqueue`: Écrit la tâche dans une transaction, sans effacer un événement existant.
- `pending`: Restitue les messages à envoyer par ordre d'insertion stable.
- `attempted`: Comptabilise l'essai, même lorsque le réseau est indisponible.
- `acknowledge`: Marque transmis uniquement après confirmation explicite du centre.
- `stats`: Comptabilise les messages sans perdre ceux déjà acquittés.
- `main`: Sème des événements uniques pour les tests, sans écraser la base existante.

### [sync/worker.py](../src/industrial_edge_lab/sync/worker.py)

Worker P07 : outbox SQLite vers HTTP Control Plane; retry borné.

CLI: python -m industrial_edge_lab.sync.worker
IN: SYNC_DB_FILE, FLEET_URL, SYNC_SHARED_TOKEN ; OUT: acked SQLite, logs console.
Le worker ne lit jamais Docker.sock et n'exécute aucune commande distante.

- `send_one`: Un événement a toujours le même event_id lors des retransmissions.
- `flush_once`: Compte les tentatives et n'acquitte qu'après confirmation valide.
- `main`: Boucle à backoff plafonné, redémarrable sans perte d'information.

## Modifier sans régression

- Lire les contrats et les ADR dans `docs/decisions/` avant de modifier un flux.
- Ajouter un test portant sur le comportement attendu, puis modifier le code. Documenter les entrées, sorties, exceptions et effets de bord des nouvelles interfaces.
- Exécuter `make lint`, `make format-check`, `make types-all`, `make test` et `make benchmark`. Pour une modification réseau ou Docker, exécuter `make validate-release`.
- Ne pas confondre couverture et qualité : les boucles de services nécessitent des tests d'intégration et de défaillance supplémentaires.
- Garder les rapports locaux, secrets et données d'exécution hors du dépôt. Ne pas activer les traces distantes sans autorisation.

Les scripts historiques Pxx sont conservés à titre de compatibilité expérimentale ; le Makefile est le point d'entrée recommandé. Leur suppression nécessite une revue de leurs références.
