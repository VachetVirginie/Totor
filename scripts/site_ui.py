"""Bibliothèque, lecture et exports Spotify, sans dépendance de navigateur."""
from email.utils import parsedate_to_datetime
import hashlib
from html import escape as esc
from pathlib import Path
import zipfile

WEB = Path(__file__).resolve().parents[1] / 'web'
NAMES = {'hector': 'Hector & Braise', 'mythes': 'Quand le monde rêvait', 'kama': 'Kama'}
AGES = {'hector': '4–8 ans', 'mythes': 'Dès 4 ans', 'kama': '2–5 ans'}


def layout(title, body, prefix='', current=None):
    version = hashlib.sha256(b''.join((WEB / name).read_bytes() for name in ('site.css', 'site.js'))).hexdigest()[:10]
    links = [('index.html', 'La bibliothèque', 'home'), ('hector-braise/index.html', 'Hector & Braise', 'hector'), ('mythes/index.html', 'Les mythes', 'mythes'), ('kama/index.html', 'Kama', 'kama'), ('spotify/index.html', 'Pour Spotify', 'spotify')]
    nav = ''.join(f'<a href="{prefix}{path}"' + (' aria-current="page"' if current == key else '') + (' class="studio-link"' if key == 'spotify' else '') + f'>{label}</a>' for path, label, key in links)
    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#faf6ef"><title>{esc(title)} · Les petites histoires</title><link rel="stylesheet" href="{prefix}assets/site.css?v={version}"><script src="{prefix}assets/site.js?v={version}" defer></script></head>
<body><a class="skip" href="#contenu">Aller au contenu</a><header class="site-header"><div class="header-inner"><a class="brand" href="{prefix}index.html"><span aria-hidden="true">✳</span>Les petites histoires</a><nav class="main-nav" aria-label="Navigation principale">{nav}</nav></div></header><main id="contenu" tabindex="-1">{body}</main><div id="copy-status" class="toast" role="status" aria-live="polite" aria-atomic="true"></div><footer class="site-footer"><p>Un peu d’aventure, beaucoup d’imagination.</p><p>Voix créées avec des outils d’intelligence artificielle. Chaque histoire est disponible en texte et en audio.</p><a href="{prefix}spotify/index.html">Retrouver les éléments pour Spotify</a></footer></body></html>'''


def cover_path(root, series):
    path = root / series['cover']
    version = hashlib.sha256(path.read_bytes()).hexdigest()[:10] if path.exists() else 'missing'
    return f"{series['cover']}?v={version}"


def duration_label(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f'{minutes} min {seconds:02d}'


def audio_html(episode, audio_url, preload="none"):
    return f'''<div class="player"><audio controls preload="{preload}" src="{esc(audio_url)}" aria-label="Écouter : {esc(episode['titre'])}"><a href="{esc(audio_url)}">Télécharger l’audio</a></audio></div>'''


def art(episode, series, prefix, size=400):
    path = f'{series["audio"]}/{episode["image"]}' if episode.get('image') else series['cover']
    return f'<img src="{prefix}{esc(path)}" width="{size}" height="{size}" alt="" loading="lazy">'


def paragraphs(text):
    return ''.join(f'<p>{esc(p)}</p>' for p in text.split('\n') if p.strip())


def episode_card(episode, series, key, prefix='', heading=3, inline_audio=False):
    page = f'{prefix}{series["page"]}/episode-{episode["number"]}.html'
    description = episode.get('description', '')
    search = f'{episode["titre"]} {description} {NAMES[key]}'
    body = f'''<article class="story-card" id="episode-{key}-{episode['number']}" lang="{esc(episode['language'])}" data-story data-collection="{key}" data-search="{esc(search)}"><a class="art-link" href="{page}" tabindex="-1" aria-hidden="true">{art(episode, series, prefix)}</a><div class="card-body"><p class="meta">{NAMES[key]} · Épisode {episode['number']} · {duration_label(episode['duration'])}</p><h{heading}><a href="{page}">{esc(episode['titre'])}</a></h{heading}><p class="episode-description">{esc(description)}</p><div class="card-actions"><a class="button-secondary" href="{page}">Écouter et lire<span class="visually-hidden"> : {esc(episode['titre'])}</span></a></div>'''
    if inline_audio:
        body += audio_html(episode, f'{prefix}{series["audio"]}/{episode["audio"]}')
        body += f'<details><summary>Lire la transcription<span class="visually-hidden"> : {esc(episode["titre"])}</span></summary>{paragraphs(episode["texte"])}</details>'
    return body + '</div></article>'


def filters(series, include_collection=True):
    options = '<option value="">Toutes les émissions</option>' + ''.join(f'<option value="{key}">{esc(NAMES[key])}</option>' for key in series)
    collection = f'<div class="control"><label for="collection-filter">Émission</label><select id="collection-filter">{options}</select></div>' if include_collection else ''
    return f'''<div class="library-tools" data-filters hidden><div class="control"><label for="story-search">Rechercher une histoire</label><input id="story-search" type="search" placeholder="Un titre, un personnage, une aventure…" autocomplete="off"></div>{collection}</div><p class="result-count" data-count role="status" aria-live="polite"></p>'''


def library(cards, series, include_collection=True):
    return f'''<section data-library aria-label="Les histoires">{filters(series, include_collection)}<div class="grid">{''.join(cards)}</div><p class="no-results" data-empty hidden>Aucune histoire trouvée. Essayez un autre mot ou une autre émission.</p></section>'''


def reader_body(episode, series, key, older=None, newer=None):
    n = episode['number']
    audio = f'../{series["audio"]}/{episode["audio"]}'
    tradition = f'<p class="meta">Tradition {esc(episode["tradition"])}.</p>' if episode.get('tradition') else ''
    previous = f'<a class="button-secondary" href="episode-{older["number"]}.html">← {esc(older["titre"])}</a>' if older else ''
    following = f'<a class="button-secondary" href="episode-{newer["number"]}.html">{esc(newer["titre"])} →</a>' if newer else ''
    return f'''<nav class="breadcrumbs" aria-label="Fil d’Ariane"><a href="../index.html">Bibliothèque</a> / <a href="index.html">{esc(NAMES[key])}</a> / Épisode {n}</nav><article lang="{esc(episode['language'])}"><div class="reader-hero">{art(episode, series, '../', 600)}<div><p class="eyebrow">{esc(NAMES[key])} · {AGES[key]}</p><h1>{esc(episode['titre'])}</h1><p class="meta">Épisode {n} · {duration_label(episode['duration'])}</p><p>{esc(episode.get('description', ''))}</p>{tradition}{audio_html(episode, audio, "metadata")}<div class="actions"><a href="#transcription">Lire l’histoire</a><a href="{audio}" download>Télécharger l’audio</a><a href="../spotify/index.html#{key}-episode-{n}">Éléments pour Spotify</a></div></div></div><section class="reading-sheet" aria-labelledby="transcription"><div class="section-head"><h2 id="transcription">L’histoire à lire</h2><div class="reader-tools" data-reader-tools hidden role="group" aria-label="Confort de lecture"><button type="button" data-font="smaller" aria-label="Réduire la taille du texte">A−</button><button type="button" data-font="larger" aria-label="Agrandir la taille du texte">A+</button><button type="button" data-night-toggle aria-pressed="false">Lecture de nuit</button></div></div><p class="visually-hidden">Transcription intégrale de l’épisode.</p><div class="transcript">{paragraphs(episode['texte'])}</div></section></article><nav class="episode-nav" aria-label="Histoires de cette émission">{previous}<a href="index.html">Toutes les histoires</a>{following}</nav>'''


def collection_body(root, series, key, episodes):
    cover = f'<img src="../{cover_path(root, series)}" width="240" height="240" alt="">' if (root / series['cover']).exists() else ''
    cards = [episode_card(ep, series, key, '../', heading=2, inline_audio=True) for ep in episodes]
    return f'''<div class="collection-hero">{cover}<div><p class="eyebrow">Une collection à découvrir · {AGES[key]}</p><h1>{esc(series['meta']['title'])}</h1><p>{esc(series['meta']['description'])}</p><div class="actions"><span class="pill">{len(episodes)} histoire{'s' if len(episodes) != 1 else ''}</span><a href="../{series['feed']}">Flux RSS</a><a href="../spotify/index.html#{key}">Pour Spotify</a></div></div></div>{library(cards, {key:series}, False) if cards else '<p>La première aventure arrive bientôt.</p>'}'''


def home_body(root, series, all_episodes):
    covers = ''.join(f'<a href="{s["page"]}/index.html" aria-label="Découvrir {esc(NAMES[key])}"><img src="{cover_path(root, s)}" width="300" height="300" alt=""></a>' for key, s in series.items() if (root / s['cover']).exists())
    shows = []
    for key, s in series.items():
        image = f'<img src="{cover_path(root, s)}" width="400" height="400" alt="" loading="lazy">' if (root / s['cover']).exists() else ''
        shows.append(f'''<article class="show-card">{image}<div class="card-body"><span class="pill">{AGES[key]}</span><h3><a href="{s['page']}/index.html">{esc(s['meta']['title'])}</a></h3><p>{esc(s['intro'])}</p><a href="{s['page']}/index.html">Découvrir les histoires →</a></div></article>''')
    ordered = sorted(((key, ep) for key, episodes in all_episodes.items() for ep in episodes), key=lambda pair: parsedate_to_datetime(pair[1]['pub_date']), reverse=True)
    cards = [episode_card(ep, series[key], key) for key, ep in ordered]
    return f'''<section class="hero"><div><p class="eyebrow">À écouter, à lire, à partager</p><h1>Petites histoires,<br><em>grands voyages.</em></h1><p class="lead">Un chevalier au grand cœur, des mythes merveilleux et les mille idées de Kama. Choisissez une aventure et installez-vous bien.</p><div class="actions"><a class="button" href="#histoires">Trouver une histoire ↓</a><span class="meta">{len(cards)} histoires · 3 univers</span></div></div><div class="hero-art">{covers}</div></section><div class="section-head"><h2>À chacun son univers</h2><span class="meta">Des petits héros, de grandes découvertes</span></div><div class="grid">{''.join(shows)}</div><section id="histoires"><div class="section-head"><div><p class="eyebrow">La bibliothèque</p><h2>Quelle aventure aujourd’hui ?</h2></div><span class="meta">Les nouveautés en premier</span></div>{library(cards, series)}</section>'''


def copy_field(identifier, label, value, multiline=False):
    field = f'<textarea id="{identifier}" readonly rows="4">{esc(value)}</textarea>' if multiline else f'<input id="{identifier}" readonly value="{esc(value)}">'
    return f'<div class="copy-field"><label for="{identifier}">{label}</label><div class="field-row">{field}<button type="button" hidden data-copy-target="{identifier}" aria-label="Copier {esc(label.lower())}">Copier</button></div></div>'


def build_spotify(root, output, url, series, all_episodes):
    folder = output / 'spotify'
    folder.mkdir(exist_ok=True)
    sections = []
    for key, s in series.items():
        target = folder / key
        target.mkdir(exist_ok=True)
        meta = s['meta']
        title_file = target / 'titre-emission.txt'
        description_file = target / 'description-emission.txt'
        title_file.write_text(meta['title'], encoding='utf-8')
        description_file.write_text(meta['description'], encoding='utf-8')
        feed_url = f'{url}/{s["feed"]}'
        cover = f'<img src="../{cover_path(root, s)}" width="110" height="110" alt="">' if (root / s['cover']).exists() else ''
        downloads = f'<a class="button-secondary" href="../{s["cover"]}" download>Télécharger la couverture</a>' if cover else ''
        eps = []
        for ep in all_episodes[key]:
            n = ep['number']
            stem = f'episode-{n}'
            (target / f'{stem}-titre.txt').write_text(ep['titre'], encoding='utf-8')
            (target / f'{stem}-description.txt').write_text(ep.get('description', ''), encoding='utf-8')
            archive = target / f'{stem}.zip'
            with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as pack:
                pack.write(root / s['data'] / ep['audio'], 'audio' + Path(ep['audio']).suffix)
                if ep.get('image'):
                    pack.write(root / s['data'] / ep['image'], 'miniature.jpg')
                pack.writestr('titre.txt', ep['titre'])
                pack.writestr('description.txt', ep.get('description', ''))
                pack.writestr('histoire.txt', ep['texte'])
            assets = f'<a class="button" href="{key}/{stem}.zip" download>Tout télécharger (.zip)</a><a class="button-secondary" href="../{s["audio"]}/{ep["audio"]}" download>Audio</a>'
            if ep.get('image'):
                assets += f'<a class="button-secondary" href="../{s["audio"]}/{ep["image"]}" download>Miniature</a>'
            assets += f'<a href="{key}/{stem}-titre.txt" download>Titre (.txt)</a><a href="{key}/{stem}-description.txt" download>Description (.txt)</a>'
            eps.append(f'''<details class="studio-episode" id="{key}-episode-{n}"><summary>{art(ep, s, '../', 70)}<span>{esc(ep['titre'])}<small>Épisode {n} · {duration_label(ep['duration'])} · Ouvrir les éléments</small></span></summary>{copy_field(f'{key}-{n}-title', 'Titre de l’épisode', ep['titre'])}{copy_field(f'{key}-{n}-description', 'Description de l’épisode', ep.get('description', ''), True)}<div class="actions">{assets}<a href="../{s['page']}/episode-{n}.html">Écouter et lire</a></div></details>''')
        sections.append(f'''<section class="studio-show" id="{key}"><header>{cover}<div><p class="eyebrow">{AGES[key]} · {len(all_episodes[key])} épisodes</p><h2>{esc(meta['title'])}</h2><a href="../{s['page']}/index.html">Voir l’émission →</a></div></header><div class="studio-panel"><h3>L’émission et son flux</h3>{copy_field(key+'-rss', 'URL du flux RSS', feed_url)}<p class="muted">Si cette émission est déjà reliée à Spotify, ses nouveaux épisodes sont récupérés depuis ce flux. Le délai dépend de Spotify.</p><details><summary>Nom, description et couverture de l’émission</summary>{copy_field(key+'-title', 'Nom de l’émission', meta['title'])}{copy_field(key+'-description', 'Description de l’émission', meta['description'], True)}<div class="actions">{downloads}<a href="{key}/titre-emission.txt" download>Nom (.txt)</a><a href="{key}/description-emission.txt" download>Description (.txt)</a></div></details></div><h3>Les éléments de chaque épisode</h3>{''.join(eps) or '<p>Pas encore d’épisode.</p>'}</section>''')
    nav = ''.join(f'<a class="button-secondary" href="#{key}">{esc(NAMES[key])}</a>' for key in series)
    intro = f'''<div class="page-intro"><p class="eyebrow">Votre espace de publication</p><h1>Tout est prêt<br>pour Spotify.</h1><p>Copiez un titre ou une description, récupérez une miniature, téléchargez l’audio. Tous les éléments sont rangés par émission et par épisode.</p></div><div class="notice"><strong>Première connexion ?</strong> Dans <a href="https://creators.spotify.com/">Spotify for Creators</a>, ajoutez une émission hébergée ailleurs avec son flux RSS ci-dessous, puis terminez la vérification demandée. Chaque émission possède son propre flux.</div><nav class="studio-nav" aria-label="Choisir les éléments d’une émission">{nav}</nav>'''
    (folder / 'index.html').write_text(layout('Pour Spotify', intro + ''.join(sections), '../', 'spotify'), encoding='utf-8')
