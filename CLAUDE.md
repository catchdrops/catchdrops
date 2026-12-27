# catchdrops : mémoire du projet pour Claude

Lis ce fichier en premier. Il résume ce qui a été construit et décidé avec le propriétaire, pour reprendre le travail dans n'importe quelle session. Détails techniques : `docs/SETUP.md`. Veille quotidienne : `AGENT.md`, mais c'est la consigne de la tâche planifiée qui fait foi (elle publie directement sur `main`, sans pull request).

Le dépôt est **public** : n'écris jamais ici de secret, de mot de passe ni d'information privée.

## Reprise sur un autre compte Claude

Le propriétaire a transféré le projet sur un autre compte Claude en décembre 2026. **La reprise est faite (18 décembre 2026)** : GitHub est relié au nouveau compte, la veille y a été recréée, le plan de lancement est un doc Claude et l'aperçu privé a été republié. Ne recrée pas la veille : vérifie plutôt la liste des tâches planifiées. Reste au propriétaire : supprimer l'ancienne veille sur l'ancien compte, et se reconnecter à Brevo dans le navigateur intégré le jour où il le faut. Pour mémoire, les étapes de la reprise :

1. **Accès au dépôt** : il faut pouvoir pousser sur catchdrops/catchdrops. Le dépôt appartient au compte GitHub « catchdrops » : le plus simple est que ce compte Claude soit connecté à ce compte GitHub. Sinon, le propriétaire ajoute l'autre compte GitHub en collaborateur, avec droits d'écriture.
2. **Veille quotidienne** : recrée la tâche planifiée avec la consigne de `docs/veille-quotidienne.md` (même nom, même horaire). Ensuite, rappelle-lui de supprimer l'ancienne tâche sur l'ancien compte, sinon deux veilles publient chaque matin.
3. **Plan de lancement** : il a un export Word, « Plan de lancement catchdrops.docx ». S'il le dépose, importe-le en doc Claude pour qu'il le retrouve dans ses artifacts.
4. **Aperçu privé du site** : régénère-le si besoin avec `python scripts/build.py --preview`, puis publie-le en artifact.
5. **Navigateur intégré** : ses connexions (Brevo…) sont peut-être à refaire sur ce compte. Il se connecte lui-même.

Tout le reste ne dépend pas de Claude et continue de tourner : le site, les robots GitHub, les secrets GitHub, Brevo, Umami, OVH, Search Console.

## Le projet

- catchdrops.xyz : radar d'airdrops crypto, publié en anglais sur GitHub Pages. Il contient des programmes de points notés de S à C, des échéances, des testnets, un annuaire et un portefeuille de points.
- Compte X : @catchdrops. E-mail : contact@catchdrops.xyz.
- Le propriétaire est francophone : réponds-lui en français, en le tutoyant. Il préfère que tu fasses les choses à sa place quand c'est possible, avec des explications simples.

## Règles du propriétaire (non négociables)

- **Secrets** : jamais de clé API, de token ou de mot de passe dans le chat, le code ou un commit. Il les ajoute lui-même dans les secrets GitHub.
- **Connexions** : ne te connecte jamais à sa place. Dans le navigateur intégré, il se connecte lui-même, par la carte de connexion sécurisée quand elle existe. Ses sessions (Brevo…) y restent ouvertes d'une session Claude à l'autre.
- **Arnaques** : « il y a des scammers ». Vérifie chaque lien, compte X, date ou montant sur la source officielle : site, documentation, blog, ou compte X lié depuis le site. Les agrégateurs servent seulement à repérer. N'invente jamais un lien ou un compte.
- **Parrainage** : uniquement ses liens (`data/refs.json`), toujours signalés comme tels. Ne les modifie qu'avec un lien qu'il te donne. Le domaine du lien doit correspondre à un domaine officiel du projet.
- **Wallets** : ne demande jamais de signature de wallet, nulle part.
- **Gratuit** : les infos de sécurité restent gratuites, jamais réservées à l'offre Pro.
- **Newsletter** : consentement explicite (case non cochée) et double opt-in.
- **Anti-bot** : ne contourne jamais un contrôle anti-bot (Cloudflare, captcha). Arrête-toi et préviens-le.
- **Suppressions** : suppression définitive seulement s'il la demande explicitement.
- **Design** : rien qui ressemble à une Pokéball ou à l'univers Nintendo.
- **Pas de conseil** juridique ni financier : rappelle-le quand c'est pertinent.

## Architecture

- **Sources** : le site part de `site/template.html` (textes en français, traduits au build). Les données sont dans `data/*.json` (en français). La traduction anglaise est dans `i18n/en.json`.
- **Build** : `python scripts/build.py` génère `dist/` :
  - l'accueil ;
  - une page par fiche, avec son image d'aperçu ;
  - les pages thématiques (airdrops, claim, calendar, testnets, no-token-protocols, et une page par catégorie dès 3 fiches) ;
  - `privacy/`, `newsletter/` ;
  - `sitemap.xml`, `robots.txt`, `llms.txt` ;
  - deux pages de fond, `methodology/` (méthode de notation et de vérification) et `past-airdrops/` (airdrops passés comparés) ;
  - `guides/` (sommaire), les articles `how-to-farm-airdrops/` et `fake-airdrop-claims/`, et le comparatif ajouté à `perp-dex-airdrops/` : textes en anglais dans `scripts/articles.py` ;
  - `airdrop-checker/` : vérificateur de récompenses non réclamées, gratuit et en lecture seule (`scripts/checker.py` et `site/checker.js`) ;
  - `404.html` (adresses absolues, jamais référencée) et `fonts/` (polices servies par le site).
- **Scripts** :
  - `update_data.py` : DefiLlama, logos manquants, cours CoinGecko vers `data/market.json` ;
  - `seo.py` : pages, aperçus, sitemap, titres ;
  - `newsletter.py` : lettre hebdo vers `build/newsletter-email.html` ;
  - `alerts.py` : alertes Telegram ;
  - `indexnow.py` ;
  - `posts.py` et `xapi.py` : posts X ;
  - `radar.py`, `news.py` ;
  - `check.py` : garde-fou ;
  - `i18n.py` ;
  - `fonts.py` : polices Geist, Geist Mono et Silkscreen servies par le site (`site/fonts/`, licence OFL).
- **Robots GitHub Actions** :
  - `site.yml` tourne toutes les heures, et à chaque push sur `data/`, `site/`, `scripts/`, `i18n/`, `assets/` ou `config.json`. Étapes : données, build, contrôle, IndexNow, alertes, déploiement.
  - `posts.yml` : 4 créneaux par jour. Il tourne à blanc tant que la variable `DRY_RUN` n'est pas `false`.
  - `radar.yml` et `news.yml` : seulement si les variables `RADAR` / `NEWS` valent `true`.
  - `approve.yml` : validation des posts par `/publier` dans une issue.
- **Score** :
  - 5 notes `sub` : certitude du token, générosité, valeur, délai, coût et risque.
  - Poids : 3, 2, 2, 1,5 et 1,5.
  - Plafond à 30 si l'équipe dit qu'il n'y aura pas de token.
  - Tiers : S à partir de 80, A à partir de 65, B à partir de 50, C en dessous.
- **Anneaux** (`ring`) :
  - 0 : action ou claim ;
  - 1 : paiement attendu ;
  - 2 : token confirmé sans date ;
  - 3 : points sans token ;
  - 4 : spéculatif.

## Pièges connus

- **Pousser** : fais toujours `git pull --rebase` avant `git push`, car le robot commite toutes les heures.
- **Tests** : `test_radar`, `test_news`, `test_market` et `test_seo` écrivent dans `data/` ou `config.json`. Lance-les sur une copie (`cp -r . /tmp/kitcopy`). `test_accueil` parcourt l'accueil construit dans un vrai navigateur (Playwright) : lance-le après chaque changement de `site/template.html`.
- **Vues de l'accueil** : l'annuaire, « mon espace » et le guide sont construits à leur première ouverture (`VBUILD`, `buildView`, appelés par `showPage`). Un rendu d'une vue pas encore ouverte ne fait rien : ne compte pas sur son contenu au démarrage.
- **Claims** : `claim: 1` avec `ring: 0` = claim ouvert, action à faire. `claim: 1` avec un autre anneau = récompense annoncée, claim pas encore ouvert (« Soon », jamais « Action needed »). Règles partagées dans `common.py` : `is_claim`, `claim_open`, `is_over`.
- **Programmes terminés** : `is_over` lit le statut et la première phrase des points (« terminé », « fermeture », « démenti »…). Ils sortent de « à la une », de la lettre et de l'airdrop du jour, et ont leur filtre dans le guide.
- **Traduction** :
  - Chaque nouveau texte français doit avoir sa traduction dans `i18n/en.json` : indentation 1, `ensure_ascii=False`, retour à la ligne final conservé.
  - Les noms propres vont dans `__keep__`.
  - `build.py` doit afficher « 0 texte(s) sans traduction anglaise ».
  - Le contrôle ne repère pas les textes sans deux mots consécutifs (« il y a {0} min », « 0 € ») : ajoute-les à la main. Dans les textes HTML, garde `&nbsp;` tel quel.
- **CSS en Python** : dans une chaîne Python formatée avec `%`, un `%` de CSS s'écrit `%%`. Un build a déjà cassé à cause de ça.
- **YAML** : un nom d'étape qui contient « : » doit être entre guillemets.
- **Logos des nouvelles fiches** : ils sont récupérés par l'exécution horaire du robot, pas au push. Pour les avoir tout de suite : `gh api -X POST repos/catchdrops/catchdrops/actions/workflows/site.yml/dispatches -f ref=main`. GraphQL n'est pas disponible depuis Claude, donc passe par `gh api` en REST.
- **Réseau** : le réseau de la session bloque catchdrops.xyz, cloud.umami.is et sibforms.com. Pour vérifier le site en ligne, utilise le navigateur intégré.
- **Aperçu local** : `(cd dist && python3 -m http.server 8765)`. La version d'aperçu, avec l'offre Pro visible et les logos intégrés, se génère avec `python scripts/build.py --preview`.
- **Commits** : messages en français, terminés par les lignes d'attribution que ta session indique.
- **Polices** : elles sont servies par le site. Ne remets pas de lien vers Google Fonts : sa feuille de style bloquait l'affichage de chaque page (environ 0,8 s sur mobile).
- **Titres des pages** : `seo.fit_title` les garde sous 60 caractères (Google coupe au-delà). Quand le statut d'une fiche dit que le farming est fini (« terminé », « fermeture », « démenti », « pas de saison »…), le titre annonce « What's Next » au lieu de « How to Farm ».
- **Articles** (`scripts/articles.py`) : chaque fait vient d'une source citée en bas de page. Les chiffres qui bougent sont lus dans `data/`, jamais écrits en dur. Si tu changes le texte d'un article, mets à jour sa date `updated`. Pour en ajouter un : `ARTICLES`, `BODY`, puis `seo.EXTRA` et `seo.RESERVED` (un test vérifie qu'ils concordent). Peu d'articles, mais utiles : Google pénalise les pages produites en série.
- **Dates du sitemap** : `data/indexnow.json` garde, pour chaque adresse, son empreinte et la date du dernier vrai changement. `lastmod` vient de là : ne remets pas la date du jour partout, Google ignore les dates fausses.
- **Vérificateur de récompenses** (`airdrop-checker/`) : le navigateur du visiteur interroge directement Merkl, l'indexeur de Sablier, Hyperliquid, des nœuds publics et DefiLlama (prix). Pas de clé, pas de serveur, jamais de signature.
  - Merkl impose son logo officiel, le libellé et la couleur du bouton (developers.merkl.xyz/resources/attribution) : ne les adapte pas au style du site.
  - Les tokens sans prix vérifié restent masqués (spam), les textes reçus sont échappés, et une clé privée ou une phrase secrète collée par erreur n'est jamais envoyée.
  - Aucun outil ne voit tous les airdrops : ne promets jamais le contraire. Après un changement, lance `tests/test_checker.py`.
- **Icône du site** : le dessin vient du SVG de `site/template.html` ; `seo.icon_files` en tire `favicon.ico`, `icon-192.png` et `apple-touch-icon.png`. Ne remets ni icône `data:` ni SVG sur le site public : Google ne les affiche pas dans ses résultats.
- **Search Console** : sur un site jeune, « Impossible de récupérer le sitemap » sans date de lecture veut dire que Google ne l'a pas encore lu, pas que le fichier est faux (le test en direct passe). Ce qui aide : demander l'indexation page par page (« Inspection de l'URL », une dizaine par jour) et obtenir des liens depuis d'autres sites.
- **Performance de l'accueil** : les cartes et les sections du bas sont rendues à la demande (`content-visibility`). Mesuré le 18 décembre 2026 : découper le démarrage en petites tâches ou retarder l'animation du haut de page faisait baisser le score Lighthouse ; ne pas réessayer sans mesurer. Ce qui marche (24 décembre 2026) : faire moins de travail.
  - Formats de nombres et de dates gardés en mémoire (`numF`, `dateF`) : ne rappelle pas `toLocaleString` ni `toLocaleDateString` dans un rendu.
  - Aucune lecture de taille (`offsetHeight`, `scrollWidth`…) pendant le démarrage : passe par un `ResizeObserver` ou `requestAnimationFrame`.
  - Animation du haut : tuiles dessinées une fois dans une planche puis recopiées, 30 images par seconde, reflet du titre avancé par la même boucle ; animations en pause hors de l'écran (`initPause`).

## Services et comptes (aucun secret ici)

| Service | État |
|---|---|
| GitHub Pages + Actions | Dépôt public, donc gratuit. |
| Domaine catchdrops.xyz (OVH) | Renouvellement d'environ 16 € par an. |
| Google Search Console | Propriété vérifiée (balise meta dans `config.json`). Sitemap envoyé, puis renvoyé le 24 décembre 2026. |
| Bing Webmaster Tools | À faire (import depuis Search Console). |
| IndexNow | Actif. Clé publique dans `config.json`. |
| Umami Cloud (offre gratuite Hobby) | Actif. L'identifiant du site est dans `config.json`. Événements suivis : ref-click, out-click, share-x, link-copy, fiche-open, csv-export, newsletter-signup, claim-check (jamais l'adresse vérifiée). |
| Brevo (offre gratuite, 300 e-mails par jour) | Liste « Newsletter catchdrops » (id 2) et formulaire dont l'URL est dans `config.json`. Double opt-in avec le modèle n°3, en anglais. Après confirmation, l'abonné revient sur `/?subscribed=1`. Le domaine n'est pas encore authentifié : DKIM et DMARC restent à ajouter chez OVH. |
| CoinGecko | API gratuite. Le secret `COINGECKO_API_KEY` est optionnel. |
| Tâche planifiée Claude | « Veille catchdrops : mise à jour des fiches », tous les jours à 7 h 47 (heure de Paris). Consigne exacte : `docs/veille-quotidienne.md`. |
| Plan de lancement | Doc Claude « Plan de lancement catchdrops », créé sur l'ancien compte et exporté en Word pour le transfert. Il existe aussi un aperçu privé du site (build `--preview`). |

**Secrets GitHub attendus** (il les ajoute lui-même) :
- `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_SECRET` et `X_BEARER_TOKEN` : posts, radar et annonces.
- `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID` : alertes.
- `COINGECKO_API_KEY` : optionnel.
- Une clé API Brevo sera nécessaire pour l'envoi automatique de la newsletter. Cette étape n'est pas encore écrite.

## État au 17 décembre 2026

**Fait** :
- site en anglais et 37 fiches notées ;
- une page par fiche et des pages thématiques (référencement) ;
- cours des tokens et portefeuille de points ;
- mesure d'audience, Search Console et IndexNow ;
- newsletter Brevo et générateur de la lettre hebdomadaire ;
- page confidentialité ;
- alertes Telegram prêtes ;
- accueil allégé ;
- plan de lancement ;
- offre unique « Gratuit ou Pro » : la page Pro est cachée et son prix reste à définir ;
- le 18 décembre : pages Méthode et Airdrops passés, page 404, polices servies par le site, titres raccourcis, contrastes du calendrier de l'accueil ;
- le 24 décembre : accueil bien plus rapide au démarrage, guides détaillés ajoutés aux pages des fiches, claims annoncés séparés des claims ouverts, formulaire de la lettre et recherche de l'annuaire réparés sur mobile, enregistrement du robot qui ne bloque plus la publication en cas de conflit.

**À faire** (en attente du propriétaire) :
1. Nom de l'éditeur pour la page confidentialité, à mettre dans `config.json`, champ `legal.publisher`.
2. Bot Telegram (créé avec @BotFather) et secrets `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID`.
3. X : compte développeur, crédits, clés en secrets, puis `DRY_RUN` à `false`. Ajouter `RADAR` et `NEWS` s'il veut ces robots.
4. Brevo :
   - DKIM et DMARC chez OVH : il se connecte, tu fais la configuration dans le navigateur intégré ;
   - ensuite, avec la clé API, écrire l'envoi automatique du lundi.
5. Liens de parrainage manquants : TxFlow, Ekiden, 42.space… (plus la peine pour Perpl, qui ferme).
6. Bing Webmaster Tools.
7. Offre Pro : prix, paiement et lancement. Décision du propriétaire (décembre 2026) : le vérificateur de récompenses est publié gratuitement, la partie payante viendra plus tard. Piste proposée : vérification d'une adresse gratuite, surveillance de plusieurs adresses avec alertes dans l'offre Pro (il faut un petit serveur, un paiement et un statut pour facturer).
8. Dérouler le plan de lancement.
9. Piste pour l'accueil : sur mobile, la page est très longue (39 cartes l'une sous l'autre). N'en montrer qu'une douzaine avec un bouton « Tout afficher », si le propriétaire est d'accord.

Candidats repérés mais pas ajoutés, faute de source officielle : Opinion (saison 2), Space, Limitless. EVEDEX attend aussi : evedex.com annonce 6 % d'airdrop rétroactif « based on badges and activity » et un TGE 6 à 18 mois après le mainnet, mais son aide ne relie pas l'XP à l'airdrop et la date du mainnet reste à trouver. Dexari a été ajouté le 19 décembre 2026, Jumper le 21 et USD.AI le 27.

## Budget (prix vérifiés en décembre 2026)

- Aujourd'hui : environ 0 € par mois, plus le domaine.
- Si les robots X sont activés :
  - posts : environ 2 $ par mois avec `"link": "bio"`, environ 24 $ par mois avec un lien dans chaque post (4 par jour) ;
  - radar : 15 à 40 $ par mois ;
  - annonces officielles : 13 à 26 $ par mois.
- Au-delà d'environ 300 abonnés : Brevo Starter, 9 $ par mois.
- Au-delà de 100 000 événements par mois : Umami Pro, 20 $ par mois.
