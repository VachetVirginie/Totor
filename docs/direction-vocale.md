# Direction vocale des deux émissions

Intention retenue : une interprétation de livre audio jeunesse, vivante et à hauteur d’enfant, inspirée de la démarche éditoriale de Quelle Histoire. Il s’agit d’une direction originale ; aucune voix de comédien n’est reproduite. La présentation de l’application a été consultée, sans analyse acoustique d’un extrait.

Conserver la voix Gemini Charon appréciée lors des essais. Donner à chaque phrase une intention claire, une articulation souple et une adresse complice. Différencier légèrement les dialogues par l’intonation, sans forcer une voix d’enfant. Le rythme suit l’action, les découvertes et les émotions ; les pauses suivent le sens. Éviter la monotonie, les respirations systématiques, le chuchotement et le surjeu.

Pour **Hector & Braise**, garder la proximité d’un adulte de confiance : accueil tendre, quête plus animée, dénouement et fin progressivement apaisés.

Pour **Quand le monde rêvait**, privilégier la curiosité et l’émerveillement : un suspense léger, des personnages expressifs, une résolution lumineuse. Le récit du catalogue reste intégral et inchangé.

Ces consignes sont centralisées dans `scripts/audio.py`, fonction `narration_prompt`, et utilisées par la génération locale et GitHub Actions. Le cache dépend du prompt complet : une nouvelle génération utilise donc la nouvelle direction. Les MP3 déjà publiés ne sont pas remplacés automatiquement. Le rendu reste à valider à l’écoute ; modifier un prompt ne garantit pas une interprétation précise.

Extrait de la direction transmise :

```text
Donne une intention à chaque phrase : curiosité, hésitation, petite surprise, soulagement ou joie selon son sens.
Fais vivre les dialogues par de légères variations d’intonation et d’attitude, en gardant la même voix de conteur.
Adopte un débit posé mais fluide. Varie légèrement le rythme : un peu d’élan dans l’action, de l’espace pour l’émotion.
```

Références : [Présentation officielle Quelle Histoire](https://www.quellehistoire.com/application-audio/) ; [génération vocale Gemini](https://ai.google.dev/gemini-api/docs/speech-generation).

## Transition de fin

La narration est conservée intégralement, sans fondu ni chevauchement musical sur ses derniers mots. Une pause de deux secondes sépare la dernière phrase du jingle de sortie. Avec les jingles habituels, cela ajoute quatre secondes au montage précédent : suppression de deux secondes de chevauchement et ajout de deux secondes de pause. Cette règle vaut pour les deux émissions lors des prochaines générations.

## Kama

La troisième émission possède sa direction propre, dans le même module : voix Puck configurable séparément, conteur adulte à la troisième personne pour les deux à cinq ans, humour tendre et malice. Le rituel de fin reste joyeux, sans imposer le coucher. Son jingle dure cinq secondes et la sortie trois secondes, après la pause de deux secondes.
