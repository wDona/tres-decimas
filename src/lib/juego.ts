/** Reglas del juego. Sin pantalla ni red: todo lo que se puede comprobar está aquí. */

export type Cancion = {
  id: string; artista: string; titulo: string; disco: string; ano: number; duracion: number;
  letra: 'tiempos' | 'texto' | 'no'; capas: boolean; ganancia?: number; portada: boolean; rev: number;
};
export type Frase = { t: number | null; texto: string };
export type Modo = 'fragmento' | 'escalera' | 'reves' | 'capas' | 'letra' | 'completa' | 'portada' | 'pistas';
export type Azar = () => number;

/** Del más fácil al más difícil. `s`: segundos que se oyen. */
export const NIVELES = [
  { n: 1, s: 10, nombre: '10 s + letra' },
  { n: 2, s: 10, nombre: '10 s' },
  { n: 3, s: 6, nombre: '6 s' },
  { n: 4, s: 4, nombre: '4 s' },
  { n: 5, s: 2, nombre: '2 s' },
  { n: 6, s: 1, nombre: '1 s' },
  { n: 7, s: 0.5, nombre: '0,5 s' },
  { n: 8, s: 0.3, nombre: '0,3 s' },
] as const;

const LINEAS = [4, 3, 2, 2, 1, 0, 0, 0]; // «Letra»: frases enteras…
const PALABRAS = [0, 0, 0, 0, 0, 6, 4, 3]; // …y desde el nivel 6, solo unas palabras
const HUECOS = [1, 1, 1, 1, 1, 2, 3, 0]; // «Completa»: palabras que faltan. En el 8, la frase siguiente entera
const PISTAS = [6, 6, 5, 5, 4, 3, 2, 1];
const ENFOQUE = [7, 6, 5, 5, 4, 4, 3, 2]; // «Portada»: hasta qué paso de PIXELES se enfoca
export const PIXELES = [3, 5, 8, 12, 18, 28, 48, 96];

export const cuantasLineas = (n: number) => LINEAS[n - 1];
export const cuantasPistas = (n: number) => PISTAS[n - 1];
export const topeEnfoque = (n: number) => ENFOQUE[n - 1];

/** Los niveles que cambian algo en cada modo: con seis pistas no hay ocho dificultades. */
const PROPIOS: Partial<Record<Modo, number[]>> = { letra: [1, 2, 3, 5, 6, 7, 8], completa: [2, 5, 6, 7, 8], portada: [1, 2, 3, 5, 7, 8], pistas: [1, 3, 5, 6, 7, 8] };
export const nivelesDe = (modo: Modo) => NIVELES.filter((v) => PROPIOS[modo]?.includes(v.n) ?? true);
/** El mismo nivel, o el siguiente más difícil que tenga ese modo. */
export const ajustarNivel = (modo: Modo, n: number) => (nivelesDe(modo).find((v) => v.n >= n) ?? NIVELES[7]).n;

/** Lo que pide cada nivel en los modos que no se miden en segundos. */
export function nombreNivel(modo: Modo, n: number): string {
  if (modo === 'letra') return LINEAS[n - 1] ? plural(LINEAS[n - 1], 'frase', 'frases') : `${PALABRAS[n - 1]} palabras`;
  if (modo === 'completa') return n === 2 ? 'Elegir palabra' : HUECOS[n - 1] ? plural(HUECOS[n - 1], 'hueco', 'huecos') : 'Verso';
  if (modo === 'pistas') return plural(PISTAS[n - 1], 'pista', 'pistas');
  if (modo === 'portada') return `${PIXELES[ENFOQUE[n - 1]]} píxeles`;
  if (n === 1 && modo === 'reves') return '10 s + letra';
  return NIVELES[n - 1].nombre;
}
export const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`;

/** Hasta el nivel 4 se elige entre cuatro; desde el 5 se escribe. */
export const seElige = (modo: Modo, n: number) => modo !== 'escalera' && n <= 4;

export const MODOS: Record<Modo, { nombre: string; que: string; vale: (c: Cancion) => boolean; falta: string }> = {
  fragmento: { nombre: 'Fragmento', que: 'Oyes un trozo de cualquier parte', vale: () => true, falta: '' },
  escalera: { nombre: 'Escalera', que: 'Empiezas con 0,3 s y pides más si hace falta', vale: () => true, falta: '' },
  reves: { nombre: 'Al revés', que: 'El trozo suena del final al principio', vale: () => true, falta: '' },
  capas: { nombre: 'Por capas', que: 'Primero la música sola, luego entra la voz', vale: (c) => c.capas, falta: 'con la voz separada, importadas de Karaoke' },
  letra: { nombre: 'Letra', que: 'Lees un trozo de la letra', vale: (c) => c.letra !== 'no', falta: 'con letra' },
  completa: { nombre: 'Completa', que: 'Dices lo que falta en la frase', vale: (c) => c.letra !== 'no', falta: 'con letra' },
  portada: { nombre: 'Portada', que: 'La portada se enfoca poco a poco', vale: (c) => c.portada, falta: 'con portada' },
  pistas: { nombre: 'Pistas', que: 'Año, disco, artista, iniciales…', vale: () => true, falta: '' },
};
export const MIN_CANCIONES = 4;

// ---------------------------------------------------------------- texto

/** Sin mayúsculas, acentos ni signos, en cualquier alfabeto. */
export const plano = (s: string) =>
  s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '').normalize('NFKC').replace(/&/g, ' y ').replace(/['’`´]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

export function parecido(a: string, b: string): number {
  if (a === b) return 1;
  if (!a || !b) return 0;
  let fila = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const nueva = [i];
    for (let j = 1; j <= b.length; j++) nueva[j] = Math.min(fila[j] + 1, nueva[j - 1] + 1, fila[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    fila = nueva;
  }
  return 1 - fila[b.length] / Math.max(a.length, b.length);
}

/** Título sin «(feat. …)», «- Remastered 2011» y demás. */
export const tituloCorto = (t: string) => t.replace(/\s*[([].*$/, '').replace(/\s+-\s+.*$/, '').replace(/\s+(feat|ft)\.?\s.*$/i, '').trim() || t;

const igual = (dicho: string, bueno: string, minimo = 0.8) => !!dicho && (dicho === bueno || (bueno.length >= 5 && parecido(dicho, bueno) >= minimo));

/** Vale el título con alguna errata, con o sin la coletilla, y con el artista delante o detrás. */
export function acierta(texto: string, c: Cancion): boolean {
  const dicho = plano(texto), artista = plano(c.artista);
  const sinArtista = plano(` ${dicho} `.replace(` ${artista} `, ' '));
  return [plano(c.titulo), plano(tituloCorto(c.titulo))].some((t) => igual(dicho, t) || (artista !== t && igual(sinArtista, t)));
}

/** El artista entero o, si son varios, cualquiera de ellos. */
export const aciertaArtista = (texto: string, c: Cancion) =>
  [c.artista, ...c.artista.split(/\s*[,&/]\s*|\s+(?:feat|ft)\.?\s+|\s+[xy]\s+/i)].some((a) => igual(plano(texto), plano(a)));

/** Para no añadir dos veces la misma: un remaster o un «feat.» no la hacen otra; un directo o un remix, sí. */
export const clave = (c: { artista: string; titulo: string }) =>
  `${plano(c.artista)}|${plano(c.titulo.replace(/\s*[([]\s*(feat|ft|with|con)\b[^)\]]*[)\]]/gi, '').replace(/\s*[([][^)\]]*\bremaster[^)\]]*[)\]]/gi, '').replace(/\s+-\s+[^-]*\bremaster.*$/i, '').replace(/\s+(feat|ft)\.?\s[^([]*$/i, '')) || plano(c.titulo)}`;

export const mismaCancion = (a: Cancion, b: Cancion) => plano(tituloCorto(a.titulo)) === plano(tituloCorto(b.titulo));

export function sugerencias(texto: string, todas: Cancion[], max = 5): Cancion[] {
  const q = plano(texto);
  if (q.length < 2) return [];
  const nota = (c: Cancion) => {
    const t = plano(c.titulo), a = plano(c.artista);
    return t.startsWith(q) ? 0 : ` ${t}`.includes(` ${q}`) ? 1 : ` ${a}`.includes(` ${q}`) ? 2 : `${t} ${a}`.includes(q) ? 3 : 9;
  };
  return todas.map((c) => [nota(c), c] as const).filter(([n]) => n < 9).sort((a, b) => a[0] - b[0] || a[1].titulo.localeCompare(b[1].titulo)).slice(0, max).map(([, c]) => c);
}

// ---------------------------------------------------------------- sorteos

export function barajar<T>(v: readonly T[], azar: Azar = Math.random): T[] {
  const a = [...v];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(azar() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}
const alguno = <T>(v: readonly T[], azar: Azar) => v[Math.floor(azar() * v.length)];

/** Las que menos han salido, primero; entre iguales, al azar. */
export const elegirCanciones = (todas: Cancion[], modo: Modo, n: number, veces: Record<string, number>, azar: Azar = Math.random) =>
  barajar(todas.filter(MODOS[modo].vale), azar).sort((a, b) => (veces[a.id] ?? 0) - (veces[b.id] ?? 0)).slice(0, n);

/** La buena y hasta tres más, ninguna con el mismo título. */
export function opciones(buena: Cancion, todas: Cancion[], azar: Azar = Math.random): Cancion[] {
  const salen = [buena];
  for (const c of barajar(todas, azar)) if (salen.length < 4 && !salen.some((x) => mismaCancion(x, c))) salen.push(c);
  return barajar(salen, azar);
}

// ---------------------------------------------------------------- letra

const SIN_ESPACIOS = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]/; // japonés y chino
/** Trozos de una frase, con sus signos pegados. */
const partir = (s: string): string[] =>
  SIN_ESPACIOS.test(s) ? [...new Intl.Segmenter('ja', { granularity: 'word' }).segment(s)].map((x) => x.segment).filter((x) => plano(x)) : s.split(/\s+/).filter(Boolean);
const pelada = (w: string) => w.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '');
const palabras = (s: string) => partir(s).filter(pelada);
const esLarga = (w: string) => plano(pelada(w)).length >= (SIN_ESPACIOS.test(w) ? 1 : 3);
const diceElTitulo = (texto: string, c: Cancion) => {
  const t = plano(tituloCorto(c.titulo));
  return SIN_ESPACIOS.test(t) ? plano(texto).includes(t) : ` ${plano(texto)} `.includes(` ${t} `);
};

/** Tapa el título cuando no hay forma de esquivarlo. */
export function tapar(texto: string, c: Cancion): string {
  if (SIN_ESPACIOS.test(c.titulo)) return texto.replaceAll(tituloCorto(c.titulo), '•••');
  const t = plano(tituloCorto(c.titulo)).split(' '), ps = texto.split(/\s+/);
  for (let i = 0; i + t.length <= ps.length; i++) if (t.every((w, k) => plano(ps[i + k]) === w)) for (let k = 0; k < t.length; k++) ps[i + k] = '•••';
  return ps.join(' ');
}

export function trozoDeLetra(frases: Frase[], c: Cancion, nivel: number, azar: Azar = Math.random): string[] {
  const n = LINEAS[nivel - 1] || 1, k = PALABRAS[nivel - 1];
  const textos = frases.map((f) => f.texto);
  const grupos = textos.map((_, i) => textos.slice(i, i + n)).filter((g) => g.length === n);
  const buenos = grupos.filter((g) => !g.some((t) => diceElTitulo(t, c)) && g.every((t) => palabras(t).length >= (k || 3)));
  const g = alguno(buenos.length ? buenos : grupos.length ? grupos : [textos], azar).map((t) => tapar(t, c));
  if (!k) return g;
  const ps = palabras(g[0]), i = Math.floor(azar() * (Math.max(0, ps.length - k) + 1));
  return [`… ${ps.slice(i, i + k).join(' ')} …`];
}

/** Las frases que suenan entre esos dos momentos, contando la que ya venía de antes. */
export function frasesEntre(frases: Frase[], de: number, a: number): string[] {
  return frases.filter((f, i) => f.t !== null && f.t < a && (frases[i + 1]?.t ?? f.t + 5) > de + 0.3).map((f) => f.texto);
}

export type Reto = { antes: string; trozos: (string | null)[]; faltan: string[]; opciones: string[]; entera: boolean };

export function retoCompleta(frases: Frase[], nivel: number, azar: Azar = Math.random): Reto | null {
  const huecos = HUECOS[nivel - 1], textos = frases.map((f) => f.texto);
  const largas = (t: string) => palabras(t).filter(esLarga);
  const validas = textos.map((t, i) => ({ t, antes: textos[i - 1] ?? '' }))
    .filter(({ t, antes }) => palabras(t).length >= 3 && (huecos ? largas(t).length >= huecos && palabras(t).length > huecos : antes && plano(antes) !== plano(t)));
  if (!validas.length) return null;
  const { t, antes } = alguno(validas, azar);
  if (!huecos) return { antes, trozos: [null], faltan: [t], opciones: [], entera: true };
  const ps = partir(t);
  const quitar = barajar(ps.map((w, i) => [w, i] as const).filter(([w]) => esLarga(w)), azar).slice(0, huecos).map(([, i]) => i).sort((a, b) => a - b);
  const faltan = quitar.map((i) => pelada(ps[i]));
  const otras: string[] = [];
  if (nivel <= 4)
    for (const w of barajar(textos.flatMap(largas).map(pelada), azar).sort((a, b) => Math.abs(a.length - faltan[0].length) - Math.abs(b.length - faltan[0].length)))
      if (otras.length < 3 && ![faltan[0], ...otras].some((x) => plano(x) === plano(w))) otras.push(w);
  const minus = (w: string) => w.toLowerCase();
  return { antes, trozos: ps.map((w, i) => (quitar.includes(i) ? null : w)), faltan, opciones: otras.length ? barajar([faltan[0], ...otras].map(minus), azar) : [], entera: false };
}

export const completaBien = (r: Reto, dichas: string[]) => r.faltan.every((f, i) => igual(plano(dichas[i] ?? ''), plano(f), r.entera ? 0.7 : 0.8));

// ---------------------------------------------------------------- pistas

const iniciales = (s: string) => palabras(s).map((w) => [...pelada(w)][0].toUpperCase() + '·'.repeat(Math.max(0, [...pelada(w)].length - 1))).join('  ');

/** De la que menos ayuda a la que más. Los niveles difíciles se quedan sin las últimas. */
export function pistas(c: Cancion, nivel: number): { que: string; dice: string }[] {
  const min = Math.floor(c.duracion / 60), seg = String(Math.floor(c.duracion % 60)).padStart(2, '0');
  const v = [
    { que: 'Dura', dice: `${min}:${seg}` },
    ...(c.ano ? [{ que: 'Año del disco', dice: String(c.ano) }] : []),
    ...(c.disco && !diceElTitulo(c.disco, c) ? [{ que: 'Disco', dice: c.disco }] : []),
    { que: 'Iniciales del artista', dice: iniciales(c.artista) },
    { que: 'Artista', dice: c.artista },
    { que: 'Iniciales del título', dice: iniciales(tituloCorto(c.titulo)) },
  ];
  return v.slice(0, Math.max(1, v.length - (6 - PISTAS[nivel - 1])));
}

// ---------------------------------------------------------------- puntos

export const INTENTOS = 3; // escribiendo; eligiendo, uno

/** Volver a oír no tiene límite: cada vez quita un 10 %, y desde la quinta ya no quita más. En cuartos, como lo demás gastado. */
export const TOPE_REPETIR = 5;
export const gastoRepetir = (repetidas: number) => Math.min(repetidas, TOPE_REPETIR) * 0.4;

/** Cada nivel vale 100 más. Cada ayuda o fallo quita un cuarto, y acertar siempre deja al menos otro. */
export const puntos = (nivel: number, gastado: number) => Math.round(nivel * 100 * Math.max(0.25, 1 - 0.25 * gastado));
/** Consuelo por decir el artista y no la canción: un quinto de lo que valía en ese momento. */
export const puntosArtista = (vale: number) => Math.round(vale / 5);
/** Escalera: peldaño 0 (0,3 s) vale 800 y cada uno que se sube quita 100. */
export const puntosEscalera = (peldano: number) => Math.max(100, 800 - 100 * peldano);

export type Marca = { media: number; aciertos: number; rondas: number; fecha: number };
/** Se compara la media por ronda: una partida corta y una larga valen igual. */
export const mejora = (nueva: Marca, vieja?: Marca) => nueva.media > 0 && (!vieja || nueva.media > vieja.media);
