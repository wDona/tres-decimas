# /// script
# requires-python = ">=3.11"
# dependencies = ["yt-dlp", "yt-dlp-ejs"]
# ///
"""Motor de Tres Décimas (solo en el PC). Cada orden escribe líneas JSON: {"ev": "paso"|"hecho"|"error", ...}.

  buscar <texto>             canciones, artistas y listas del catálogo (Deezer, sin cuenta)
  lista <enlace|artista:ID|lista:ID>   canciones de un enlace de Deezer o Spotify, o de un resultado de «buscar»
  preparar <carpeta>         lee la canción (JSON) por stdin y deja en la carpeta audio.m4a, letra.json, portada.jpg y meta.json
  karaoke <origen> <carpeta> importa una canción ya hecha en la app Karaoke, con música y voz separadas
"""

import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path

import letras as L

MAX_LISTA = 100
NAVEGADOR = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0", "Accept-Language": "es"}


class Aviso(Exception):
    """Fallo que se le puede contar tal cual a la persona."""


def emitir(ev, **datos):
    print(json.dumps({"ev": ev, **datos}, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- catálogo


def deezer(ruta, **params):
    url = f"https://api.deezer.com/{ruta}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    for espera in (1, 3, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tres-decimas"}), timeout=10) as r:
                d = json.load(r)
        except (OSError, ValueError):
            d = {"error": {"code": 0}}
        if "error" not in d:
            return d
        if d["error"].get("code") == 800:
            raise Aviso("Eso ya no está en el catálogo.")
        if espera is None:
            raise Aviso("El catálogo no responde. Prueba otra vez en un momento.")
        time.sleep(espera)  # limita las peticiones seguidas


def limpiar(s, n):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n].strip()


def cancion(t, disco=None):
    d = t.get("album") or disco or {}
    artista, titulo = limpiar(t["artist"]["name"], 90), limpiar(t["title"], 120)
    return {"id": L.song_key(artista, titulo)[:150].strip("-"), "artista": artista, "titulo": titulo, "disco": limpiar(d.get("title"), 120),
            "duracion": t.get("duration") or 0, "portada": d.get("cover_big") or "", "album_id": d.get("id") or 0}


def unicas(canciones):
    return list({c["id"]: c for c in canciones}.values())


def buscar(texto):
    q = limpiar(texto, 120)
    with ThreadPoolExecutor(3) as pool:
        c, a, l = pool.map(lambda x: deezer(x[0], q=q, limit=x[1])["data"], [("search", 20), ("search/artist", 3), ("search/playlist", 4)])
    emitir("hecho", canciones=unicas(cancion(t) for t in c)[:12],
           artistas=[{"ref": f"artista:{x['id']}", "nombre": x["name"], "imagen": x.get("picture_medium") or ""} for x in a],
           listas=[{"ref": f"lista:{x['id']}", "nombre": x["title"], "n": min(x.get("nb_tracks") or 0, MAX_LISTA), "imagen": x.get("picture_medium") or ""}
                   for x in l if x.get("nb_tracks")])


def spotify(tipo, sid):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://open.spotify.com/embed/{tipo}/{sid}", headers=NAVEGADOR), timeout=15) as r:
            html = r.read(8_000_000).decode("utf-8", "replace")
        e = json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)[1])["props"]["pageProps"]["state"]["data"]["entity"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Aviso("Spotify no deja ver ese enlace. Comprueba que la lista sea pública.")
    if tipo == "track":
        filas = [(", ".join(a["name"] for a in e.get("artists") or []), e.get("name") or e.get("title"))]
    else:
        filas = [(t.get("subtitle"), t.get("title")) for t in e.get("trackList") or []]
    filas = [(a.replace("\u00a0", " ").split(",")[0], t) for a, t in filas if a and t][:MAX_LISTA]
    with ThreadPoolExecutor(3) as pool:
        return e.get("name") or "", [c for c in pool.map(lambda f: en_catalogo(*f), filas) if c]


def en_catalogo(artista, titulo):
    corto = re.split(r"\s+-\s+|\s*[(\[]", titulo)[0]
    try:
        for t in deezer("search", q=f"{artista} {corto}", limit=5)["data"]:
            if L.same_title(t["title"], corto) and L.same_artist(t["artist"]["name"], artista):
                return cancion(t)
    except Aviso:
        pass
    return None


def lista(ref):
    m = re.fullmatch(r"(artista|lista):(\d+)", ref)
    if m and m[1] == "artista":
        nombre, canciones = "", [cancion(t) for t in deezer(f"artist/{m[2]}/top", limit=25)["data"]]
    else:
        u = urllib.parse.urlparse(ref if "://" in ref else f"https://{ref}")
        host = (u.hostname or "").removeprefix("www.")
        if host == "link.deezer.com":  # enlace corto de «Compartir»
            try:
                with urllib.request.urlopen(urllib.request.Request(ref, headers=NAVEGADOR), timeout=10) as r:
                    u = urllib.parse.urlparse(r.url)
                    host = (u.hostname or "").removeprefix("www.")
            except OSError:
                raise Aviso("No he podido abrir ese enlace. Prueba con el enlace largo.")
        dz = re.search(r"/(playlist|album|track)/(\d+)", u.path) if host == "deezer.com" else None
        sp = re.search(r"/(playlist|album|track)/([A-Za-z0-9]{10,40})", u.path) if host == "open.spotify.com" else None
        if m or dz:
            tipo, num = ("playlist", m[2]) if m else dz.groups()
            d = deezer(f"{tipo}/{num}")
            nombre = d.get("title") or ""
            canciones = [cancion(d)] if tipo == "track" else [cancion(t, d if tipo == "album" else None) for t in d["tracks"]["data"][:MAX_LISTA]]
        elif sp:
            nombre, canciones = spotify(*sp.groups())
        else:
            raise Aviso("Pega un enlace de Spotify o de Deezer: una lista, un disco o una canción.")
    if not canciones:
        raise Aviso("No he encontrado canciones ahí.")
    emitir("hecho", nombre=nombre, canciones=unicas(canciones))


# ---------------------------------------------------------------- preparar


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr, file=sys.stderr)
        raise Aviso("No he podido convertir el audio.")


AAC = ["-vn", "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-map_metadata", "-1"]


def descargar(c, destino):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    comun = {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "js_runtimes": {"deno": {}, "node": {}}}
    for espera in (4, 12, None):
        try:
            with redirect_stdout(sys.stderr):
                with YoutubeDL({**comun, "extract_flat": "in_playlist"}) as y:
                    videos = y.extract_info(f"ytsearch8:{c['artista']} {c['titulo'].split(' - ')[0]}", download=False)["entries"]
                v = L.pick_video(videos, c["artista"], c["titulo"], c["duracion"])
                if not v:
                    raise Aviso("No encuentro esta canción en YouTube con la misma duración.")
                with YoutubeDL({**comun, "format": "bestaudio/best", "outtmpl": f"{destino}.%(ext)s"}) as y:
                    return Path(y.prepare_filename(y.extract_info(v["url"], download=True)))
        except DownloadError as e:
            print(e, file=sys.stderr)
            if espera is None:
                raise Aviso("YouTube no deja descargarla ahora. Vuelve a intentarlo más tarde.")
            time.sleep(espera)


def escribir(p, datos):
    Path(p).write_text(json.dumps(datos, ensure_ascii=False))


def portada_y_ano(c, d):
    ano = 0
    if c.get("album_id"):
        try:
            ano = int((deezer(f"album/{c['album_id']}").get("release_date") or "0")[:4])
        except (Aviso, ValueError):
            pass
    url = c.get("portada") or ""
    if re.match(r"https://[a-z0-9.-]+\.dzcdn\.net/", url):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=NAVEGADOR), timeout=10) as r:
                (d / "portada.jpg").write_bytes(r.read(3_000_000))
        except OSError:
            pass
    return ano


def frases(lineas):
    return [{"t": l.get("t"), "texto": l["text"]} for l in lineas if l.get("text", "").strip()]


def terminar(c, d, letra, ano, capas):
    escribir(d / "letra.json", letra)
    con_tiempo = bool(letra) and all(l["t"] is not None for l in letra)
    meta = {"id": c["id"], "artista": c["artista"], "titulo": c["titulo"], "disco": c.get("disco") or "", "ano": ano, "duracion": segundos(d / "audio.m4a"),
            "letra": "tiempos" if con_tiempo else "texto" if letra else "no", "capas": capas, "portada": (d / "portada.jpg").exists(), "rev": int(time.time() * 1000)}
    escribir(d / "meta.json", meta)
    emitir("hecho", cancion=meta)


def segundos(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return round(float(r.stdout.strip() or 0), 2)


def preparar(carpeta):
    c, d = json.load(sys.stdin), Path(carpeta)
    d.mkdir(parents=True, exist_ok=True)
    emitir("paso", texto="Buscando la letra")
    letra = frases(L.buscar_letra(c["artista"], c["titulo"], c.get("disco") or "", c["duracion"]))
    ano = portada_y_ano(c, d)
    emitir("paso", texto="Descargando")
    crudo = descargar(c, d / "crudo")
    emitir("paso", texto="Convirtiendo")
    ffmpeg("-i", str(crudo), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", *AAC, str(d / "audio.m4a"))
    crudo.unlink()
    terminar(c, d, letra, ano, False)


def karaoke(origen, carpeta):
    o, d = Path(origen), Path(carpeta)
    d.mkdir(parents=True, exist_ok=True)
    m = json.loads((o / "meta.json").read_text())
    c = {"id": m["id"], "artista": m["artist"], "titulo": m["title"], "disco": m.get("album")}
    emitir("paso", texto="Copiando del karaoke")
    for viene, va in (("music.m4a", "musica.m4a"), ("voice.m4a", "voz.m4a"), ("cover.jpg", "portada.jpg")):
        if (o / viene).exists():
            (d / va).write_bytes((o / viene).read_bytes())
    ffmpeg("-i", str(d / "musica.m4a"), "-i", str(d / "voz.m4a"), "-filter_complex", "amix=inputs=2:normalize=0:duration=longest,alimiter=limit=0.95:level=0", *AAC, str(d / "audio.m4a"))
    doc = json.loads((o / "lyrics.json").read_text())
    lineas = doc if isinstance(doc, list) else doc.get("lines", [])
    ano = 0
    hallada = en_catalogo(c["artista"], c["titulo"])
    if hallada:
        ano = portada_y_ano({"album_id": hallada["album_id"]}, d)
    terminar(c, d, frases(lineas), ano, True)


if __name__ == "__main__":
    ordenes = {"buscar": buscar, "lista": lista, "preparar": preparar, "karaoke": karaoke}
    try:
        ordenes[sys.argv[1]](*sys.argv[2:])
    except Aviso as e:
        emitir("error", texto=str(e))
    except Exception as e:  # noqa: BLE001 - cualquier fallo llega a la pantalla, y el detalle al registro
        import traceback

        traceback.print_exc()
        emitir("error", texto="Algo ha fallado al preparar la canción." if sys.argv[1] in ("preparar", "karaoke") else "No he podido completar la búsqueda.")
