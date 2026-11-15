#!/usr/bin/env python3
"""Fabrique un aperçu local fidèle de la page, sans Ruby ni Jekyll.

Reproduit ce que Jekyll ferait de index.html — listing des cartes, noms
dérivés, catégories, empreinte de construction — et écrit preview.html à
la racine, qui charge les vrais CSS et JS. Les fichiers produits sont
ignorés par Git.

    python3 tools/apercu.py && python3 -m http.server 4173
    # puis http://localhost:4173/preview.html
"""
import io, json, os, re, sys, time
from urllib.parse import quote

RACINE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SITE = {
    'title': 'The White Lotus',
    'tagline': 'Collection de cartes',
    'description': 'La collection complète des cartes The White Lotus. '
                   'Ouvrez un booster et tentez votre chance.',
    'back': 'dos',
    'url': 'https://imkalu.github.io',
    'baseurl': '/TCG_WL',
}
EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif'}
PETITS = set('de,du,des,la,le,les,l,d,un,une,et,ou,au,aux,en,sur,par,pas,the,of'.split(','))


def capitalize(w):
    return w[:1].upper() + w[1:].lower() if w else w


def nom_affiche(base):
    mots = base.replace('_', '-').split('-')
    try:
        tete = int(mots[0])
    except ValueError:
        tete = 0
    out = []
    for i, w in enumerate(mots):
        if i == 0 and tete > 0:
            continue
        bas = w.lower()
        out.append(bas if (out and bas in PETITS) else capitalize(w))
    return ' '.join(out).strip() or base


# ── Inventaire, trié comme Jekyll : par nom de fichier ───────────────
trouves = []
for dossier, _d, noms in os.walk(os.path.join(RACINE, 'cards')):
    for fn in noms:
        if os.path.splitext(fn)[1].lower() not in EXTS:
            continue
        rel = os.path.relpath(os.path.join(dossier, fn), RACINE).replace(os.sep, '/')
        trouves.append((fn, os.path.splitext(fn)[0], rel))
trouves.sort(key=lambda t: t[0])

dos_url, cartes = '', []
for fn, base, rel in trouves:
    if base == SITE['back']:
        dos_url = '/' + quote(rel, safe='/')
    else:
        seg = rel.split('cards/', 1)[1].split('/')
        cartes.append({'base': base, 'src': '/' + quote(rel, safe='/'),
                       'cat': seg[0] if len(seg) > 1 else '', 'label': nom_affiche(base)})

cats = sorted({c['cat'] for c in cartes if c['cat']})
esc = lambda s: (s.replace('&', '&amp;').replace('<', '&lt;')
                  .replace('>', '&gt;').replace('"', '&quot;'))

options = '\n'.join('        <option value="%s">%s</option>' % (c, capitalize(c)) for c in cats)

cases = '\n'.join(
    '''    <li data-cat="%(cat)s">
      <button class="tile is-locked" type="button" disabled
              data-src="%(src)s" data-id="%(base)s" data-cat="%(cat)s"
              data-name="%(label)s" data-index="%(i0)d">
        <span class="tile-frame">
          <img src="%(dos)s" alt="" width="1000" height="1400"
               loading="lazy" decoding="async">
        </span>
        <span class="tile-name"><b>%(num)s</b><span class="tile-label">???</span></span>
      </button>
    </li>''' % {'cat': c['cat'], 'src': c['src'], 'base': esc(c['base']),
                'label': esc(c['label']), 'i0': i - 1, 'dos': dos_url,
                'num': ('0%d' % i)[-2:]}
    for i, c in enumerate(cartes, 1))

# ── Rendu de la page ─────────────────────────────────────────────────
src = io.open(os.path.join(RACINE, 'index.html'), encoding='utf-8').read()
rev = str(int(time.time()))
accueil = SITE['url'] + SITE['baseurl'] + '/'

src = re.sub(r'\A---\n.*?\n---\n', '', src, flags=re.S)
src = re.sub(r'\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}', '', src, flags=re.S)
src = re.sub(r"\{%-\s*assign image_ext.*?\|\s*sort\s*-%\}", '', src, flags=re.S)
src = re.sub(r"\{%-\s*assign back_url = ''\s*-%\}.*?\{%-\s*endfor\s*-%\}", '', src, flags=re.S)
src = re.sub(r"\{%-\s*assign og_image.*?-%\}", '', src, flags=re.S)
src = re.sub(r"\{%-\s*assign rev.*?-%\}", '', src, flags=re.S)

src = re.sub(r'(<option value="">Toutes</option>).*?(\n\s*</select>)',
             lambda m: m.group(1) + '\n' + options + m.group(2), src, flags=re.S)
src = re.sub(r'(<ul class="grid" id="grid">).*?(\n\s*</ul>)',
             lambda m: m.group(1) + '\n' + cases + m.group(2), src, flags=re.S)
src = re.sub(r'\{%-\s*if cards\.size == 0 -%\}.*?\{%-\s*else\s*-%\}', '', src, flags=re.S)
src = re.sub(r'</ul>\s*\{%-\s*endif\s*-%\}', '</ul>', src, flags=re.S)

for motif, remplacement in [
    (r"\{\{ og_image \}\}", accueil + 'assets/og.jpg?v=' + rev),
    (r"\{\{ '/' \| absolute_url \}\}", accueil),
    (r"\{\{ '/manifest\.webmanifest' \| relative_url \}\}", '/preview.webmanifest'),
    (r"\{\{ '/rev\.txt' \| relative_url \}\}", '/preview-rev.txt'),
    (r"\{\{ '(/[^']+)' \| relative_url \}\}", r'\1'),
    (r"\{\{ site\.title \}\}", SITE['title']),
    (r"\{\{ site\.tagline \}\}", SITE['tagline']),
    (r"\{\{ site\.description \}\}", SITE['description']),
    (r"\{\{ back_url \}\}", dos_url),
    (r"\{\{ rev \}\}", rev),
    (r"\{\{ cards\.size \}\} carte\{% if cards\.size > 1 %\}s\{% endif %\}", '%d cartes' % len(cartes)),
    (r"\{%-\s*if back_url != \"\" %\}", ''),
    (r"\{% endif %\}", ''),
]:
    src = re.sub(motif, remplacement, src)

reste = re.findall(r'\{\{.*?\}\}|\{%.*?%\}', src, flags=re.S)
if reste:
    sys.exit('Liquid non rendu : %r' % reste[:4])

io.open(os.path.join(RACINE, 'preview.html'), 'w', encoding='utf-8').write(src)
io.open(os.path.join(RACINE, 'preview-rev.txt'), 'w', encoding='utf-8').write(rev + '\n')

# ── Manifeste ────────────────────────────────────────────────────────
man = io.open(os.path.join(RACINE, 'manifest.webmanifest'), encoding='utf-8').read()
man = re.sub(r'\A---\n.*?\n---\n', '', man, flags=re.S)
man = re.sub(r"\{\{ site\.title \| append: \" · Trading Card Game\" \| jsonify \}\}",
             json.dumps(SITE['title'] + ' · Trading Card Game', ensure_ascii=False), man)
man = re.sub(r"\{\{ site\.description \| jsonify \}\}",
             json.dumps(SITE['description'], ensure_ascii=False), man)
man = re.sub(r"\{\{ '(/[^']*)' \| relative_url \| jsonify \}\}",
             lambda m: json.dumps(m.group(1), ensure_ascii=False), man)
reste = re.findall(r'\{\{.*?\}\}', man)
if reste:
    sys.exit('Manifeste non rendu : %r' % reste)
json.loads(man)
io.open(os.path.join(RACINE, 'preview.webmanifest'), 'w', encoding='utf-8').write(man)

print('preview.html — %d cartes · %s · version %s' % (len(cartes), ', '.join(cats), rev))
