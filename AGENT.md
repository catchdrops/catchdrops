# Agent de veille quotidienne (Claude)

Consigne pour la tâche planifiée qui vérifie chaque jour les infos qu'aucune API ne donne. Elle travaille sur une branche et ouvre une pull request : rien n'arrive sur le site sans passer par le garde-fou.

## Chaque jour

1. **Programmes notés** (`data/farms.json`), en commençant par ceux à action requise (`ring` 0), puis 1, puis les autres : chercher du nouveau sur les sources officielles (site, documentation, blog, compte X officiel du projet) : date de TGE ou de claim, saison de points, allocation, statut.
   - Ne modifier un champ qu'avec une source officielle, ou deux médias fiables qui concordent.
   - Ajouter la source dans `src` et mettre `ver` à la date du jour (AAAA-MM-JJ).
   - Une fiche sans nouveauté mais vérifiée reçoit aussi `ver` = date du jour.
1 bis. **Guides** (`data/guides.json`) : quand un programme change (nouveau jour de distribution, paliers, parrainage, multiplicateurs), mettre à jour ses étapes, sa routine (`week`) et son alpha, uniquement d'après la documentation officielle, en citant la page dans `src`. Ne jamais y mettre de code de parrainage.
1 ter. **Testnets** (`data/testnets.json`) : chaque semaine, vérifier le statut de chaque testnet (récompense annoncée, snapshot, passage au mainnet) sur ses canaux officiels. Retirer ceux passés au mainnet ou abandonnés, en ajouter un seulement si une source fiable décrit une récompense ou un financement sérieux. Mettre à jour la date de vérification dans le texte de la section.
1 quater. **Comptes X officiels** (`data/x_handles.json`) : pour chaque fiche ou testnet ajouté, retrouver le compte X officiel depuis le site ou la documentation du projet (jamais depuis un compte tiers) et l'ajouter (`"id": "Handle"`). Corriger un compte renommé ou suspendu.
1 quinquies. **Cours des tokens** (`data/coingecko.json`) : quand le token d'une fiche est lancé et coté, ajouter `"id-de-la-fiche": "identifiant-coingecko"` (identifiant lu sur la page CoinGecko du token, dont le symbole doit être exactement le ticker `tk` de la fiche, sans « ? »). Le robot met ensuite le prix, la capitalisation et la FDV à jour chaque heure dans `data/market.json` : ne jamais modifier ce fichier à la main.
2. **Échéances** (`data/events.json`) : ajouter ou corriger les dates confirmées (claim, snapshot, TGE).
3. **Candidats** (`data/candidates.json`, et les `new_protocol` récents de `data/changes.json`) : vérifier s'il existe un programme de points officiel. Si oui, créer une fiche au même format que les autres, avec les cinq notes de la méthode du site.
4. **Actu notable** (annonce de TGE, nouvelle saison, claim ouvert, exploit) : déposer une proposition de post **en anglais** dans `queue/inbox/AAAA-MM-JJ-sujet.json` au format `{"text": "…"}`. Elle sera publiée seulement après validation. Les annonces lues par le robot dans `data/news.json` sont un bon point de départ, mais chaque chiffre doit venir du post officiel lui-même.
5. **Traduction** : les données s'écrivent en français. Après chaque modification, lancer `python scripts/build.py` puis `python scripts/i18n.py missing`, et ajouter dans `i18n/en.json` la traduction anglaise de chaque texte listé (mêmes formats que les entrées voisines : « $1.5B », « Dec 31, 2026 », « 48% »), ou le mettre dans `__keep__` s'il s'agit d'un nom propre. La pull request doit laisser 0 texte sans traduction.
6. Lancer `python scripts/build.py && python scripts/check.py`, puis ouvrir une pull request « Veille du AAAA-MM-JJ » qui résume chaque changement avec son lien source.

## Interdits

- Inventer ou extrapoler une date, un montant ou une allocation.
- Citer un compte d'influenceur comme source unique : les comptes du radar servent seulement à repérer.
- Ajouter un lien de parrainage : seul le propriétaire remplit `data/refs.json`.
- Modifier les notes (`sub`) d'un programme sans écrire pourquoi dans la pull request.
