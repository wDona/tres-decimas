# 2026-12-26 · Primera versión

<details><summary>📜 Historia</summary>

Juego de adivinar canciones escuchándolas un tiempo en cualquier parte, viendo un trozo de la letra o de más formas, con varias dificultades: la más difícil, 0,3 s; otra, 0,5 s; la más fácil, 10 s con letra a la vez. En Tauri v2, también para móvil. Con la letra de cualquier canción, sin sincronizar en vivo.
</details>

## ❓ Decisiones

| ID | | Tema | Decisión |
|---|:-:|---|---|
| R1 | 👤 | Modos de audio | Fragmento, Escalera, Al revés, Capas |
| R2 | 👤 | Modos sin audio | Letra, Completa, Portada, Pistas |
| R3 | 👤 | Audio | Canciones completas |
| R4 | 👤 | Jugadores | Solo y grupo local |
| D1 | 🤖 | Respuesta | Elegir hasta 4 s, después escribir |
| D2 | 🤖 | Canciones al móvil | Copia por wifi, con código |
| D3 | 🤖 | Letra con título | Se evita o se tapa |
| D4 | 🤖 | Marca | Media por canción, por modo y nivel |
| D5 | 🔄 | Volver a oír | Sin límite; −10 % cada vez, hasta −50 % |
| D6 | 🤖 | Reloj | ❌ Sin límite de tiempo |
| D7 | 🤖 | APK | Lo compila GitHub Actions |

## 🔎 Hallazgos

| Qué | Fuente |
|---|---|
| Capas que entran poco a poco | Bandle |
| Cuatro títulos como respuesta | SongPop |
| Muestras por IPC, sin códecs | Docs de Tauri y Symphonia |

## 🧩 Fases

### ✅ F1 · Canciones y juego en solitario
### ✅ F2 · Resto de modos
### ✅ F3 · Grupo
### ⏳ F4 · Móvil
- [x] Copia por wifi
- [x] APK en GitHub Actions
- [ ] Prueba en un móvil real

## ✔️ Comprobación

| Comando | ⏱️ | Frecuencia |
|---|---|---|
| `cargo test` | 5 s | 🟢 cada tarea |
| `npm run check` | 3 s | 🟢 cada tarea |
| `npm test` | 1 s | 🟢 cada tarea |

| Medida en la app | Pedido | Oído |
|---|---|---|
| Nivel 1 | 10 s | 10,00 s |
| Nivel 7 | 0,5 s | 0,50 s |
| Nivel 8 | 0,3 s | 0,30 s |

⚠️ Sin comprobar: sonido y copia en un Android real
