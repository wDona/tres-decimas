/** Canciones inventadas para trabajar en la interfaz sin la app de escritorio. No entra en la versión final. */
import type { Estado } from './api.ts';
import type { Cancion } from './juego.ts';

const DATOS = [
  ['Pato de goma', 'Los Jabones', 'Espuma', 1994], ['Tranvía nocturno', 'Marta Cobre', 'Última parada', 2008], ['Se me quema el arroz', 'Trío Sartén', 'Sofrito', 2016],
  ['Paraguas prestado', 'Marta Cobre', 'Abril', 2011], ['Ascensor al sótano', 'Planta Baja', 'Portería', 2020], ['Domingo sin pilas', 'Relojería', 'Tic', 1987],
  ['Calcetín desparejado con un título larguísimo que no cabe en una línea', 'Orquesta Lavadora de Largo Recorrido', 'Centrifugado', 2003], ['Miga', 'Pan de Ayer', 'Horno', 2023],
] as const;
const canciones: Cancion[] = DATOS.map(([titulo, artista, disco, ano], i) => ({
  id: `demo-${i}`, titulo, artista, disco, ano, duracion: 170 + i * 9, letra: i === 7 ? 'no' : i === 5 ? 'texto' : 'tiempos', capas: i < 5, portada: true, rev: 8 - i,
}));
const FRASES = ['Subo la calle con los zapatos mojados', 'nadie me espera en el portal', 'guardo tu nombre en el bolsillo roto', 'y se me cae al caminar', 'Dime si queda café', 'dime si apagas la luz', 'que yo me quedo contando baldosas', 'hasta que vuelvas tú'];
const vacio = new URLSearchParams(location.search).has('vacio'), movil = new URLSearchParams(location.search).has('movil');
const estado: Estado = {
  movil, canciones: vacio ? [] : canciones, karaoke: 3,
  cola: vacio || movil ? [] : [{ id: 'x', titulo: 'Farola fundida', artista: 'Barrio', estado: 'marcha', paso: 'Descargando' }, { id: 'y', titulo: 'Grifo', artista: 'Goteo', estado: 'espera', paso: '' }, { id: 'z', titulo: 'Eco', artista: 'Pasillo', estado: 'fallo', paso: 'No encuentro esta canción en YouTube con la misma duración.' }],
  compartir: movil ? undefined : { activo: true, codigo: 'K7MPQ4', direccion: '192.168.1.20', bloqueado: false },
};

async function dibujo(id: string) {
  const i = Number(id.split('-')[1]), c = document.createElement('canvas'), g = c.getContext('2d')!;
  c.width = c.height = 300;
  g.fillStyle = `hsl(${i * 47} 60% 45%)`;
  g.fillRect(0, 0, 300, 300);
  g.fillStyle = `hsl(${i * 47 + 160} 70% 70%)`;
  g.beginPath();
  g.arc(90 + i * 16, 150, 80, 0, 7);
  g.fill();
  g.fillRect(180, 30 + i * 20, 90, 90);
  return new Promise<ArrayBuffer>((r) => c.toBlob(async (b) => r(await b!.arrayBuffer()), 'image/jpeg'));
}

export async function demo(orden: string, a: Record<string, unknown> = {}): Promise<unknown> {
  if (orden === 'estado') return structuredClone(estado);
  if (orden === 'letra') return FRASES.map((texto, i) => ({ t: 10 + i * 4, texto }));
  if (orden === 'portada') return dibujo(String(a.id));
  if (orden === 'sitio') return 12;
  if (orden === 'clip') {
    const n = Math.round(Number(a.segundos) * 44100), m = new Int16Array(n * 2);
    for (let i = 0; i < n; i++) m[i * 2] = m[i * 2 + 1] = Math.sin((i / 44100) * 6.283 * [262, 330, 392, 523][Math.floor(i / 11025) % 4]) * 6000;
    return m.buffer;
  }
  const halladas = canciones.map((c, i) => ({ ...c, portada: '', id: i < 3 ? c.id : `nueva-${i}` }));
  if (orden === 'buscar') return { canciones: halladas, artistas: [{ ref: 'artista:1', nombre: 'Marta Cobre', imagen: '' }], listas: [{ ref: 'lista:1', nombre: 'Verano en la cocina', imagen: '', n: 40 }] };
  if (orden === 'lista' || orden === 'lista_csv') return { nombre: 'Verano en la cocina', canciones: halladas, aviso: '' };
  if (orden === 'anadir') return (a.canciones as unknown[]).length;
  if (orden === 'copiar_del_pc') throw 'El código no coincide con el del PC.';
  return null;
}
