# Médias du podcast

- `jingle.mp3` : motif original composé localement. Source reproductible : `scripts/create_jingle.py`. Instrumental, dix secondes, utilisé à volume réduit en introduction et en conclusion.
- `cover.jpg` : couverture illustrée de diffusion, export JPEG RGB 1600 × 1600, pour le site et le flux RSS.
- `hector-braise-reference.png` : illustration maîtresse originale produite avec ImageGen. À joindre comme référence d'identité pour chaque nouvelle image des personnages. Prompt exact dans `docs/cover-prompt.txt`, invariants dans `docs/personnages-prompt.md`.

- `cover-mythes.jpg` : couverture distincte de Quand le monde rêvait, JPEG RGB 1600 × 1600. Illustration maîtresse : `mythes-reference.png`, prompt dans `docs/cover-mythes-prompt.txt`.
- `jingle-mythes.mp3` : motif original distinct en ré, fa, la, do, la, sol, fa, ré. Création locale : `scripts/create_jingle.py --collection mythes`.
- Chaque épisode possède un fichier de miniature dans son dossier de collection : couverture illustrée de son émission ou illustration personnalisée conservée. Le titre et la description restent propres à chaque épisode.
