"""Miniatures par émission et illustrations personnalisées, sans appel API en génération automatique."""
import json
import hashlib
import re
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def font(size, bold=True):
    paths = ['/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf',
             '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf' if bold else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def lines_for(text, face, width):
    lines, line = [], ''
    for word in text.split():
        candidate = f'{line} {word}'.strip()
        if line and face.getlength(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + [line]


def create_card(title, number, collection, destination, cover=None):
    if cover is None:
        cover = Path(__file__).resolve().parents[1] / {'hector': 'assets/cover.jpg', 'mythes': 'assets/cover-mythes.jpg', 'kama': 'assets/cover-kama.jpg'}[collection]
    if Path(cover).is_file():
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cover, destination)
        return
    myths = collection == 'mythes'
    image = Image.new('RGB', (1600, 1600), '#123f43' if myths else '#15283e')
    draw = ImageDraw.Draw(image)
    gold, cream = '#efc271', '#fff2d6'
    draw.rounded_rectangle((60,60,1540,1540),radius=60,outline=gold,width=5)
    brand = 'KAMA' if collection == 'kama' else 'QUAND LE MONDE RÊVAIT' if myths else 'HECTOR & BRAISE'
    face = font(85)
    y = 130
    for line in lines_for(brand, face, 1320):
        draw.text((800,y),line,font=face,fill=cream,anchor='mt')
        y += 110
    # Emblèmes géométriques propres aux deux collections.
    if myths:
        draw.polygon([(360,520),(770,600),(770,850),(360,770)],fill='#22585a',outline=gold,width=7)
        draw.polygon([(830,600),(1240,520),(1240,770),(830,850)],fill='#22585a',outline=gold,width=7)
        draw.line((800,600,800,875),fill=gold,width=10)
        draw.ellipse((715,390,885,560),fill=gold)
    else:
        draw.polygon([(590,420),(1010,420),(1010,680),(800,880),(590,680)],fill='#244963',outline=gold,width=9)
        points=[(800,490),(836,600),(953,600),(858,669),(895,781),(800,712),(705,781),(742,669),(647,600),(764,600)]
        draw.polygon(points,fill=gold)
    for x,y in ((230,430),(1370,450),(250,830),(1350,825)):
        draw.line((x-18,y,x+18,y),fill=gold,width=5)
        draw.line((x,y-18,x,y+18),fill=gold,width=5)
    size=112
    while True:
        face=font(size)
        lines=lines_for(title,face,1300)
        if len(lines)*int(size*1.25)<=470 or size<=40:
            break
        size-=4
    y=980
    for line in lines:
        draw.text((800,y),line,font=face,fill=cream,anchor='mt')
        y+=int(size*1.25)
    draw.text((800,1455),f'ÉPISODE {number}',font=font(48),fill=gold,anchor='mt')
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    image.save(destination,quality=94,subsampling=0)


def ensure_episode_images(root):
    from publishing import SERIES, history
    root=Path(root)
    for collection,series in SERIES.items():
        cover=root/series['cover']
        fingerprint=hashlib.sha256(cover.read_bytes()).hexdigest() if cover.exists() else ''
        for episode in history(root,collection):
            filename=episode.get('image', f"ep_{episode['number']}.jpg")
            if not re.fullmatch(r'ep_[0-9]+(?:-[a-z0-9-]+)?\.jpg', filename):
                raise ValueError('Nom de miniature invalide.')
            destination=root/series['data']/filename
            if episode.get('image_kind') == 'illustration':
                if not destination.exists():
                    raise ValueError('La miniature illustrée enregistrée est absente.')
            else:
                if not destination.exists() or episode.get('image_kind') != 'show-cover' or episode.get('image_cover_hash') != fingerprint:
                    create_card(episode['titre'],episode['number'],collection,destination,cover=cover)
                episode['image_kind']='show-cover' if cover.exists() else 'generated-card'
                episode['image_cover_hash']=fingerprint
            episode['image']=filename
            episode['image_title']=episode['titre']
            episode['collection']=collection
            episode.setdefault('description',episode['texte'].split('\n')[0])
            (root/series['data']/f"ep_{episode['number']}.json").write_text(json.dumps(episode,ensure_ascii=False,indent=2),encoding='utf-8')
            write_episode_summary(root/series['data'],episode)


def write_episode_summary(folder, episode):
    title=episode['titre'].replace('\n',' ')
    text=f"# {title}\n\n{episode['description']}\n\n![Miniature de l’épisode]({episode['image']})\n\n[Écouter le MP3]({episode['audio']}) · [Lire la transcription](ep_{episode['number']}.txt)\n"
    (Path(folder)/f"ep_{episode['number']}.md").write_text(text,encoding='utf-8')
