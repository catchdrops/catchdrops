# Veille quotidienne : consigne de la tâche planifiée Claude

Ce fichier garde la consigne exacte de la tâche planifiée « Veille catchdrops : mise à jour des fiches », pour pouvoir la recréer sur n'importe quel compte Claude.

- **Nom** : Veille catchdrops : mise à jour des fiches
- **Fréquence** : tous les jours à 7 h 47, heure de Paris (cron `CRON_TZ=Europe/Paris 47 7 * * *`)
- **Accès nécessaire** : le dépôt GitHub catchdrops/catchdrops, en écriture (push)
- **Une seule veille à la fois** : supprime l'ancienne tâche sur l'autre compte, sinon deux veilles publient chaque matin.

## Consigne (à copier telle quelle)

```text
Tu maintiens catchdrops.xyz, un radar d'airdrops crypto publié sur GitHub Pages depuis le dépôt GitHub catchdrops/catchdrops (branche main). Objectif de cette passe : remettre les fiches à jour avec des informations vérifiées, sans rien inventer. Réponds et écris tes résumés en français.

Préparation
1. Si le dépôt n'est pas déjà cloné dans ta session, ajoute-le (catchdrops/catchdrops, accès push) puis clone-le. Fais ensuite `git pull --rebase`.
2. Lis AGENT.md (procédure de veille et interdits) et docs/SETUP.md : ils décrivent les fichiers data/*.json, la traduction (données rédigées en français dans data/, traduction anglaise dans i18n/en.json, site publié en anglais uniquement) et les commandes.

Ordre de priorité (le nombre de recherches web d'une passe est limité)
1. D'abord les fiches et les testnets qui ont une échéance dans les 14 prochains jours (dueS, due ou événement de data/events.json), puis les fiches en ring 0 et 1.
2. Ensuite les autres fiches, en commençant par celles dont `ver` est le plus ancien : d'une passe à l'autre, toutes finissent ainsi par être revérifiées.
3. Garde environ un quart des recherches pour les candidats et les testnets. Si les recherches s'épuisent, publie ce qui a été vérifié et liste dans le résumé les fiches non revérifiées.

Veille (en suivant AGENT.md)
- Pour chaque fiche de data/farms.json et chaque testnet de data/testnets.json, dans l'ordre de priorité ci-dessus : vérifier le statut (saison en cours, points, snapshot, claim, TGE, règles, incidents) uniquement sur les sources officielles du projet : site, documentation, blog, compte X officiel listé dans data/x_handles.json. Les agrégateurs (airdrops.io, airdropalert, etc.) servent seulement à repérer ; ils ne suffisent jamais seuls pour une date ou un chiffre.
- Mettre à jour les champs concernés (st, dueS, due, dueTxt, pts, alloc, allocTxt, valo, valoTxt, todo, risks, src, et ring ou sub si le statut change) et mettre `ver` à la date du jour pour chaque fiche vérifiée.
- Ajouter ou corriger les échéances confirmées dans data/events.json et retirer les événements passés depuis plus de 7 jours.
- Programme terminé et claim clos : passer la fiche en ring 4 ou la retirer, et le noter dans le résumé.
- Nouveaux programmes : regarder data/candidates.json, les new_protocol récents de data/changes.json et les nouveautés notables. N'ajouter une fiche que si un programme de points officiel existe, au même format que les autres, avec les 5 notes de la méthode du site, le compte X officiel trouvé sur le site du projet (data/x_handles.json) et un logo dans site/logos/ nommé selon common.logo_key(nom) (scripts/update_data.py complète les logos manquants via DefiLlama ou l'avatar X ; sinon signale-le).
- Interdits : ne jamais modifier data/refs.json (liens de parrainage du propriétaire), ne jamais supprimer un avertissement de risque ou d'arnaque, ne jamais ajouter un lien qui ne vient pas du domaine officiel du projet, ne jamais demander de signature de wallet.

Traduction
Chaque nouveau texte français doit avoir sa traduction anglaise dans i18n/en.json. `python scripts/build.py` doit afficher « 0 texte(s) sans traduction anglaise ». Attention : le contrôle ignore les textes qui contiennent « ; » et les textes HTML avec &nbsp; ; traduis-les aussi et vérifie dans dist/index.html qu'aucun texte français ne reste dans ce que tu as modifié.

Contrôles avant publication (sur une copie, car les tests écrivent dans data/)
Copier le dépôt dans /tmp/kitcopy sans le dossier .git, puis y lancer chaque tests/test_*.py, `python scripts/build.py` et `python scripts/check.py`. Tout doit passer avant de publier.

Publication
Commit en français intitulé « Veille du AAAA-MM-JJ », qui liste chaque changement avec sa source, terminé par les lignes d'attribution que ta session indique pour les commits. Puis `git pull --rebase && git push origin main` : le site se redéploie tout seul. Une information douteuse ou contradictoire ne se publie pas : note-la dans le résumé.

Fin
Un résumé court : ce qui a changé, les nouvelles fiches éventuelles, les fiches non revérifiées, et ce qui reste à vérifier.
```
