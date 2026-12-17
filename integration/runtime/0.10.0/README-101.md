# KSM 0.10.1 — Reprise sans boucle SLA

À installer à côté de la campagne 0.10.0 déjà présente, dans son dossier **0.10.0**. Même journal local, même verrou OS, même plan de 153 tâches et mêmes contrôles de périmètre. Ne pas relancer `Run-Campaign.ps1` (ancienne version). Lancer `Run-Campaign-101.ps1 -Apply`. Aucun prompt, migration, reset, redrive général, patch Orgo/Konnaxion ou redémarrage. L'installateur ne remplace pas les fichiers 0.10.0 existants.

## Correction
Orgo peut escalader une tâche IN_PROGRESS lorsque reactivity_deadline_at est passé. Réouvrir ESCALATED en IN_PROGRESS ne renouvelle pas cette échéance. La campagne 0.10.0 réouvrait les tâches prévues pour un détour ON_HOLD, mais les escalades se répétaient avant le tour suivant. Les journaux transmis observent 31/70 dossiers, 80/153 tâches et 1196 retours corroborés sans avance métier depuis le tour 13 environ.

0.10.1 termine une revue synthétique après une escalade corroborée, directement via la transition native ESCALATED → COMPLETED ou IN_PROGRESS → COMPLETED si une escalade corroborée a déjà eu lieu. Si un véritable détour reste réalisable avant escalade, le plan de pause/reprise est conservé. Un ON_HOLD en cours est repris normalement. Les motifs restent les résultats détaillés du plan synthétique; les détours absents ne sont jamais inventés. Les retours FAILED continuent à bloquer; aucune modification aux politiques SLA ou à un autre univers.

## Audit complet
GET work/task/:id/timeline?limit=100&offset=... remplace la timeline limitée à 100 du GET tasks/:id. Toutes les pages et leur total stable, identité, unicité et périmètre sont vérifiés, puis chaque événement TaskStatusChanged est comparé à la publication du même événement et au reçu. Les transitions et le compte de détours réellement observés restent dans `data/campaign-report.json`; `detours_not_observed_with_escalation` distingue les détours non observés avec escalade native. Un rapport incomplet ou divergent arrête l'audit; aucune preuve fabriquée. Les réserves restent valables : démonstration synthétique, non-validation de résultats institutionnels réels.

## Qualification
Le test hors ligne reproduit le cycle avec 52 réouvertures par tâche de détour (13 tâches), y compris historiques >100 événements et statuts ESCALATED ou IN_PROGRESS au moment de reprise. Il vérifie la terminaison, les 13 Worlds / 70 dossiers / 153 tâches, les chaînes, les pages et les garde-fous. Ne démontre pas l'état du runtime Windows réel.
