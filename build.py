#!/usr/bin/env python3
"""Nuit Express : lit le flux Letterboxd, met à jour les données et fabrique le site.
Aucune dépendance à installer. Lancé par GitHub (voir .github/workflows/update.yml)."""
import datetime as dt, html, json, os, re, shutil, sys, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

COMPTE = 'nuitexpress'          # ton nom sur Letterboxd
MIN_ANALYSE = 2500              # à partir de ce nombre de caractères, un texte devient une analyse avec sa page
MIN_CRITIQUE = 200              # en dessous, le texte n'apparaît pas sur le site
ICI = Path(__file__).resolve().parent
ETAT, SORTIE = ICI / 'data/etat.json', ICI / 'site'
NS = {'l': 'https://letterboxd.com'}
LB = 'https://letterboxd.com/'


def lire(url, binaire=False):
    try:
        r = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; NuitExpress/1.0)', 'Accept-Language': 'fr,en'})
        with urllib.request.urlopen(r, timeout=30) as f:
            d = f.read()
        return d if binaire else d.decode('utf-8', 'replace')
    except Exception as e:
        print('  illisible :', url, '->', e)
        return None


class Propre(HTMLParser):
    """Ne garde que les paragraphes, l'italique, le gras, les citations et les liens web."""
    OK = {'i': 'i', 'em': 'i', 'b': 'b', 'strong': 'b'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras, self.cur, self.ouverts = [], '', []

    def fin(self):
        for t in reversed(self.ouverts):
            self.cur += f'</{t}>'
        x = re.sub(r'<(i|b|a)[^>]*>\s*</\1>', '', re.sub(r'[ \t\r\n]+', ' ', self.cur)).strip()
        if x:
            self.paras.append(x)
        self.cur = ''.join(f'<{t}>' for t in self.ouverts if t != 'a')
        self.ouverts = [t for t in self.ouverts if t != 'a']

    def handle_starttag(self, t, a):
        if t in ('p', 'blockquote', 'div'):
            self.fin()
        elif t == 'br':
            self.cur += '<br>'
        elif t in self.OK:
            self.cur += f'<{self.OK[t]}>'; self.ouverts.append(self.OK[t])
        elif t == 'a':
            u = dict(a).get('href') or ''
            if re.match(r'https?://', u):
                self.cur += f'<a href="{html.escape(u)}" rel="noopener">'; self.ouverts.append('a')

    def handle_endtag(self, t):
        t2 = self.OK.get(t, t)
        if t in ('p', 'blockquote', 'div'):
            self.fin()
        elif t2 in self.ouverts:
            while self.ouverts:
                x = self.ouverts.pop(); self.cur += f'</{x}>'
                if x == t2:
                    break

    def handle_data(self, d):
        self.cur += html.escape(d, quote=False)


def paragraphes(brut):
    p = Propre(); p.feed(brut or ''); p.close(); p.fin()
    out = []
    for x in p.paras:
        # une ligne vide saisie dans Letterboxd (<br><br>) sépare deux paragraphes
        out += [y.strip() for y in re.split(r'(?:<br>\s*){2,}', x) if y.strip()]
    return [x for x in out if not re.match(r'(Watched on |This review may contain spoilers)', texte(x))]


def texte(x):
    return html.unescape(re.sub(r'<[^>]+>', '', x))


def slug_de(lien):
    m = re.search(r'/film/([^/]+)/', lien or '')
    return m.group(1) if m else ''


def note(x):
    return float(x) if x else None


# ---------------------------------------------------------------- mise à jour des données
def ranger_texte(E, slug, titre, annee, r, date, paras, spoil, prochaine):
    n = sum(len(texte(p)) for p in paras)
    if n >= MIN_ANALYSE:
        a = E['analyses'].get(slug, {})
        t, corps = titre, paras
        p0 = texte(paras[0])
        if len(p0) <= 140 and (paras[0].startswith('<b>') or not re.search(r'[.!?…»]$', p0)):
            t, corps = p0, paras[1:]
        neuf = dict(a, slug=slug, film=titre, annee=annee, note=r, vu=date, titre=t, paras=corps, spoil=bool(spoil or a.get('spoil')))
        neuf.setdefault('publie', dt.date.today().isoformat())
        if neuf != a:
            E['analyses'][slug] = neuf
            print('  analyse :', t)
        E['critiques'] = [c for c in E['critiques'] if c['slug'] != slug]
    elif n >= MIN_CRITIQUE and slug not in E['analyses'] and titre.lower() != prochaine.lower():
        c = next((c for c in E['critiques'] if c['slug'] == slug), None)
        if c:
            c.update(note=r or c['note'], vu=date or c['vu'], paras=paras)
        else:
            E['critiques'].append(dict(slug=slug, film=titre, annee=annee, note=r, vu=date, paras=paras))
            print('  critique :', titre)


def bouger_note(E, slug, titre, annee, ancienne, nouvelle):
    dec = E['decennies'].setdefault(str(int(annee) // 10 * 10), [0, 0, 0]) if annee else None
    for r, s in ((ancienne, -1), (nouvelle, 1)):
        if r:
            k = f'{r:g}'
            E['notes'][k] = E['notes'].get(k, 0) + s
            if dec:
                dec[1] += s; dec[2] += s * r
    if nouvelle == 5 and not any(f['s'] == slug for f in E['cinq']):
        E['cinq'].append(dict(n=titre, y=annee, s=slug, u=f'{LB}film/{slug}/'))
    if nouvelle and nouvelle != 5:
        E['cinq'] = [f for f in E['cinq'] if f['s'] != slug]
    for d in E['cineastes']:
        for f in d['films']:
            if f['s'] == slug:
                f['r'] = nouvelle


def connue(E, slug):
    if slug in E['connues']:
        return E['connues'][slug]
    if any(f['s'] == slug for f in E['cinq']):
        return 5.0
    return next((f['r'] for d in E['cineastes'] for f in d['films'] if f['s'] == slug), None)


def lire_flux(E, xml, prochaine):
    items = ET.fromstring(xml).findall('./channel/item')
    for it in reversed(items):
        g = lambda t: (it.findtext(t, '', NS) or '').strip()
        guid = re.match(r'letterboxd-(watch|review|list)-(\d+)', g('guid'))
        if not guid:
            continue
        genre, num = guid.groups()
        if genre == 'list':
            liste(E, g('title'), g('link'), g('description'))
            continue
        slug, titre, annee, r = slug_de(g('link')), g('l:filmTitle'), g('l:filmYear'), note(g('l:memberRating'))
        date, revu = g('l:watchedDate'), g('l:rewatch') == 'Yes'
        j = E['journal'].get(num)
        if j is None:                                   # nouvelle entrée du journal
            print('  nouveau film :', titre, r or '')
            if date:
                E['par_an'][date[:4]] = E['par_an'].get(date[:4], 0) + 1
            if revu or slug in E['connues'] or connue(E, slug) is not None:
                avant = connue(E, slug)
                if avant is not None and r and r != avant:
                    bouger_note(E, slug, titre, annee, avant, r)
            else:
                E['vus'] += 1
                if annee:
                    E['decennies'].setdefault(str(int(annee) // 10 * 10), [0, 0, 0])[0] += 1
                bouger_note(E, slug, titre, annee, None, r)
        elif j['r'] != r:                               # note modifiée après coup
            bouger_note(E, slug, titre, annee, j['r'], r)
        E['journal'][num] = {'r': r}
        E['connues'][slug] = r
        if annee == str(dt.date.today().year) and (r or 0) >= 4 and E['top_annee']['an'] == annee:
            t = E['top_annee']['films']
            if not any(f['s'] == slug for f in t):
                t.append(dict(n=titre, y=annee, r=r, s=slug, u=f'{LB}film/{slug}/'))
                t.sort(key=lambda f: -f['r']); del t[10:]
        elif annee and annee > E['top_annee']['an'] and (r or 0) >= 4:
            E['top_annee'] = {'an': annee, 'films': [dict(n=titre, y=annee, r=r, s=slug, u=f'{LB}film/{slug}/')]}
        if genre == 'review':
            brut = g('description')
            ranger_texte(E, slug, titre, annee, r, date, paragraphes(brut), 'contain spoilers' in brut or 'contains spoilers' in g('title'), prochaine)
            affiche(slug, brut)


def liste(E, titre, lien, desc):
    """Les listes « Top - Nom du cinéaste » alimentent la partie Cinéastes."""
    m = re.match(r'Top\s*-\s*(.+)$', titre)
    if not m or re.match(r'\d', m.group(1)):
        return
    nom = ' '.join(w[:1].upper() + w[1:] for w in m.group(1).split())
    films = [(slug_de(u), html.unescape(n)) for u, n in re.findall(r'<a href="([^"]+/film/[^"]+)">([^<]*)</a>', desc)]
    if len(films) < 3:
        return
    d = next((d for d in E['cineastes'] if d['d'].lower() == nom.lower()), None)
    if not d:
        d = dict(d=nom, films=[], url=lien); E['cineastes'].append(d); print('  cinéaste :', nom)
    deja = {f['s'] for f in d['films']}
    for s, n in films:
        if s not in deja:
            d['films'].append(dict(n=n, y='', r=connue(E, s), s=s))


def affiche(slug, brut):
    """Garde l'affiche d'un texte, pour les pages qui n'ont pas encore de photo à elles."""
    f = ICI / f'images/{slug}/affiche.jpg'
    m = re.search(r'<img src="([^"]+)"', brut)
    if m and not f.exists():
        d = lire(html.unescape(m.group(1)), True)
        if d and d[:2] == b'\xff\xd8':
            f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(d)


def secours(E, prochaine):
    """Le flux ne montre que les 10 dernières entrées. Si Letterboxd le permet, on lit aussi la page des critiques."""
    p = lire(f'{LB}{COMPTE}/reviews/')
    if not p:
        return
    for art in re.findall(r'<article[^>]*data-object-name="review".*?</article>', p, re.S)[:12]:
        slug = (re.search(r'data-item-slug="([^"]+)"', art) or [0, ''])[1]
        if not slug:
            continue
        corps = art.split('js-review-body', 1)[-1]
        marque = re.sub(r'\s+', ' ', texte(corps))[:300]
        if E['lues'].get(slug) == marque:
            continue
        f = lire(f'{LB}{COMPTE}/film/{slug}/')
        m = f and re.search(r'<div class="js-review-body"[^>]*>(.*?)</div>', f, re.S)
        if not m:
            continue
        nom = re.match(r'(.*?)(?: \((\d{4})\))?$', html.unescape((re.search(r'data-item-name="([^"]*)"', art) or [0, slug])[1]))
        et = (re.search(r'aria-label="([★½]+)"', art) or [0, ''])[1]
        date = (re.search(r'datetime="(\d{4}-\d\d-\d\d)', art) or [0, ''])[1]
        ranger_texte(E, slug, nom.group(1), nom.group(2) or '', (et.count('★') + .5 * et.count('½')) or None, date,
                     paragraphes(m.group(1)), 'may contain spoilers' in f, prochaine)
        E['lues'][slug] = marque


def compteur(E):
    p = lire(f'{LB}{COMPTE}/')
    m = p and re.search(r'/films/"[^>]*>\s*<span class="value">([\d,]+)</span>', p)
    if m:
        E['vus'] = int(m.group(1).replace(',', ''))


# ---------------------------------------------------------------- fabrication des pages
MOIS = 'janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split()
def en_lettres(d):
    a, m, j = d.split('-'); return f"{'1er' if j == '01' else int(j)} {MOIS[int(m) - 1]} {a}"
def etoiles(r):
    return '★' * int(r) + ('½' if r % 1 else '') if r else ''
e = lambda s: html.escape(str(s))
def typo(s):
    """Espaces insécables à la française, hors des balises."""
    return ''.join(x if x.startswith('<') else re.sub(r'(?<=\S) ([?;:!»])', '\u00a0\\1', x).replace('« ', '«\u00a0') for x in re.split(r'(<[^>]+>)', s))


def image_de(slug):
    for n in ('couverture', 'affiche'):
        if (ICI / f'images/{slug}/{n}.jpg').exists():
            return n
    return None


def extrait(paras, n=300):
    t = texte(' '.join(paras[:2]))
    if len(t) <= n:
        return t
    c = t[:n]; k = max(c.rfind('. '), c.rfind('? '), c.rfind('! '))
    return c[:k + 1] if k > 120 else c.rsplit(' ', 1)[0] + '…'


def adresse():
    d = os.environ.get('GITHUB_REPOSITORY', '')
    if '/' not in d:
        return ''
    o, r = d.lower().split('/')
    return f'https://{o}.github.io/' + ('' if r == f'{o}.github.io' else r + '/')


def fabriquer(E, prochaine, dossier_en_clair=False):
    fin = 'index.html' if dossier_en_clair else ''       # aperçu hors GitHub
    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    shutil.copytree(ICI / 'images', SORTIE / 'images', ignore=shutil.ignore_patterns('favoris'))
    shutil.copy(ICI / 'gabarits/style.css', SORTIE / 'style.css')
    (SORTIE / '.nojekyll').write_text('')
    base = adresse()
    A = sorted(E['analyses'].values(), key=lambda a: a['publie'], reverse=True)
    G = (ICI / 'gabarits/analyse.html').read_text('utf-8')

    cartes = ''
    for i, a in enumerate(A):
        im = image_de(a['slug'])
        nom, _, sous = a['titre'].partition(' : ')
        titre = f"<span>{e(nom)}</span> {e(sous)}" if sous else e(a['titre'])
        cartes += (f'<a class="une{" premiere" if i == 0 else ""}{" affiche" if im == "affiche" else ""}" href="{a["slug"]}/{fin}">'
                   + (f'<img src="images/{a["slug"]}/{im}.jpg" alt="">' if im else '')
                   + f'<div><h3>{titre}</h3><p>{typo(e(extrait(a["paras"])))}</p>'
                   f'<p class="d">{e(a["film"])}, {a["annee"]}</p><b class="lire">Lire l’analyse</b></div></a>')
    suite = ''
    if prochaine['film'] and not any(a['film'].lower() == prochaine['film'].lower() for a in A):
        suite = (f'<div class="suivante"><span class="badge">Prochaine analyse</span><b>{e(prochaine["film"])}</b>'
                 f'<span class="d">{e(prochaine["detail"])}</span></div>')

    for i, a in enumerate(A):
        d = SORTIE / a['slug']; d.mkdir()
        im = image_de(a['slug'])
        nom, _, sous = a['titre'].partition(' : ')
        leg = {}
        f = ICI / f'images/{a["slug"]}/legendes.json'
        if f.exists():
            leg = json.loads(f.read_text('utf-8'))
        corps = ''
        for k, p in enumerate(a['paras'], 1):
            corps += f'<p>{typo(p)}</p>\n'
            if (ICI / f'images/{a["slug"]}/{k:02d}.jpg').exists():
                c = leg.get(f'{k:02d}', '')
                corps += (f'<figure><img src="../images/{a["slug"]}/{k:02d}.jpg" alt="{e(texte(c))}" loading="lazy">'
                          + (f'<figcaption>{c}</figcaption>' if c else '') + '</figure>\n')
        autres = ''.join(f'<a href="../{b["slug"]}/{fin}">{e(b["titre"])}</a>' for b in A if b is not a)
        if prochaine['film'] and suite:
            autres += f'<span>Prochaine analyse : <i>{e(prochaine["film"])}</i></span>'
        v = {'TITRE': e(a['titre']), 'FILM': e(nom if sous else a['film']), 'SOUS': e(sous or a['titre']),
             'DESC': e(extrait(a['paras'], 200)), 'META': f'{e(a["film"])}, {a["annee"]}',
             'DATE': en_lettres(a['publie']), 'ACCUEIL': '../' + fin,
             'IMAGE': f'<img class="couv{" aff" if im == "affiche" else ""}" src="../images/{a["slug"]}/{im}.jpg" alt="">' if im else '',
             'ALERTE': '<p class="alerte">Attention, cette analyse dévoile des éléments de l’intrigue.</p>' if a.get('spoil') else '',
             'CREDIT': f'<p class="credit">{e(leg["credit"])}</p>' if leg.get('credit') else '', 'CORPS': corps, 'AUTRES': autres,
             'LETTERBOXD': f'{LB}{COMPTE}/film/{a["slug"]}/',
             'OG': (f'<meta property="og:url" content="{base}{a["slug"]}/"><link rel="canonical" href="{base}{a["slug"]}/">'
                    + (f'<meta property="og:image" content="{base}images/{a["slug"]}/{im}.jpg"><meta name="twitter:card" content="summary_large_image">' if im else '')) if base else ''}
        (d / 'index.html').write_text(re.sub(r'\{\{(\w+)\}\}', lambda m: v[m.group(1)], G), 'utf-8')

    n = sum(E['notes'].values())
    cine = []
    for d in E['cineastes']:
        r = [f['r'] for f in d['films'] if f['r']]
        fs = sorted(d['films'], key=lambda f: -(f['r'] or 0))
        cine.append(dict(d=d['d'], url=d['url'], avg=round(sum(r) / len(r), 2) if r else 0, films=[dict(n=f['n'], y=f['y']) for f in fs]))
    cine.sort(key=lambda d: -d['avg'])
    an = str(max(map(int, E['par_an'])))
    D = dict(stats=dict(watched=E['vus'], rated=n, five=len(E['cinq']), avg=round(sum(float(k) * c for k, c in E['notes'].items()) / n, 2), an=an, cette=E['par_an'][an]),
             favs=E['favoris'], top=E['top'], topan=E['top_annee'], directors=cine,
             dist=[dict(r=k, c=E['notes'][k]) for k in sorted(E['notes'], key=float)],
             decades=[dict(d=int(k), c=v[0], avg=round(v[2] / v[1], 2) if v[1] else None) for k, v in sorted(E['decennies'].items()) if int(k) >= 1920],
             five=sorted(E['cinq'], key=lambda f: f['y']),
             reviews=[dict(n=c['film'], y=c['annee'], r=c['note'], w=c['vu'], t=[typo(p) for p in c['paras']]) for c in sorted(E['critiques'], key=lambda c: c['vu'], reverse=True)],
             updated=E['maj'])
    H = (ICI / 'gabarits/accueil.html').read_text('utf-8')
    og = f'<meta property="og:url" content="{base}"><link rel="canonical" href="{base}">' + (f'<meta property="og:image" content="{base}images/{A[0]["slug"]}/{image_de(A[0]["slug"])}.jpg">' if A and image_de(A[0]['slug']) else '') if base else ''
    v = {'CARTES': cartes, 'SUITE': suite, 'OG': og, 'DATA': json.dumps(D, ensure_ascii=False).replace('</', '<\\/')}
    (SORTIE / 'index.html').write_text(re.sub(r'\{\{(\w+)\}\}', lambda m: v[m.group(1)], H), 'utf-8')
    print(f'Site prêt : {len(A)} analyse(s), {E["vus"]} films.')


def main():
    E = json.loads(ETAT.read_text('utf-8'))
    avant = json.dumps(E, sort_keys=True)
    l = [x.strip() for x in (ICI / 'prochaine.txt').read_text('utf-8').splitlines() if x.strip()] + ['', '']
    prochaine = {'film': l[0], 'detail': l[1]}
    if '--sans-reseau' not in sys.argv:
        x = os.environ.get('FLUX_TEST')
        xml = Path(x).read_text('utf-8') if x else lire(f'{LB}{COMPTE}/rss/')
        if xml:
            lire_flux(E, xml, prochaine['film'])
        if not x:
            secours(E, prochaine['film']); compteur(E)
    if json.dumps(E, sort_keys=True) != avant:
        E['maj'] = dt.date.today().isoformat()
        ETAT.write_text(json.dumps(E, ensure_ascii=False, indent=1), 'utf-8')
    fabriquer(E, prochaine, '--apercu' in sys.argv)


if __name__ == '__main__':
    main()
