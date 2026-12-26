"""Letras de internet: LRCLIB y otras fuentes con tiempos y, si no hay, solo el texto. Viene del motor de Letras
(https://github.com/wDona/letras), sin la parte de IA: aquí basta con saber qué frase se canta y más o menos cuándo."""

import base64
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

UA = "tres-decimas/0.1"  # LRCLIB pide identificarse


BROWSER = {"User-Agent": "Mozilla/5.0"}


CJK = r"[\u3000-\u303f\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]"


def fold(s):
    """Minúsculas y sin acentos latinos (canción = cancion), pero sin tirar el resto de alfabetos:
    quitar todo lo no ASCII dejaba vacío cualquier texto en japonés. Solo se quitan U+0300-036F, no el
    dakuten de が, y NFKC deja igual el ancho completo y el medio ancho."""
    s = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFKD", s.casefold()))
    return unicodedata.normalize("NFKC", s)


def slugify(name):
    return re.sub(r"[\W_]+", "-", fold(name)).strip("-") or "cancion"


def song_key(artist, title):
    return slugify(f"{artist}-{title}")


TS = r"(\d+):(\d+(?:\.\d+)?)"


CREDIT = re.compile(r"^\s*[一-鿿]+\s*[:：]|^[^:：]{1,30}：")


def parse_lrc(text):
    """LRC (también el «enhanced» con <mm:ss.xx> por palabra) -> líneas ordenadas por tiempo.
    Una línea con varias marcas ([00:10.00][01:20.00]estribillo) sale una vez por marca."""
    sec = lambda m, s: round(int(m) * 60 + float(s), 3)
    lines = []
    for raw in text.splitlines():
        stamps = re.findall(rf"\[{TS}\]", raw)
        if not stamps:
            continue  # metadatos tipo [ar:...] o basura
        body = re.sub(rf"\[{TS}\]", "", raw)
        words = [{"t": sec(m, s), "w": w.strip()} for m, s, w in re.findall(rf"<{TS}>([^<]*)", body) if w.strip()]
        line_text = re.sub(r"\s+", " ", re.sub(rf"<{TS}>", "", body)).strip()
        if CREDIT.search(line_text):
            continue
        for m, s in stamps:
            t = sec(m, s)
            if t == 0 and " - " in line_text:
                continue  # "Título - Artista" en el segundo 0
            line = {"t": t, "text": line_text}
            if words:
                line["words"] = words
            lines.append(line)
    lines.sort(key=lambda l: l["t"])
    for a, b in zip(lines, lines[1:]):
        a.setdefault("end", b["t"])
    return lines if any(l["text"] for l in lines) else []


def plain_lines(text):
    return [{"t": None, "text": l.strip()} for l in text.strip().splitlines()]


def get(url, params=None, headers=None, raw=False):
    """GET -> JSON (o texto con raw). None si falla: una fuente caída no tumba a las demás."""
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {"User-Agent": UA}), timeout=8) as r:
            body = r.read().decode("utf-8", "replace")
        return body if raw else json.loads(body)
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        print(f"{url.split('?')[0]}: {e}", file=sys.stderr)
        return None


def close(d, duration):
    """Las búsquedas de las fuentes chinas son difusas: solo vale la misma duración (±3 s)."""
    return not duration or abs(d - duration) <= 3


def same_title(found, title):
    """Las búsquedas devuelven cualquier cosa parecida: el título tiene que contener al otro (sin «- Remastered»)."""
    a, b = norm(found.split(" - ")[0]), norm(title.split(" - ")[0])
    if not a or not b:  # título de solo signos: no hay con qué comparar
        return False
    return a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))


def lrclib_records(title, artist, album, duration):
    """/get es exacto (±2 s); /search encuentra la misma canción en otro álbum (recopilatorios, remasters)."""
    params = {"track_name": title, "artist_name": artist, "album_name": album, "duration": round(duration)}
    exact = get("https://lrclib.net/api/get", {k: v for k, v in params.items() if v})
    found = [r for r in get("https://lrclib.net/api/search", {"track_name": title, "artist_name": artist}) or [] if same_title(r["trackName"], title)]
    return [exact, *sorted(found, key=lambda r: not close(r.get("duration") or 0, duration))] if exact else found


def lrclib(title, artist, album, duration):
    return next((r["syncedLyrics"] for r in lrclib_records(title, artist, album, duration) if r.get("syncedLyrics")), None)


def netease(title, artist, album, duration):
    hdr = {**BROWSER, "Referer": "https://music.163.com"}
    res = get("https://music.163.com/api/search/get", {"s": f"{title.split(' - ')[0]} {artist}", "type": 1, "limit": 10}, hdr) or {}
    song = next((s for s in (res.get("result") or {}).get("songs", []) if close(s["duration"] / 1000, duration) and same_title(s["name"], title) and any(same_artist(a["name"], artist) for a in s.get("artists") or [])), None)
    lrc = song and get(f"https://music.163.com/api/song/lyric?id={song['id']}&lv=1", headers=hdr)
    return lrc and (lrc.get("lrc") or {}).get("lyric")


def qq(title, artist, album, duration):
    hdr = {**BROWSER, "Referer": "https://y.qq.com"}
    res = get("https://c.y.qq.com/soso/fcgi-bin/client_search_cp", {"w": f"{title.split(' - ')[0]} {artist}", "format": "json", "n": 10}, hdr) or {}
    song = next((s for s in res.get("data", {}).get("song", {}).get("list", []) if close(s["interval"], duration) and same_title(s["songname"], title) and any(same_artist(a["name"], artist) for a in s.get("singer") or [])), None)
    lrc = song and get(
        "https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg",
        {"songmid": song["songmid"], "format": "json", "nobase64": 1, "g_tk": 5381},
        hdr,
    )
    return lrc and lrc.get("lyric")


def kugou(title, artist, album, duration):
    res = get(
        "https://krcs.kugou.com/search",
        {"ver": 1, "man": "yes", "client": "mobi", "keyword": f"{artist} - {title.split(' - ')[0]}", "duration": round(duration * 1000), "hash": ""},
        BROWSER,
    ) or {}
    c = next((c for c in res.get("candidates", []) if close(c["duration"] / 1000, duration) and same_title(c["song"], title) and same_artist(c.get("singer") or "", artist)), None)
    lrc = c and get(f"https://krcs.kugou.com/download?ver=1&client=pc&fmt=lrc&charset=utf8&id={c['id']}&accesskey={c['accesskey']}", headers=BROWSER)
    return lrc and lrc.get("content") and base64.b64decode(lrc["content"]).decode("utf-8", "replace")


def lrclib_plain(title, artist, album, duration):
    return next((r["plainLyrics"] for r in lrclib_records(title, artist, album, duration) if r.get("plainLyrics")), None)


def lyrics_ovh(title, artist, album, duration):
    q = lambda s: urllib.parse.quote(s, safe="")
    res = get(f"https://api.lyrics.ovh/v1/{q(artist)}/{q(title.split(' - ')[0])}")
    return res and res.get("lyrics")


FIREFOX = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"}  # Genius da 403 a un UA pelado


class GeniusPage(HTMLParser):
    """Texto de los <div data-lyrics-container> de una página de Genius: <br> = salto, sin cabeceras ni lo marcado para excluir."""

    def __init__(self):
        super().__init__()
        self.depth = self.skip = 0  # profundidad dentro del contenedor / del trozo excluido
        self.out = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.depth:
            if tag == "br":
                self.out.append("\n")
            elif tag not in VOID:
                self.depth += 1
                if self.skip or a.get("data-exclude-from-selection") == "true":
                    self.skip += 1
        elif tag == "div" and a.get("data-lyrics-container") == "true":
            self.depth = 1
            self.out.append("\n")

    def handle_endtag(self, tag):
        if self.depth and tag not in VOID:
            self.depth -= 1
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.out.append(data)

    def text(self):
        lines = [l.strip() for l in "".join(self.out).splitlines()]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(l for l in lines if not re.fullmatch(r"\[.*\]", l))).strip()


VOID = {"br", "img", "hr", "input", "meta", "link", "wbr"}


def same_artist(found, artist):
    a, b = norm(found), norm(re.split(r",|&| feat| ft\.| x ", artist, flags=re.I)[0])
    return bool(a and b) and (a in b or b in a)


def genius(title, artist, album, duration):
    """La que más tiene. Su API de búsqueda pública no pide token; la letra hay que sacarla del HTML."""
    res = get("https://genius.com/api/search/multi", {"q": f"{artist} {title.split(' - ')[0]}"}, {**FIREFOX, "Accept": "application/json"}) or {}
    hits = [h["result"] for sec in res.get("response", {}).get("sections", []) if sec["type"] in ("top_hit", "song") for h in sec["hits"]]
    song = next((s for s in hits if "primary_artist" in s and same_title(s["title"], title) and same_artist(s["primary_artist"]["name"], artist)), None)
    html = song and get(song["url"], headers=FIREFOX, raw=True)
    if not html:
        return None
    page = GeniusPage()
    page.feed(html)
    return page.text() or None


SYNCED = [lrclib, netease, qq, kugou]  # mismo orden que lyrics.sh de quickshell


PLAIN = [genius, lrclib_plain, lyrics_ovh]  # sin tiempos, pero mejor que inventarse la letra con IA; Genius suele estar mejor oída


def pick_video(entries, artist, title, duration):
    """De los resultados de YouTube, uno que lleve el título: el de duración más parecida (3, 10 o 45 s arriba o abajo) y,
    entre esos, el del canal del artista. Si ninguno se acerca, None: sería otra versión u otra canción."""
    t = norm(re.split(r"\s+-\s+|\s*[(\[]", title)[0]) or norm(title)
    good = []
    for e in entries:
        diff = abs((e.get("duration") or 0) - duration) if duration else 0
        if t in norm(e.get("title") or "") and diff <= 45:
            good.append((sum(diff > x for x in (3, 10)), not same_artist(e.get("channel") or "", artist), len(good), e))
    return min(good)[3] if good else None


def norm(w):
    return re.sub(r"[\W_]", "", fold(w))


def buscar_letra(artista, titulo, disco="", duracion=0):
    """Primera fuente que la tenga: [{"t": s | None, "text"}]. Con tiempos antes que sin ellos."""
    for fuente in SYNCED + PLAIN:
        try:
            texto = fuente(titulo, artista, disco, duracion)
            lineas = texto and (parse_lrc(texto) if fuente in SYNCED else plain_lines(texto))
        except Exception as e:  # noqa: BLE001 - una fuente que cambia de formato no tumba a las demás
            print(f"{fuente.__name__}: {e}", file=sys.stderr)
            continue
        if lineas:
            return lineas
    return []
