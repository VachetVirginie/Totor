# Les histoires : Hector & Braise, Quand le monde rêvait et Kama

Hector, chevalier humain du château de Clairétoile, part retrouver des objets et accompagne les enfants dans les petits défis du quotidien. Son ami dragon Braise participe à certaines quêtes. La bible éditoriale se trouve dans `docs/univers.md`.

Gemini écrit les futurs contes et les raconte avec **Charon**, la voix validée sur l'extrait. Le pilote a été rédigé pour présenter ce nouvel univers. Le projet utilise Gemini Developer API : aucun compte Cloud Text-to-Speech n'est nécessaire.

## Installation et premier lancement

```sh
sh scripts/setup-local.sh
```

Le script installe un Python 3.11 isolé et les dépendances dans `.venv-podcast`. L'encodeur ffmpeg est fourni par `imageio-ffmpeg`, sans installation Homebrew. Les anciens environnements et modèles locaux sont conservés, mais ne sont plus utilisés par le projet ni par les workflows.

Renseigner `.env`, qui reste exclu de Git et chargé automatiquement :

```dotenv
GEMINI_API_KEY=TA_CLE_PRIVEE
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TTS_MODEL=gemini-2.5-flash-preview-tts
GEMINI_VOICE=Charon
```

Une seule clé suffit pour le texte et la narration. Ne pas partager la clé dans le chat ou le code. Les variables déjà exportées dans l'environnement sont prioritaires sur `.env`.

```sh
.venv-podcast/bin/python scripts/generate.py --local
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

Ouvrir http://127.0.0.1:8000. Si le serveur tourne déjà, actualiser la page. Les fichiers d'épisode sont dans `episodes/ep_N.mp3`, `.txt` et `.json`. Le RSS local utilise une URL fictive, à ne pas soumettre à Spotify.

Le texte est sauvegardé dans `.drafts` avant l'appel vocal. En cas d'échec, la même commande reprend ce brouillon. Une narration réussie est mise en cache selon le texte, la voix, le modèle et la consigne : un nouvel essai d'encodage évite de refaire cet appel. Une réponse vocale interrompue n'est pas publiée. Le modèle lit le conte en une seule demande pour préserver la continuité d'interprétation. Prévoir plusieurs minutes de génération ; la durée finale varie selon le texte et l'intonation.

Pour reconstruire sans consommer d'API :

```sh
.venv-podcast/bin/python scripts/generate.py --local --build-only
```

`--voice-demo` génère un nouvel extrait avec Gemini et consomme le quota vocal ; `--demo` utilise un bip hors ligne. La page historique `site/comparaison.html`, si déjà créée, permet de réécouter la comparaison qui a conduit au choix de Charon.

## Gratuité et limites

Les modèles par défaut possèdent une offre gratuite, sous réserve d'éligibilité et de quotas disponibles. L'épuisement du quota peut bloquer la génération. Ce code n'active pas la facturation, ne change pas le niveau du compte et ne bascule pas automatiquement vers un autre modèle.

Une clé reliée à un projet payant peut être facturée selon les tarifs Google. Le code ne peut pas garantir le niveau de facturation à partir de la seule clé. Vérifier la colonne Billing Tier dans AI Studio et les tarifs avant de modifier le compte ou les modèles. Le niveau gratuit n'est pas une garantie de disponibilité permanente.

## Jingle original

Le jingle est un motif instrumental de dix secondes composé localement par `scripts/create_jingle.py` : sol, si, ré, mi, ré, si, la, sol ; timbre doux de boîte à musique et fond harmonique discret. Aucun morceau externe ni service de génération musicale n'est utilisé.

```sh
.venv-podcast/bin/python scripts/create_jingle.py
```

Le fichier `assets/jingle.mp3` est mélangé à volume réduit en introduction et en conclusion. Il n'est pas diffusé pendant toute la narration. Remplacer le fichier pour choisir une autre musique, en disposant des droits de diffusion nécessaires. S'il est absent, l'épisode est entouré de silence.

## Lancer l'action et publier

Dépôt : https://github.com/VachetVirginie/Totor

- Site : https://vachetvirginie.github.io/Totor/
- Flux RSS : https://vachetvirginie.github.io/Totor/feed.xml

Dans **Actions → Générer et publier le podcast → Run workflow** :

- Mode `generer` : avec la collection `both`, crée d’abord une quête d’Hector puis un mythe, chacun avec son audio, son texte, son titre, sa description et sa carte visuelle. Les deux collections ont leur propre jingle, leur propre couverture, leurs pages et leur flux. Choisir `hector` ou `mythes` pour une seule collection.
- Mode `publier` : republie les épisodes existants sans appel Gemini.

Un push sur `main` republie aussi les épisodes existants sans générer de nouveau conte. Le workflow **Republier les épisodes existants** est un raccourci manuel vers le même processus. Le site et les clés locales ne sont jamais ajoutés à Git : `site/` est reconstruit sur la machine temporaire de GitHub.

Configuration du dépôt :

- **Secret Actions** `GEMINI_API_KEY` : une seule clé, chiffrée avec la clé publique du dépôt. Aucun fichier ne doit contenir sa valeur.
- **Variable Actions** `PODCAST_EMAIL` : adresse de contact choisie par le propriétaire pour la vérification Spotify. Elle apparaît publiquement dans le RSS ; choisir une adresse dédiée si nécessaire.
- **Variables facultatives** `GEMINI_MODEL`, `GEMINI_TTS_MODEL`, `GEMINI_VOICE` : modèles et voix. Valeurs par défaut dans `.env.example`.
- **Variable Actions** `ENABLE_SCHEDULE=true` : active la génération automatique du **mercredi à 07:00 UTC**, soit 08:00 à Paris en hiver et 09:00 en été. La passer à `false` arrête les futures générations programmées.
- **Settings → Pages → Source : GitHub Actions**. Les règles de branche doivent autoriser le robot à écrire sur `main`.

Une exécution programmée écrit et publie sans relecture préalable. GitHub peut retarder une exécution et désactive la programmation d'un dépôt public après soixante jours sans activité. Le Mac peut rester éteint. Les machines standard GitHub Actions sont gratuites pour les dépôts publics ; les autres ressources restent soumises aux limites GitHub.

Un verrou commun empêche deux publications simultanées. Les épisodes terminés sont sauvegardés même si la génération du second échoue ; relancer la même exécution GitHub réutilise son identifiant et évite de recréer la première histoire. Les brouillons et les narrations réussies sont également réutilisés localement. Le flux conserve des URL audio stables et des identifiants d'épisode stables. La bible éditoriale est lue à chaque génération de texte ; Braise accompagne environ un épisode sur trois.

Le titre, la description et l'auteur publics sont centralisés dans **`podcast.json`**. La couverture est `assets/cover.jpg`. La référence maîtresse est `assets/hector-braise-reference.png`. Les caractéristiques visuelles des personnages et le prompt complet de couverture sont documentés dans `docs/personnages-prompt.md` et `docs/cover-prompt.txt`. Utiliser l'illustration existante comme référence pour les prochaines images : un prompt seul ne garantit pas une identité parfaitement identique.

## Trois émissions distinctes

- **Hector & Braise — Les quêtes du soir** : `podcast.json`, pages `hector-braise/`, épisodes du dépôt `episodes/`, flux historique inchangé `feed.xml`.
- **Quand le monde rêvait** : `mythes.json`, pages `mythes/`, épisodes du dépôt `mythes/`, flux `mythes/feed.xml`.
- **Kama — Les petites grandes aventures** : `kama.json`, pages `kama/`, épisodes du dépôt `kama/`, flux `kama/feed.xml`.
- Chaque récit a sa page `episode-N.html` au sein de sa collection.
- Le titre, la description et l'image de chaque épisode sont sauvegardés dans `ep_N.json`, le fichier de miniature référencé dans son champ `image`, et une fiche `ep_N.md` lisible sur GitHub.
- Les miniatures automatiques reprennent la couverture illustrée de chaque émission dans un fichier propre à chaque épisode, sans appel à une API d’image. Une illustration personnalisée (`image_kind: illustration`) est conservée et ne sera pas remplacée à la reconstruction. Le pilote de Māui possède sa propre illustration.

### Origine et choix des mythes

Le catalogue est lu depuis `VachetVirginie/petits-mythes`, fichier `histoires.json`, à une révision Git identifiée. Ses textes français sont conservés sans réécriture Gemini. Un mythe jamais narré est choisi en priorité ; lorsque tous ont été utilisés, le moins récemment narré revient. Les nouveaux récits du catalogue sont prioritaires lors des prochaines sélections.

Aucun lien de source n'est ajouté à la narration, à la page d'un mythe ou à sa description RSS. Seuls son identifiant de catalogue, sa tradition et la révision Git sont conservés dans les métadonnées techniques. Le dépôt d'origine n'est pas modifié.

La voix des mythes utilise Charon comme conteur de récits traditionnels ; elle n'incarne pas Hector. Le jingle propre aux mythes est `assets/jingle-mythes.mp3`, la couverture `assets/cover-mythes.jpg` et le prompt complet `docs/cover-mythes-prompt.txt`.

Pour le pilote demandé, sans lancer les deux collections :

```sh
.venv-podcast/bin/python scripts/generate.py --local --collection mythes
```

La génération des deux collections consomme deux synthèses vocales au lieu d'une ; les limites gratuites s'appliquent toujours et la facturation n'est pas activée par le code. Les erreurs serveur 500/502/503/504 sont réessayées au maximum trois fois, avec pauses de vingt puis quarante secondes. Un quota 429 n'entraîne pas de bascule vers une offre payante ni de boucle de requêtes.

## Relier Spotify une seule fois

Dans Spotify for Creators, ajouter une émission hébergée ailleurs avec le flux public ci-dessus, puis terminer la vérification envoyée à l'adresse choisie dans le RSS. Une connexion et cette vérification initiale sont nécessaires : un push GitHub ne crée pas de compte Spotify.

Chaque émission doit être ajoutée et vérifiée séparément dans Spotify : `https://vachetvirginie.github.io/Totor/feed.xml` pour Hector, `https://vachetvirginie.github.io/Totor/mythes/feed.xml` pour Quand le monde rêvait. Une fois chaque flux accepté, Spotify peut récupérer automatiquement ses nouveaux épisodes publiés. Le délai dépend de Spotify. Cette intégration utilise le RSS ; elle n'utilise ni mot de passe Spotify dans GitHub ni script qui téléverse chaque épisode à la main.

## Protection des données

`.env`, les environnements Python, les modèles téléchargés, les brouillons, les caches, les fichiers de clés et le site généré sont ignorés. `scripts/check_secrets.py` contrôle les fichiers suivis et les contenus de l'index avant publication : clés Google, jetons GitHub, clés AWS, clés privées et valeurs sensibles connues du fichier `.env` local. Le contrôle échoue sans imprimer la valeur détectée. C'est une vérification complémentaire, pas une preuve absolue d'absence de toute donnée sensible.

```sh
.venv-podcast/bin/python scripts/check_secrets.py --staged
```

Les tests et le scanner tournent aussi dans GitHub Actions. L'accès à la clé Gemini est limité à l'étape de génération. Le dépôt utilise une adresse d'auteur Git de type `users.noreply.github.com`.

## Tests et accessibilité

```sh
.venv-podcast/bin/python -m unittest discover -s tests -v
```

Les tests hors ligne vérifient les réponses PCM/WAV, les réponses interrompues, le cache évitant les appels répétés, le mixage MP3 avec jingle, les métadonnées RSS, l'ordre des épisodes et l'échappement HTML. Les tests SDK utilisent une fausse clé et un client simulé ; ils ne font aucun appel Google.

Chaque audio dispose d'une transcription intégrale, d'un lecteur sans démarrage automatique et d'un lien de téléchargement. Cette alternative répond au besoin couvert par le critère 4.1 du RGAA ; une conformité globale nécessite un audit clavier, lecteur d'écran et zoom. Vérifier à l'écoute la fidélité de la narration au texte et les prononciations avant diffusion.

## Sources officielles

- Gemini Flash TTS et offre gratuite : https://ai.google.dev/gemini-api/docs/models/gemini-2.5-flash-preview-tts
- Génération vocale : https://ai.google.dev/gemini-api/docs/speech-generation
- Sorties structurées : https://ai.google.dev/gemini-api/docs/structured-output
- Facturation : https://ai.google.dev/gemini-api/docs/billing
- Tarifs : https://ai.google.dev/gemini-api/docs/pricing
- Déclenchements GitHub : https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- Facturation GitHub : https://docs.github.com/en/actions/concepts/billing-and-usage
- GitHub Pages : https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages
- RGAA : https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/#4


## Kama — Les petites grandes aventures

Troisième émission indépendante pour les deux à cinq ans. Métadonnées dans `kama.json`, bible dans `docs/kama/univers.md`, référence visuelle dans `docs/kama/personnages-prompt.md` et `assets/kama-reference.png`. La famille reste en arrière-plan sans préciser sa composition. Aucun adulte sur les couvertures ou miniatures. Mia est un shiba roux et crème ; Hijo est entièrement noir. Le style validé est le crayon libre et la gouache mate sur papier crème, d’après la référence fournie par l’utilisatrice.

Le générateur `scripts/kama.py` écrit des textes de 210 à 240 mots. La narration utilise Puck par défaut, réglable séparément avec `GEMINI_KAMA_VOICE`. Les voix des émissions existantes sont conservées. La synthèse reprend les consignes de narration jeunesse avec davantage de malice et un public plus jeune. Un épisode dépassant 150 secondes est refusé pour révision, jamais tronqué.

Le jingle original `assets/jingle-kama.mp3` est instrumental : motif de cinq secondes au timbre de xylophone et de cordes pincées synthétisées. Il ne contient pas encore le refrain chanté proposé. Aucun bruitage de voix ou d’animaux n’est ajouté en dehors du texte. La signature « Kama, Kama, qu’est-ce que tu inventes encore là ? — Bah… une idée ! » reste une piste pour une version chantée future, qui devra être écoutée et validée. Le montage actuel utilise cinq secondes d’introduction, la narration intégrale, deux secondes de silence et trois secondes de sortie.

Pages publiques : `https://vachetvirginie.github.io/Totor/kama/` ; flux RSS : `https://vachetvirginie.github.io/Totor/kama/feed.xml`. Les deux pilotes possèdent un MP3, un texte, une description, une illustration distincte et une fiche Markdown. Les illustrations ont été créées avec l’outil d’image intégré, puis les prompts finaux conservés dans `docs/kama/`. Les prochains épisodes automatiques utilisent une copie de la couverture comme image provisoire ; leurs illustrations originales se préparent ici et se remplacent dans les métadonnées avec `image_kind: illustration`.

Dans Actions, choisir `kama` pour une aventure de Kama ou `all` pour les trois émissions. `both` garde son sens historique : Hector puis les mythes. La programmation actuelle continue d’utiliser `both` ; Kama se lance manuellement pendant l’écoute des pilotes. Le mode `publier` et les pushes ne génèrent aucun nouvel audio. Pour une génération locale :

```sh
.venv-podcast/bin/python scripts/generate.py --local --collection kama
```

L’ajout à Spotify nécessite une troisième émission et la vérification initiale de ce nouveau flux. Les textes intégralement transcrits restent accessibles depuis chaque page ; le lecteur ne démarre pas automatiquement. Référence : [RGAA, médias temporels](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/#4), [synthèse vocale Gemini](https://ai.google.dev/gemini-api/docs/speech-generation).


## Bibliothèque et espace Spotify

La bibliothèque permet de rechercher un titre, de filtrer par émission et d’ouvrir un lecteur avec transcription, réglage de taille du texte et mode nuit. Les contrôles natifs audio n’ont pas de lecture automatique ; lorsqu’un lecteur démarre, les autres se mettent en pause. Le contenu et les liens de téléchargement fonctionnent sans JavaScript.

L’espace `spotify/` regroupe les trois flux RSS, les métadonnées des émissions et les éléments de chaque épisode. Les boutons de copie utilisent le presse-papiers ; si son accès est refusé, le champ est sélectionné et une instruction de copie est annoncée. Chaque épisode dispose d’une archive ZIP contenant audio, miniature si disponible, titre, description et texte intégral. Les archives sont reconstruites dans `site/` et ne sont pas versionnées. Aucun identifiant ou accès au compte Spotify n’est nécessaire pour ces exports.

Le HTML des pages est centralisé dans `scripts/site_ui.py`, les styles et interactions progressives dans `web/site.css` et `web/site.js`. Le générateur RSS conserve les URL et les GUID existants. Les champs sont échappés avant insertion HTML et les ZIP ne contiennent que les fichiers éditoriaux prévus.

Mesures d’accessibilité : titres hiérarchisés, labels visibles, annonces de copie et de résultats, navigation clavier et focus visible, transcription intégrale, absence d’autoplay, mise en page responsive et respect de la réduction des animations. Ces mesures ne constituent pas un audit complet RGAA. Références officielles : [RGAA](https://accessibilite.numerique.gouv.fr/methode/criteres-et-tests/), [W3C : labels de formulaires](https://www.w3.org/WAI/tutorials/forms/labels/), [W3C : transcription audio](https://www.w3.org/WAI/media/av/transcripts/).
