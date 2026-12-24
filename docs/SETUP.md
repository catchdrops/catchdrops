# catchdrops : le site et le compte X qui se mettent à jour tout seuls

Ce dossier contient le site catchdrops, publié en anglais (`dist/index.html`), et quatre robots qui tournent gratuitement sur GitHub :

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
- `data/` : toutes les données du site (`farms.json` = programmes notés, `db.json` = annuaire, `events.json` = échéances, `hist.json` = archives, `refs.json` = tes liens de parrainage, `changes.json` = journal des événements détectés, `guides.json` = guides détaillés par programme, `guide_rules.json` = règles d'or, `guide_cats.json` = routine et repères de budget par catégorie, `testnets.json` = testnets suivis, `x_handles.json` = comptes X officiels des projets, `news.json` = leurs dernières annonces, rempli par le robot, `coingecko.json` = identifiant CoinGecko des tokens lancés, `market.json` = leurs cours, rempli par le robot).
- `i18n/en.json` : la mémoire de traduction français → anglais du site (voir « Langues »).
- `site/template.html` et `site/logos/` : le site lui-même (le modèle se modifie directement dans le dépôt).
- `assets/fonts/` : police Inter (licence OFL) pour dessiner les images d'aperçu.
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

### Cours des tokens lancés

`data/coingecko.json` associe une fiche à l'identifiant CoinGecko de son token (`"lighter": "lighter"`). Chaque heure, `update_data.py` récupère le prix, la variation sur 24 h, la capitalisation et la FDV (CoinGecko, avec le prix DefiLlama en secours) et les écrit dans `data/market.json`. Le site les affiche dans la fiche (« Live price »), dans la colonne valorisation, dans l'estimateur (bouton « Use as base case ») et dans le portefeuille. Le cours n'est affiché que si le symbole renvoyé est exactement le ticker de la fiche, sans « ? », et jamais pour un stablecoin. Une clé gratuite « demo » de CoinGecko est facultative : secret `COINGECKO_API_KEY`.

### Pages des fiches et aperçus

`python scripts/build.py` écrit aussi, grâce à `scripts/seo.py` : une page par fiche (`catchdrops.xyz/<id>/`, en anglais, lisible sans JavaScript, avec son adresse de référence), une image d'aperçu par fiche pour X et les messageries (`og/<id>.png`, 1200 × 630), `og.png` pour l'accueil, `sitemap.xml` et `robots.txt`. Les posts du compte X et le bouton « Copy the page link » pointent vers ces pages ; « Share on X » ouvre un post prérempli.

### Référencement

Chaque construction écrit aussi des pages thématiques, en anglais et datées du mois : `airdrops/` (tout le classement), `claim/` (airdrops à réclamer), `calendar/`, `testnets/`, `no-token-protocols/` (annuaire DefiLlama) et une page par catégorie d'au moins 3 fiches (`perp-dex-airdrops/`…). Toutes figurent dans `sitemap.xml`, dans `llms.txt` (résumé lisible par les assistants IA) et dans le pied de page de l'accueil. Titre, description et données structurées (WebSite, Organization, fil d'Ariane) sont générés à chaque passage.

- **IndexNow** (Bing, Yandex, Seznam, Naver) : `scripts/indexnow.py` compare les empreintes des pages (sans les cours) avec `data/indexnow.json` ; après le déploiement, le robot signale les adresses modifiées. La clé `indexnow_key` de `config.json` est publique par nature (publiée en `/<clé>.txt`).
- **Google Search Console** et **Bing Webmaster Tools** : colle le code de validation « balise HTML » dans `config.json` → `site_verification.google` (ou `.bing`), pousse, puis valide et ajoute le sitemap `https://catchdrops.xyz/sitemap.xml`.

### Mesure d'audience (Umami, sans cookie)

Désactivée tant que `config.json` → `analytics.umami_website_id` est vide. Pour l'activer : crée un compte sur Umami Cloud, ajoute le site `catchdrops.xyz`, copie son « Website ID » (un identifiant public, pas un secret) dans `analytics.umami_website_id`, puis pousse. Le script n'est chargé que sur le vrai domaine et respecte « Do Not Track ». Le site envoie ces événements : `ref-click` (clic sur un lien de parrainage, avec le projet), `out-click` (lien officiel), `share-x`, `link-copy`, `fiche-open`, `csv-export`.

### Langue

Le site est rédigé en français dans `data/` et `site/template.html`, mais il est publié en anglais uniquement : la traduction se fait à la construction avec `i18n/en.json` (texte français exact → traduction anglaise). Un texte absent de la mémoire resterait en français sur le site : `python scripts/build.py` affiche combien il en manque, et `python scripts/i18n.py missing` les liste. Ajoute la traduction dans `i18n/en.json`, ou le texte dans la liste `__keep__` s'il doit rester identique (nom propre). L'ancienne adresse `/fr/` redirige vers l'accueil.

## Commandes locales

```bash
python scripts/update_data.py          # chiffres DefiLlama
python scripts/build.py                # construit dist/index.html (le site, en anglais)
python scripts/i18n.py missing         # textes français sans traduction anglaise
python scripts/news.py                 # annonces des comptes officiels (X_BEARER_TOKEN)
python scripts/check.py                # garde-fou
python scripts/posts.py generate       # prépare les posts du jour
DRY_RUN=true python scripts/posts.py publish
python tests/test_xapi.py              # vérifie la signature des requêtes X
python tests/test_i18n.py              # traduction : page anglaise complète
python tests/test_posts_en.py          # posts générés en anglais
python tests/test_accueil.py           # parcours de l'accueil construit dans un vrai navigateur (Playwright)
# test_radar.py, test_news.py, test_market.py et test_seo.py écrivent dans data/ ou config.json : lance-les sur une copie du dossier
```
