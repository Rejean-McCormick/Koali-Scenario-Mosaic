# KSM 0.10.0 — Campagne synthétique native

## Lancer sans confirmation manuelle
Installer dans `integration/runtime/0.10.0` du dépôt Mosaic. Dépend exactement de 0.9.0, de la projection 0.7.0 et du retour 0.8.0 qui sont déjà en place. Ne pas réinstaller les univers. Aucun patch de code Konnaxion/Orgo/IK et aucun restart.

```powershell
& .\Run-Campaign.ps1 -Apply
```

Le lancement explicite avec `-Apply` autorise uniquement ce plan synthétique des 13 Worlds existants. Il n'y a pas de prompt ni de confirmation à saisir. Sans `-Apply`, le programme valide et affiche seulement le périmètre du plan, sans connexion aux services.

Laisser le processus en cours. Le dashboard 0.9.0 continue de lire les mêmes données et peut attendre pendant un relevé/une opération. Ne pas lancer en parallèle des scripts de démarrage ou revue 0.7–0.9, ni une autre campagne. La cadence de login existante est préservée; le verrou OS 0.9 est partagé par les opérations. Le vrai temps dépend du réseau, des services, de la livraison asynchrone et de la disponibilité de la console. Le test hors ligne a besoin de 20 tours, chacun impliquant jusqu'à 13 authentifications espacées et des opérations natives. Prévoir un lancement long (p. ex. une heure, parfois davantage); aucune estimation garantie.

## Séquence
Le fichier `campaign.json` fixe les 153 résultats attendus de revue **dans le scénario**, par référence exacte de tâche. Une pause et une reprise sont prévues dans chacune des 13 histoires. Les justifications reprennent le récit (refus et relève, absence, interprète, modification logistique, objection, rectification, etc.); il ne s'agit pas d'un moteur qui calcule la météo, réalise un examen médical, délivre un permis, démontre un théorème ou certifie une institution.

Le script relit les statuts natifs, les releases privées CURRENT et les preuves du retour 0.8.0. Il valide les titres, références de tâches, organisations et dossiers; opère par tours de 13 Worlds plutôt que par une écriture massive. Pour chaque World :
1. L'étape courante doit être entièrement corroborée avant de progresser. Les retours en attente sont observés; un échec terminal bloque la campagne.
2. Si nécessaire, lancer le checkpoint par le script natif **0.7.0 Start-Checkpoint.ps1**, sans le modifier.
3. Appliquer une seule transition par tâche dans un tour, via le véritable API Orgo, révision et clé idempotente, dans l'organisation et le World exacts. Un détour prévu utilise IN_PROGRESS → ON_HOLD → IN_PROGRESS avant COMPLETED. Un statut ESCALATED peut être repris; une pause non prévue/une tâche FAILED ou CANCELLED bloque. L'opération COMPLETED signifie « revue du résultat de simulation terminée », pas un travail physique ou une validation réelle. Elle n'est jamais proclamée sans commande native et preuve de son retour.
4. Attendre les publications et reçus natifs. Résoudre le dossier en Orgo uniquement lorsque toutes les tâches et preuves de l'étape sont complètes. Puis passer à la suivante. Les 3 T0 déjà terminées du chantier sont reconnues; T1 déjà démarré est repris. Aucun rejeu des checkpoints déjà résolus.

Les états sont persistés par les propriétaires, pas par un fichier de simulation. Une justification contient le préfixe [SIMULATION KSM 0.10.0 — parcours préétabli]. Les pauses sont des statuts Orgo synthétiques, pas la preuve d'un refus d'un travailleur réel. Aucun vote ou attestation Konnaxion n'est fabriqué. Les partenaires cités dans les histoires sont fictifs dans ce contexte, notamment Université Laval et les administrations.

## Audit de fin
Quand toutes les étapes sont résolues, utiliser les histoires natives de chaque tâche (GET /api/v3/tasks/:id et ses WorkEvents TaskStatusChanged), comparer tous les event IDs avec les publications correspondant aux reçus SUCCEEDED 0.8, vérifier la chaîne exacte PENDING → IN_PROGRESS → … → COMPLETED. Le fichier `data/campaign-report.json` contient par World/étape/tâche le compte et les transitions observées, le total des détours prévus réellement observés. Le rapport n'est produit qu'à la fin d'un audit complet. Un détour absent de l'historique préexistant est signalé, jamais recréé artificiellement. Le rapport est privé/local et ne contient pas les notes originales des opérateurs ni de tokens.
`data/progress.json` contient le dernier relevé et les décisions prévues par World, **pas** une autorité de reprise. Le tableau de bord 0.9 reste la vue des événements vivants.

## Reprise/arrêt
Ctrl+C arrête les nouveaux appels; les commandes éventuellement déjà persistées restent en place. Ne pas tuer un worker ni supprimer les verrous des versions précédentes. Relancer le même bloc `Run-Campaign.ps1 -Apply` pour reprendre l'état natif, jamais désinstaller ou réinjecter les 153 tâches. Si une commande native échoue ou devient incertaine, le script s'arrête; inspecter le retour avant reprise. En cas de conflit de révision entre relevé et écriture, les actions sont reportées ou arrêtées, sans redrive. Une nouvelle campagne portant sur un état terminal ne crée pas une seconde histoire: elle audite ce qui existe.
Le plafond de 50 tours et cinq tours sans progression bloque une attente indéfinie. Le maximum peut être augmenté explicitement jusqu'à 100 via `-MaxRounds`, sans contourner les preuves ni réinitialiser.
