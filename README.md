# Tres Décimas

Un juego de adivinar canciones, en el PC y en el móvil. En lo más fácil oyes 10 segundos con la letra delante. En lo más difícil, 0,3 segundos.

![Pantalla de juego](docs/img/jugar.png)

## Modos

| Modo | Qué tienes |
|---|---|
| Fragmento | Un trozo de cualquier parte de la canción |
| Escalera | Empiezas con 0,3 s y pides más si hace falta; cada peldaño quita puntos |
| Al revés | El trozo suena del final al principio |
| Por capas | Primero la música sola; la voz, si la pides |
| Letra | Un trozo de la letra, sin el título |
| Completa | Una frase con huecos, o el verso siguiente |
| Portada | La portada del disco, que se enfoca poco a poco |
| Pistas | Año, disco, artista, iniciales… |

Los niveles van de 10 s con letra a 0,3 s: 10 · 6 · 4 · 2 · 1 · 0,5 · 0,3. Hasta 4 s se elige entre cuatro respuestas; después se escribe. Se juega en solitario, con marcas, o en grupo por turnos (de 2 a 8) en el mismo dispositivo.

## Instalar

**PC (Linux).** Hacen falta Rust, Node, [uv](https://docs.astral.sh/uv), ffmpeg y [lo que pide Tauri](https://v2.tauri.app/start/prerequisites/).

```sh
./instalar.sh
```

**Android.** El APK se compila en cada cambio: entra en [Actions](../../actions/workflows/compilar.yml), abre la última ejecución y baja `tres-decimas-android`.

## Canciones

En el PC, en «Canciones», busca una canción, un artista o una lista, o pega el enlace de una lista entera de Spotify, Deezer o YouTube (hasta 1000 canciones; Spotify solo enseña las 100 primeras; para más, importa el CSV de [Exportify](https://exportify.net)). El PC descarga cada canción y busca su letra. Para llevarlas al móvil, activa «Compartir» en «Móvil» y escribe en el teléfono la dirección y el código. La copia va por la wifi de casa; después se juega sin conexión.

La aplicación no trae ninguna canción ni letra. Úsala con música a la que tengas derecho y respeta las condiciones de cada servicio.

## Cómo está hecho

- `src/`: la interfaz, en Svelte 5. Las reglas están en `src/lib/juego.ts`, sin pantalla ni red.
- `src-tauri/`: biblioteca, cola, cortes de audio y copia por wifi. El audio se descodifica en Rust, así que 0,3 s son 0,3 s en cualquier dispositivo.
- `motor/`: catálogo (Deezer), letras (LRCLIB y otras fuentes) y descarga (yt-dlp). Lo lanza `uv`, solo en el PC.
- Datos: `/data/tres-decimas` si existe un disco en `/data`; si no, la carpeta de datos del usuario. Se cambia con `TRES_DECIMAS_DATOS`.
- «Por capas» necesita la voz separada: importa las canciones de otra app, Karaoke, si están en `KARAOKE_DATA`.

```sh
npm install
npx tauri dev                        # la app
npm run dev                          # solo la interfaz, con canciones inventadas
npm test && npm run check            # reglas y tipos
(cd src-tauri && cargo test)         # audio, ficheros y copia por wifi
```
