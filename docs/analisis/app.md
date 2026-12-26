# 🎵 Tres Décimas

## 👥 Dispositivo × acciones

| Acción | Móvil | PC |
|---|:-:|:-:|
| Añadir canciones | ❌ | ✅ |
| Borrar canción | ✅ | ✅ |
| Compartir | ❌ | ✅ con código |
| Copiar del PC | ✅ | ❌ |
| Jugar | ✅ sin conexión | ✅ |

## 🔄 Canción en la cola

```mermaid
stateDiagram-v2
  [*] --> Espera
  Espera --> Marcha
  Espera --> Quitada
  Fallo --> Espera
  Fallo --> Quitada
  Marcha --> Fallo
  Marcha --> Lista
  Marcha --> Quitada
```

## 📏 Datos y límites

| Campo | ✅ | ⚠️ Límite | ❌ |
|---|---|---|---|
| Canciones para jugar | 4 o más | 4 ✅ · 3 ❌ | — |
| Canciones por lista | 1-1000 | se leen las 1000 primeras, con aviso | privada |
| Códigos equivocados | 0-19 | 20 bloquea | — |
| Escuchas por ronda | sin límite | restan las 5 primeras repeticiones | — |
| Intentos escribiendo | 1-3 | 3 ✅ · 4 ❌ | — |
| Personas en grupo | 2-8 | 8 ✅ · 9 ❌ | nombres iguales |

## 🏆 Puntos

| Caso | Puntos |
|---|---|
| Ayuda o fallo | −25 % |
| Repetir la escucha | −10 %, hasta −50 % · Escalera, 0 |
| Solo el artista, escribiendo | 20 % de lo que valía, sin gastar intento |
| Escalera | 800 − 100 por peldaño |
| Mínimo al acertar | 25 % |
| Nivel n | n × 100 |
