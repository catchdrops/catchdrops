# catchdrops : le site et le compte X qui se mettent à jour tout seuls

Ce dossier contient le site catchdrops, en anglais par défaut (`dist/index.html`) et en français (`dist/fr/index.html`), et quatre robots qui tournent gratuitement sur GitHub :

| Robot | Quand | Ce qu'il fait |
|---|---|---|
| **Données et site** (`site.yml`) | toutes les heures | Relit DefiLlama : TVL à jour, protocoles qui lancent leur token (ils quittent l'annuaire « sans token »), nouveaux protocoles sans token au-dessus de 3 M$ de TVL avec leur logo. Vérifie que rien n'est cassé, puis republie le site. |
| **Posts X** (`posts.yml`) | 4 créneaux par jour | Prépare les posts du jour avec un visuel aux couleurs du site : rappel de claim ou de TGE, token lancé, airdrop du jour, tier list du lundi, nouveaux protocoles du dimanche. Publie les posts factuels ; les autres attendent ta validation. |
| **Radar** (`radar.yml`) | toutes les 6 heures, si activé | Lit les derniers posts de tes 18 comptes d'airdrop, compte quels projets ils citent (indicateur « buzz » sur le site) et liste les comptes cités par plusieurs d'entre eux qui ne sont pas encore sur le site. |
| **Annonces officielles** (`news.yml`) | toutes les 3 heures, si activé | Lit les nouveaux posts des comptes X officiels des projets suivis (`data/x_handles.json`), garde ceux qui parlent d'airdrop, de points, de snapshot, de claim ou de TGE, et les affiche sur chaque fiche (« Latest announcements ») et en tête du bloc « Official accounts ». |

Les dates de TGE, les saisons de points ou les allocations ne se lisent dans aucune API : elles restent vérifiées à la main ou par l'agent IA quotidien décrit dans `AGENT.md`. Chaque fiche affiche sa date de vérification et passe en « à revérifier » au bout de 10 jours.

## Mise en route

1. **Domaine.** Achète-le, puis mets-le dans `config.json` (`site_url` et `domain`).
2. **GitHub.** Crée un compte gratuit, puis un dépôt **public** (les robots y sont gratuits sans limite de minutes ; tes clés restent secrètes dans les « Secrets »). Envoie-y tout ce dossier, ou connecte GitHub à Claude et je le fais pour toi.
3. **Hébergement.** Dans le dépôt : Settings → Pages → Source : **GitHub Actions**. Puis Settings → Pages → Custom domain : ton domaine. Chez ton registrar, ajoute 4 enregistrements A vers `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`, et un CNAME `www` vers `<ton-pseudo>.github.io`.
4. **Compte X @catchdrops.** Crée-le, puis active le label : Paramètres → Ton compte → Automatisation → choisis ton compte perso comme compte gestionnaire. C'est obligatoire pour un compte qui publie seul.
5. **Accès développeur X.** Sur console.x.com : crée une app, mets ses permissions en **Read and write**, achète quelques crédits, puis génère les clés (dans cet ordre, sinon les clés ne pourront pas publier).
6. **Secrets GitHub.** Settings → Secrets and variables → Actions → New repository secret : `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` et, pour le radar, `X_BEARER_TOKEN`.
7. **Test à blanc.** Tant que la variable `DRY_RUN` n'existe pas, rien n'est publié : lance « Posts X » depuis l'onglet Actions et lis les posts dans le journal. Quand ils te plaisent, ajoute la variable `DRY_RUN` = `false` (onglet Variables).
8. **Radar et annonces.** Ajoute la variable `RADAR` = `true` pour le radar, et `NEWS` = `true` pour les annonces des comptes officiels. Les deux utilisent le secret `X_BEARER_TOKEN`.

## Valider un post

Les posts « à valider » arrivent comme des issues GitHub avec le texte et le visuel. Réponds `/publier` (depuis l'app GitHub sur ton téléphone, par exemple) pour le publier, ou ferme l'issue pour l'abandonner. Seul le propriétaire du dépôt peut valider.

## Coûts

- GitHub et l'hébergement : gratuits avec un dépôt public.
- API X, payante à l'usage depuis février 2026 : environ 0,015 $ par post, 0,20 $ s'il contient un lien. Avec 4 posts par jour et un lien chacun, compte autour de 25 $ par mois. Pour réduire : `"link": "bio"` dans `config.json` → `posts` remplace le lien par « Link in bio » (≈ 2 $ par mois).
- Radar : environ 0,005 $ par post lu. Pour 18 comptes qui postent 5 à 15 fois par jour, compte 15 à 40 $ par mois.
- Annonces officielles : environ 0,005 $ par post lu, et seuls les nouveaux posts sont lus. Pour 32 comptes qui postent 2 à 4 fois par jour, compte 10 à 20 $ par mois (plus 0,32 $ une seule fois pour retrouver les comptes).

Les tarifs changent : vérifie-les sur console.x.com avant d'acheter des crédits.

## Règles X respectées par le robot

- Publication uniquement par l'API officielle : pas de scraping, pas de navigateur piloté.
- Label « Automated » sur le compte.
- Aucune mention ni réponse automatique à d'autres comptes, aucun post automatique sur les tendances.
- Pas de doublons : chaque post a un identifiant et n'est jamais republié.
- Les comptes du radar servent à repérer ; leurs posts ne sont jamais recopiés.

## Les fichiers

- `config.json` : nom, domaine, créneaux de publication (`posts.tz` : fuseau des « today/tomorrow », UTC par défaut ; `posts.link` : `url` ou `bio`), seuil de l'annuaire, liste des comptes du radar.
- `data/` : toutes les données du site (`farms.json` = programmes notés, `db.json` = annuaire, `events.json` = échéances, `hist.json` = archives, `refs.json` = tes liens de parrainage, `changes.json` = journal des événements détectés, `guides.json` = guides détaillés par programme, `guide_rules.json` = règles d'or, `guide_cats.json` = routine et repères de budget par catégorie, `testnets.json` = testnets suivis, `x_handles.json` = comptes X officiels des projets, `news.json` = leurs dernières annonces, rempli par le robot).
- `i18n/en.json` : la mémoire de traduction français → anglais du site (voir « Langues »).
- `site/template.html` et `site/logos/` : le site lui-même.
- `scripts/` : les robots (Python, sans dépendance à part Pillow pour les logos et Playwright pour les visuels).
- `queue/` : la file des posts, leurs visuels et l'historique de ce qui a été publié.

### Liens de parrainage (`data/refs.json`)

```json
{
 "extended": {"url": "https://app.extended.exchange/join/TONCODE", "code": "TONCODE", "bonus": "10% off fees", "bonus_fr": "-10 % de frais"}
}
```

La clé est l'identifiant du programme (`extended`, `nado`…), d'un testnet (`flop`, `genlayer`…) ou d'un protocole de l'annuaire (`tydro`…). `bonus` est affiché sur la version anglaise, `bonus_fr` sur la française. Un lien dont le domaine diffère du site officiel est masqué automatiquement.

Dès qu'un lien est renseigné, il est utilisé partout où le site envoie vers le projet : clic sur son nœud dans l'animation (nouvel onglet), bouton « Open » des cartes à la une, encadré et lien « Sign up with the referral link » de la fiche, bouton « Join » des testnets, lien « ↗ referral » dans l'annuaire. Chaque lien porte la mention « referral » et `rel="sponsored"` ; la mention de rémunération apparaît sous l'animation et dans le pied de page. Sans lien, le nœud ouvre simplement la fiche.

### Langues

Le site est rédigé en français dans `data/` et `site/template.html` ; la version anglaise, servie par défaut, est produite à la construction avec `i18n/en.json` (texte français exact → traduction). Un texte absent de la mémoire reste en français sur la version anglaise : `python scripts/build.py` affiche combien il en manque, et `python scripts/i18n.py missing` les liste. Ajoute la traduction dans `i18n/en.json`, ou le texte dans la liste `__keep__` s'il doit rester identique (nom propre). Un visiteur dont le navigateur est en français voit un bandeau qui propose la version française ; son choix est mémorisé.

Pour ajouter une langue : copie `i18n/en.json` en `i18n/es.json`, traduis les valeurs, puis ajoute `("es", "es/")` à `LANGS` dans `scripts/build.py` et `["es", "Español"]` à `LANGS` dans le site.

## Commandes locales

```bash
python scripts/update_data.py          # chiffres DefiLlama
python scripts/build.py                # construit dist/index.html (anglais) et dist/fr/index.html
python scripts/i18n.py missing         # textes français sans traduction anglaise
python scripts/news.py                 # annonces des comptes officiels (X_BEARER_TOKEN)
python scripts/check.py                # garde-fou
python scripts/posts.py generate       # prépare les posts du jour
DRY_RUN=true python scripts/posts.py publish
python tests/test_xapi.py              # vérifie la signature des requêtes X
python tests/test_i18n.py              # traduction : page anglaise complète
python tests/test_posts_en.py          # posts générés en anglais
# test_radar.py et test_news.py écrivent dans data/ : lance-les sur une copie du dossier
```
