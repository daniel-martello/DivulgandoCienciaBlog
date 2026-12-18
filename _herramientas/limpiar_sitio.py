#!/usr/bin/env python3
"""Convierte el espejo estático de WordPress en un sitio que no depende de Bluehost.

- Imágenes servidas por Jetpack (i0.wp.com/divulgando-ciencia.blog/...) -> copias locales en wp-content/uploads.
- Enlaces internos absolutos (SITE_URL) -> rutas relativas, para que el sitio funcione
  tanto en daniel-martello.github.io/DivulgandoCienciaBlog como en un dominio propio.
- Las URLs que deben ser absolutas (canonical, og:url, og:image, botones de compartir) usan SITE_URL.
- Quita lo que necesita PHP: formulario de comentarios, formulario de contacto, feeds, wp-json,
  estadísticas de Jetpack. El selector de categorías pasa a navegar a /category/<slug>/.

Uso: python3 _herramientas/limpiar_sitio.py [--old-site URL] [--site URL] DIRECTORIO
Para pasar a un dominio propio: --old-site https://daniel-martello.github.io/DivulgandoCienciaBlog/ --site https://divulgando-ciencia.blog/
"""
import argparse, html, os, re, sys, urllib.parse

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--old-site", default="https://daniel-martello.github.io/DivulgandoCienciaBlog/")
ap.add_argument("--site", default=None, help="URL pública final (por defecto, la misma que --old-site)")
ap.add_argument("--contact-email", default=None)
a = ap.parse_args()
ROOT = os.path.abspath(a.root)
OLD = a.old_site.rstrip("/") + "/"
SITE = (a.site or a.old_site).rstrip("/") + "/"

CDN = r'(?:https?:)?//i[0-9]\.wp\.com/divulgando-ciencia\.blog/(wp-content/uploads/[^"\'\s?<>)]+)(\?[^"\'\s<>)]*)?'
CDN_RE = re.compile(CDN)
PH = "\x00SITE\x00/"
OLD_RE = re.compile(re.escape(OLD) + r'([^"\'\s<>)]*)|' + re.escape(OLD.rstrip("/")) + r'(?=["\'\s<>)])')

def exists(rel):
    return os.path.isfile(os.path.join(ROOT, urllib.parse.unquote(rel)))

def local_image(path, query):
    """Elige la mejor copia local para una URL de Jetpack."""
    q = urllib.parse.parse_qs(html.unescape(query or "").lstrip("?"))
    if "resize" in q and "zoom" not in q:
        m = re.match(r"(\d+),(\d+)$", q["resize"][0])
        if m:
            base, ext = os.path.splitext(path)
            cand = f"{base}-{m.group(1)}x{m.group(2)}{ext}"
            if exists(cand):
                return cand
    return path

def process(rel_file, s):
    depth = rel_file.count("/")
    prefix = "../" * depth

    def rel(target):
        return (prefix + target) or "./"

    # 1) URLs que deben quedar absolutas -> SITE
    def absolutize(m):
        attr, url = m.group(1), m.group(2)
        cm = CDN_RE.fullmatch(url)
        if cm:
            url = PH + cm.group(1)
        elif url.startswith(OLD):
            url = PH + url[len(OLD):]
        elif url.startswith(SITE):
            url = PH + url[len(SITE):]
        return f'{attr}"{url}"'
    s = re.sub(r'((?:<link rel="canonical" href=|<meta property="og:(?:url|image)" content=|<meta name="twitter:image" content=|data-href=|data-url=))"([^"]*)"', absolutize, s)

    # La descripción del sitio muestra la URL como texto: se conserva absoluta
    s = s.replace('>' + OLD.rstrip("/") + '<', '>' + PH + '<')

    # 2) Imágenes de Jetpack -> copias locales relativas
    s = CDN_RE.sub(lambda m: rel(local_image(m.group(1), m.group(2))), s)

    # 3) Quitar enlaces <link> que dependen de WordPress (feeds, oEmbed, REST, RSD, shortlink)
    s = re.sub(r'<link rel="alternate" type="application/rss\+xml"[^>]*>\n?', "", s)
    s = re.sub(r'<link rel="alternate" title="(?:oEmbed \((?:JSON|XML)\)|JSON)"[^>]*>\n?', "", s)
    s = re.sub(r'<link rel="(?:https://api\.w\.org/|EditURI|shortlink|wlwmanifest)"[^>]*>\n?', "", s)

    # 4) Estadísticas de Jetpack
    s = re.sub(r'<script type="text/javascript" id="jetpack-stats-js-before">.*?</script>\n?', "", s, flags=re.S)
    s = re.sub(r'<script type="text/javascript" src="https://stats\.wp\.com/[^"]*"[^>]*></script>\n?', "", s)
    s = re.sub(r'<link rel="dns-prefetch" href="//stats\.wp\.com">\n?', "", s)

    # 5) Formulario de comentarios (los comentarios existentes se conservan)
    s = re.sub(r'\s*<div id="respond" class="comment-respond">.*?</div><!-- #respond -->', "", s, flags=re.S)
    s = re.sub(r'<script type="text/javascript" src="[^"]*comment-reply(?:\.min)?\.js[^"]*"[^>]*></script>\n?', "", s)

    # 6) Formulario de contacto
    if a.contact_email:
        repl = f'<p>Escribime a <a href="mailto:{a.contact_email}">{a.contact_email}</a>.</p>'
    else:
        repl = '<p>El formulario de contacto ya no está disponible.</p>'
    s = re.sub(r'<form action="[^"]*#contact-form-7".*?</form>', repl, s, flags=re.S)

    # 7) Selector de categorías: navegar a la página estática de la categoría
    def opt(m):
        cid, label = m.group(1), m.group(2)
        slug = CAT_SLUGS.get(cid)
        return f'<option class="level-0" value="{rel("category/" + slug + "/")}">{label}</option>' if slug else m.group(0)
    s = re.sub(r'<option class="level-0" value="(\d+)">([^<]*)</option>', opt, s)
    s = s.replace("dropdown.value && parseInt( dropdown.value ) > 0 && dropdown instanceof HTMLSelectElement",
                  "dropdown.value && dropdown.value !== '-1' && dropdown instanceof HTMLSelectElement")
    s = s.replace("dropdown.parentElement.submit();", "window.location.href = dropdown.value;")

    # 8) Resto de enlaces internos absolutos -> relativos
    s = OLD_RE.sub(lambda m: rel(m.group(1) or ""), s)

    # 9) La paginación de la portada (/page/N/) no se exportó; el archivo del autor
    #    tiene las mismas entradas en el mismo orden.
    if rel_file == "index.html":
        s = re.sub(r'href="page/(\d+)/"', r'href="author/admin/page/\1/"', s)
    return s.replace('>' + PH + '<', '>' + SITE.rstrip("/") + '<').replace(PH, SITE)

# id de categoría -> slug, leído de las páginas de categoría
CAT_SLUGS = {}
catdir = os.path.join(ROOT, "category")
for slug in os.listdir(catdir) if os.path.isdir(catdir) else []:
    p = os.path.join(catdir, slug, "index.html")
    if os.path.isfile(p):
        m = re.search(r'<body class="[^"]*\bcategory-(\d+)\b', open(p, encoding="utf-8").read())
        if m:
            CAT_SLUGS[m.group(1)] = slug

changed = 0
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if not d.startswith((".", "_"))]
    for fn in fns:
        if not fn.endswith(".html"):
            continue
        full = os.path.join(dp, fn)
        relf = os.path.relpath(full, ROOT).replace(os.sep, "/")
        src = open(full, encoding="utf-8").read()
        out = process(relf, src)
        if out != src:
            open(full, "w", encoding="utf-8").write(out)
            changed += 1
print(f"{changed} archivos modificados; categorías detectadas: {len(CAT_SLUGS)}", file=sys.stderr)
