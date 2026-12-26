# /// script
# requires-python = ">=3.11"
# dependencies = ["yt-dlp", "yt-dlp-ejs"]
# ///
"""Motor de Tres Décimas (solo en el PC). Cada orden escribe líneas JSON: {"ev": "paso"|"hecho"|"error", ...}.

  buscar <texto>             canciones, artistas y listas del catálogo (Deezer, sin cuenta)
  lista <enlace|artista:ID|lista:ID>   canciones de un enlace de Deezer, Spotify o YouTube, o de un resultado de «buscar»
  csv                        lee una lista en CSV por stdin
  preparar <carpeta>         lee la canción (JSON) por stdin y deja en la carpeta audio.m4a, letra.json, portada.jpg y meta.json
  karaoke <origen> <carpeta> importa una canción ya hecha en la app Karaoke, con música y voz separadas
"""

import csv
import io
import json
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path

import letras as L

MAX_LISTA = 1000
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


def pagina_spotify(tipo, sid):
    """Los datos de una página pública. A veces falla suelta: se prueba tres veces, salvo si Spotify pide parar."""
    for espera in (1, 3, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://open.spotify.com/embed/{tipo}/{sid}", headers=NAVEGADOR), timeout=15) as r:
                html = r.read(8_000_000).decode("utf-8", "replace")
            estado = json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)[1])["props"]["pageProps"]["state"]
            estado["data"]["entity"]
            return estado
        except (OSError, ValueError, KeyError, TypeError) as e:
            print("spotify,", tipo, sid, repr(e), file=sys.stderr)
            if espera is None or getattr(e, "code", 0) in (404, 429):
                raise
        time.sleep(espera)


def fila_spotify(sid):
    """Una canción, de su página pública. None si no está; si Spotify pide parar, se para."""
    try:
        e = pagina_spotify("track", sid)["data"]["entity"]
        return ", ".join(a["name"] for a in e.get("artists") or []), e.get("name") or e.get("title"), e.get("duration")
    except (OSError, ValueError, KeyError, TypeError) as e:
        if getattr(e, "code", 0) == 429:
            raise
        return None


def resto_spotify(estado, sid, filas):
    """Las que la página de la lista no enseña (de la 101 en adelante), con el acceso de visitante que da ella misma. (filas, aviso)"""
    try:
        pase = estado["settings"]["session"]["accessToken"]
        pet = urllib.request.Request(f"https://spclient.wg.spotify.com/playlist/v2/playlist/{sid}?format=json", headers={**NAVEGADOR, "Authorization": f"Bearer {pase}", "Accept": "application/json"})
        with urllib.request.urlopen(pet, timeout=15) as r:
            d = json.load(r)
        ids = [m[1] for x in d["contents"]["items"] if (m := re.fullmatch(r"spotify:track:([A-Za-z0-9]{22})", x["uri"]))]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("spotify, lista entera:", e, file=sys.stderr)
        return filas, "Spotify solo ha dejado ver las 100 primeras. Prueba más tarde, o importa la lista en CSV."
    total = len(ids)
    faltan = [x for x in ids[:MAX_LISTA] if x not in {(t.get("uri") or "").split(":")[-1] for t in estado["data"]["entity"]["trackList"]}]
    nuevas, perdidas = [], 0
    with ThreadPoolExecutor(6) as pool:
        tareas = [pool.submit(fila_spotify, x) for x in faltan]
        for n, t in enumerate(tareas, 1):
            try:
                f = t.result()
            except urllib.error.HTTPError:
                for x in tareas:
                    x.cancel()
                perdidas = len(faltan) - len(nuevas)
                break
            if f:
                nuevas.append(f)
            else:
                perdidas += 1
            if n % 10 == 0:
                emitir("paso", texto=f"{len(filas) + n} de {len(filas) + len(faltan)}")
    aviso = f"Spotify no ha dejado leer {perdidas} de las {total} canciones. Vuelve a pegar el enlace más tarde." if perdidas else ""
    return filas + nuevas, aviso or (f"La lista tiene {total} canciones; se leen las {MAX_LISTA} primeras." if total > MAX_LISTA else "")


def spotify(tipo, sid):
    """(nombre, filas, aviso)."""
    try:
        estado = pagina_spotify(tipo, sid)
        e = estado["data"]["entity"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Aviso("Spotify no deja ver ese enlace. Comprueba que la lista sea pública.")
    aviso = ""
    if tipo == "track":
        filas = [(", ".join(a["name"] for a in e.get("artists") or []), e.get("name") or e.get("title"), e.get("duration"))]
    else:
        filas = [(t.get("subtitle"), t.get("title"), t.get("duration")) for t in e.get("trackList") or []]
        if tipo == "playlist" and len(filas) >= 100:
            filas, aviso = resto_spotify(estado, sid, filas)
    filas = [(a.replace("\u00a0", " ").split(",")[0], t, (d or 0) / 1000) for a, t, d in filas if a and t]
    return e.get("name") or "", filas, aviso


# lo que YouTube añade al título y no es la canción
SOBRA = re.compile(r"[(\[][^)\]]*\b(official|oficial|video|vídeo|videoclip|audio|lyrics?|letra|visuali[sz]er|remaster(ed|izado)?|hd|hq|4k|mv|m/v)\b[^)\]]*[)\]]", re.I)


def youtube(url):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    try:
        with redirect_stdout(sys.stderr), YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "playlistend": MAX_LISTA}) as y:
            i = y.extract_info(url, download=False)
    except DownloadError as e:
        print(e, file=sys.stderr)
        raise Aviso("YouTube no deja ver esa lista. Comprueba que no sea privada.")
    filas = []
    for v in i["entries"] if "entries" in i else [i]:
        if not v or not v.get("title") or not v.get("duration"):  # privados y borrados
            continue
        canal = re.sub(r"( - Topic|VEVO|\s+Oficial|\s+Official)$", "", v.get("channel") or "").strip()
        titulo = re.sub(r"\s+", " ", SOBRA.sub(" ", v["title"])).split(" | ")[0].strip(" -–—")
        partes = re.split(r"\s+[-–—]\s+", titulo, maxsplit=1)
        artista, nombre = partes if len(partes) == 2 else (canal, titulo)
        if artista and nombre:
            filas.append((artista, nombre, v["duration"]))
    return i.get("title") or "", filas, ""


def en_catalogo(artista, titulo, duracion=0):
    corto = re.split(r"\s+-\s+|\s*[(\[]", titulo)[0] or titulo
    try:
        for t in deezer("search", q=f"{artista} {corto}", limit=5)["data"]:
            if L.same_title(t["title"], corto) and L.same_artist(t["artist"]["name"], artista) and (not duracion or abs(t["duration"] - duracion) <= 90):
                return cancion(t)
    except Aviso:
        pass
    return None


def casar(filas):
    """Cada fila, con su portada, disco y duración del catálogo. Las que no estén se quedan como vienen: no se pierde ninguna."""
    hechas = 0
    out = []
    with ThreadPoolExecutor(4) as pool:
        for (artista, titulo, dur), c in zip(filas, pool.map(lambda f: en_catalogo(*f), filas)):
            out.append(c or cancion({"artist": {"name": artista}, "title": titulo, "duration": round(dur)}))
            hechas += 1
            if hechas % 10 == 0:
                emitir("paso", texto=f"{hechas} de {len(filas)}")
    return out


def deezer_lista(num):
    d = deezer(f"playlist/{num}")
    canciones, total = [], min(d.get("nb_tracks") or 0, MAX_LISTA)
    for desde in range(0, total, 100):
        canciones += [cancion(t) for t in deezer(f"playlist/{num}/tracks", index=desde, limit=100)["data"]]
        emitir("paso", texto=f"{len(canciones)} de {total}")
    return d.get("title") or "", canciones


def lista(ref):
    aviso = nombre = ""
    m = re.fullmatch(r"(artista|lista):(\d+)", ref)
    if m and m[1] == "artista":
        canciones = [cancion(t) for t in deezer(f"artist/{m[2]}/top", limit=25)["data"]]
    elif m:
        nombre, canciones = deezer_lista(m[2])
    else:
        ref = ref if "://" in ref else f"https://{ref}"
        u = urllib.parse.urlparse(ref)
        host = re.sub(r"^(www|m|music)\.", "", u.hostname or "")
        if host == "link.deezer.com":  # enlace corto de «Compartir»
            try:
                with urllib.request.urlopen(urllib.request.Request(ref, headers=NAVEGADOR), timeout=10) as r:
                    u = urllib.parse.urlparse(r.url)
                    host = (u.hostname or "").removeprefix("www.")
            except OSError:
                raise Aviso("No he podido abrir ese enlace. Prueba con el enlace largo.")
        dz = re.search(r"/(playlist|album|track)/(\d+)", u.path) if host == "deezer.com" else None
        sp = re.search(r"/(playlist|album|track)/([A-Za-z0-9]{10,40})", u.path) if host == "open.spotify.com" else None
        q = urllib.parse.parse_qs(u.query)
        pl = q.get("list", [""])[0]
        vid = q.get("v", [""])[0] or (u.path.strip("/") if host == "youtu.be" else "")
        yt = None
        # del enlace solo se usan los identificadores. WL y LL (ver más tarde, me gusta) son privadas; las RD son mezclas sin fin
        if host in ("youtube.com", "youtu.be"):
            if re.fullmatch(r"[\w-]{10,80}", pl) and not pl.startswith("RD"):
                yt = f"https://www.youtube.com/playlist?list={pl}"
            elif re.fullmatch(r"[\w-]{11}", vid):
                yt = f"https://www.youtube.com/watch?v={vid}"
        if dz and dz[1] == "playlist":
            nombre, canciones = deezer_lista(dz[2])
        elif dz:
            d = deezer(f"{dz[1]}/{dz[2]}")
            nombre = d.get("title") or ""
            canciones = [cancion(d)] if dz[1] == "track" else [cancion(t, d) for t in d["tracks"]["data"]]
        elif sp or yt:
            nombre, filas, aviso = spotify(*sp.groups()) if sp else youtube(yt)
            canciones = casar(filas[:MAX_LISTA])
        else:
            raise Aviso("Pega un enlace de Spotify, Deezer o YouTube: una lista, un disco o una canción.")
    if not canciones:
        raise Aviso("No he encontrado canciones ahí.")
    emitir("hecho", nombre=nombre, canciones=unicas(canciones), aviso=aviso)


COLUMNAS = {
    "titulo": ("track name", "title", "track", "song", "song name", "name", "titulo", "cancion", "nombre de la cancion"),
    "artista": ("artist name(s)", "artist name", "artist", "artists", "artist names", "artista", "artistas", "nombre del artista"),
    "ms": ("duration (ms)", "track duration (ms)", "duration ms", "duration_ms"),
}


def de_csv():
    """Una lista en CSV (Exportify, TuneMyMusic, Soundiiz), por la entrada. Así entran enteras las de Spotify de más de 100."""
    texto = sys.stdin.read().lstrip("\ufeff")
    cabecera = texto.split("\n", 1)[0]
    filas = csv.reader(io.StringIO(texto, newline=""), delimiter=max(",;\t", key=cabecera.count))
    plana = lambda s: unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().strip().lower()  # noqa: E731
    try:
        nombres = [plana(x) for x in next(filas, [])]
        donde = {k: next((nombres.index(v) for v in vs if v in nombres), None) for k, vs in COLUMNAS.items()}
        if donde["titulo"] is None or donde["artista"] is None:
            raise Aviso("Ese archivo no parece una lista de canciones: faltan las columnas de título y artista.")
        halladas = []
        for f in filas:
            de = lambda k: f[donde[k]].strip() if donde[k] is not None and donde[k] < len(f) else ""  # noqa: B023, E731
            titulo, artista = de("titulo"), re.split(r"\s*[;,]\s*", de("artista"))[0]
            if titulo and artista:
                halladas.append((artista, titulo, int(de("ms")) / 1000 if de("ms").isdigit() else 0))
    except csv.Error:
        raise Aviso("No puedo leer ese archivo. Comprueba que sea un CSV.")
    if not halladas:
        raise Aviso("Ese archivo no tiene canciones.")
    aviso = f"El archivo tiene {len(halladas)} canciones; se leen las {MAX_LISTA} primeras." if len(halladas) > MAX_LISTA else ""
    emitir("hecho", nombre="", canciones=unicas(casar(halladas[:MAX_LISTA])), aviso=aviso)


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
                with YoutubeDL({**comun, "format": "140/bestaudio/best", "outtmpl": f"{destino}.%(ext)s"}) as y:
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


def a_m4a(crudo, salida):
    """El m4a de YouTube ya vale: se copia tal cual y solo se mide su volumen. Convertir costaba 6 s por canción.
    Devuelve los dB que hay que darle al reproducir para que todas suenen igual, sin pasarse del máximo."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name,profile,sample_rate,channels", "-of", "json", str(crudo)],
                       capture_output=True, text=True)
    p = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    vale = (p.get("codec_name"), p.get("profile"), p.get("sample_rate"), p.get("channels")) == ("aac", "LC", "44100", 2)
    ffmpeg("-i", str(crudo), *(["-vn", "-c:a", "copy", "-movflags", "+faststart", "-map_metadata", "-1"] if vale else AAC), str(salida))
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(salida), "-af", "ebur128=peak=sample:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True)
    volumen, pico = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    return round(max(-20.0, min(-14 - float(volumen[-1]), 12.0, -1 - float(pico[-1]))), 2) if volumen and pico else 0.0


def terminar(c, d, letra, ano, capas, ganancia=0.0):
    escribir(d / "letra.json", letra)
    con_tiempo = bool(letra) and all(l["t"] is not None for l in letra)
    meta = {"id": c["id"], "artista": c["artista"], "titulo": c["titulo"], "disco": c.get("disco") or "", "ano": ano, "duracion": segundos(d / "audio.m4a"),
            "letra": "tiempos" if con_tiempo else "texto" if letra else "no", "capas": capas, "ganancia": ganancia, "portada": (d / "portada.jpg").exists(), "rev": int(time.time() * 1000)}
    escribir(d / "meta.json", meta)
    emitir("hecho", cancion=meta)


def segundos(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True)
    return round(float(r.stdout.strip() or 0), 2)


def preparar(carpeta):
    c, d = json.load(sys.stdin), Path(carpeta)
    d.mkdir(parents=True, exist_ok=True)
    emitir("paso", texto="Descargando")
    with ThreadPoolExecutor(2) as pool:  # la letra y la portada, mientras baja
        letra = pool.submit(L.buscar_letra, c["artista"], c["titulo"], c.get("disco") or "", c["duracion"])
        ano = pool.submit(portada_y_ano, c, d)
        crudo = descargar(c, d / "crudo")
        ganancia = a_m4a(crudo, d / "audio.m4a")
        crudo.unlink()
        emitir("paso", texto="Buscando la letra")
        terminar(c, d, frases(letra.result()), ano.result(), False, ganancia)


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
    ordenes = {"buscar": buscar, "lista": lista, "csv": de_csv, "preparar": preparar, "karaoke": karaoke}
    try:
        ordenes[sys.argv[1]](*sys.argv[2:])
    except Aviso as e:
        emitir("error", texto=str(e))
    except Exception as e:  # noqa: BLE001 - cualquier fallo llega a la pantalla, y el detalle al registro
        import traceback

        traceback.print_exc()
        emitir("error", texto="Algo ha fallado al preparar la canción." if sys.argv[1] in ("preparar", "karaoke") else "No he podido completar la búsqueda.")
