#!/usr/bin/env python3
"""Agrega un buscador al sitio estático.

- Genera buscar/indice.json con título, fecha, categorías, resumen y texto de cada entrada.
- Agrega un cuadro de búsqueda en la barra de menú de todas las páginas (enlaza a buscar/?q=...).
- La página buscar/index.html (con buscar/buscador.js y buscar/buscador.css) muestra los resultados
  mientras se escribe, sin servidor: todo ocurre en el navegador.

Volver a correrlo después de agregar o cambiar entradas:
    python3 _herramientas/generar_buscador.py .
Es idempotente: reemplaza lo que haya insertado antes.
"""
import html, json, os, re, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
MARK_START, MARK_END = "<!-- buscador -->", "<!-- /buscador -->"
CSS_MARK = '<link rel="stylesheet" id="buscador-css"'
MAX_TEXT = 6000  # caracteres de texto por entrada que entran al índice


def strip_tags(s):
    s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def entry(rel_dir, s):
    title = re.search(r'(?s)<h1 class="entry-title">(.*?)</h1>', s)
    body = re.search(r'(?s)<div class="entry-content[^"]*">(.*?)</div><!-- \.entry-content -->', s)
    if not title or not body:
        return None
    body_html = re.sub(r'(?s)<div class="sharedaddy.*', "", body.group(1))  # botones de compartir
    text = strip_tags(body_html)
    date = re.search(r'<time class="entry-date published" datetime="([^"]+)"[^>]*>([^<]*)', s)
    thumb = re.search(r'<meta property="og:image" content="[^"]*?/(wp-content/uploads/[^"]+)"', s)
    return {
        "u": rel_dir + "/",
        "t": strip_tags(title.group(1)),
        "d": date.group(1)[:10] if date else "",
        "f": date.group(2).strip() if date else "",
        "c": sorted(set(html.unescape(c) for c in re.findall(r'rel="category tag">([^<]+)<', s))),
        "r": text[:220] + ("…" if len(text) > 220 else ""),
        "x": text[:MAX_TEXT],
        "i": thumb.group(1) if thumb else "",
    }


def form_html(prefix):
    return (
        f'{MARK_START}<form class="buscador-form" role="search" action="{prefix}buscar/" method="get">'
        '<label class="screen-reader-text" for="buscador-q">Buscar en el blog</label>'
        '<input id="buscador-q" type="search" name="q" placeholder="Buscar artículos…" autocomplete="off">'
        '<button type="submit" aria-label="Buscar">'
        '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" '
        'fill="none" stroke="currentColor" stroke-width="2.4"/><line x1="15.5" y1="15.5" x2="21" y2="21" '
        'stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg></button>'
        f'</form>{MARK_END}'
    )


def add_form(rel_file, s):
    prefix = "../" * rel_file.count("/")
    s = re.sub(r"\n?" + re.escape(MARK_START) + ".*?" + re.escape(MARK_END), "", s, flags=re.S)
    s = re.sub(re.escape(CSS_MARK) + r"[^>]*>\n?", "", s)
    anchor = "</div><!-- .primary-navigation -->"
    if anchor not in s:
        return s, False
    s = s.replace(anchor, anchor + "\n" + form_html(prefix), 1)
    css = f'{CSS_MARK} href="{prefix}buscar/buscador.css" type="text/css" media="all">\n'
    s = s.replace("</head>", css + "</head>", 1)
    return s, True


def main():
    index, pages = [], 0
    for dirpath, dirnames, files in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith((".", "_")) and d != "wp-content"]
        if "index.html" not in files:
            continue
        path = os.path.join(dirpath, "index.html")
        rel_file = os.path.relpath(path, ROOT).replace(os.sep, "/")
        with open(path, encoding="utf-8") as fh:
            s = fh.read()
        if "single-post" in s[: s.find(">", s.find("<body")) + 1] if "<body" in s else False:
            e = entry(os.path.dirname(rel_file), s)
            if e:
                index.append(e)
        new, ok = add_form(rel_file, s)
        if ok:
            pages += 1
        if new != s:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(new)
    index.sort(key=lambda e: e["d"], reverse=True)
    os.makedirs(os.path.join(ROOT, "buscar"), exist_ok=True)
    with open(os.path.join(ROOT, "buscar", "indice.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(index)} entradas en el índice, buscador agregado en {pages} páginas")


main()
