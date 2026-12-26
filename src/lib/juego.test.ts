import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as J from './juego.ts';

const c = (id: string, titulo: string, artista = 'Nadie', mas: Partial<J.Cancion> = {}): J.Cancion =>
  ({ id, titulo, artista, disco: '', ano: 0, duracion: 200, letra: 'tiempos', capas: false, portada: false, rev: 1, ...mas });
const frases = ['Mi barco de papel', 'cruza la bañera azul', 'y el pato mira', 'desde la toalla gris', 'Barco sin timón', 'vuelve a casa pronto'].map((texto, i) => ({ t: i * 4, texto }));

test('respuestas escritas', () => {
  const x = c('a', 'Déjà Vu (feat. Alguien) - Remastered 2011', 'Los Ñus');
  for (const [dicho, vale] of [['deja vu', true], ['DEJA BU', true], ['los ñus deja vu', true], ['Déjà vu - Los Ñus', true], ['', false], ['los nus', false], ['vu', false], ['otra cosa', false]] as const)
    assert.equal(J.acierta(dicho, x), vale, dicho);
  assert.equal(J.acierta('77', c('b', '7')), false); // los títulos cortos, exactos
  assert.equal(J.acierta('東京', c('d', '東京')), true);
  assert.equal(J.acierta('', c('e', '???')), false);
  assert.equal(J.acierta('Metallica', c('f', 'Metallica', 'Metallica')), true);
});

test('repetir la escucha resta hasta la mitad', () => {
  assert.deepEqual([0, 1, 4, 5, 6, 99].map((n) => J.puntos(8, J.gastoRepetir(n))), [800, 720, 480, 400, 400, 400]);
  assert.equal(J.puntos(8, 2 + J.gastoRepetir(99)), 200); // con fallos, el mínimo de siempre
});

test('artista de consuelo', () => {
  const x = c('a', 'Sol', 'Simon & Garfunkel');
  for (const [dicho, vale] of [['simon y garfunkel', true], ['Garfunkel', true], ['garfunkell', true], ['sol', false], ['', false], ['&', false]] as const) assert.equal(J.aciertaArtista(dicho, x), vale, dicho);
  assert.equal(J.puntosArtista(J.puntos(8, 0)), 160);
  for (let n = 1; n <= 8; n++) assert.ok(J.puntosArtista(J.puntos(n, 0)) < J.puntos(n, 9)); // nunca más que acertar la canción
});

test('repetidas al añadir', () => {
  const k = (titulo: string) => J.clave({ artista: 'Ana', titulo });
  for (const t of ['Sol (Remastered 2011)', 'Sol - 2011 Remaster', 'SOL [feat. Leo]', 'Sol feat. Leo', 'Sol (feat. Leo) (2009 Remastered Version)']) assert.equal(k(t), k('Sol'), t);
  for (const t of ['Sol (Live)', 'Sol - Live', 'Sol (Leo Remix)', 'Sol 2', 'Sol (feat. Leo) [Leo Remix]']) assert.notEqual(k(t), k('Sol'), t);
});

test('opciones: cuatro distintas y siempre la buena', () => {
  const todas = [c('1', 'Uno'), c('2', 'uno (Live)'), c('3', 'Dos'), c('4', 'Tres'), c('5', 'Cuatro')];
  for (let i = 0; i < 50; i++) {
    const o = J.opciones(todas[0], todas);
    assert.equal(o.length, 4);
    assert.ok(o.includes(todas[0]) && !o.includes(todas[1]));
  }
});

test('la letra no canta el título', () => {
  const x = c('a', 'Barco');
  for (let n = 1; n <= 8; n++)
    for (let i = 0; i < 60; i++) {
      const g = J.trozoDeLetra(frases, x, n);
      assert.ok(!g.some((t) => / barco /i.test(` ${t} `)), `${n}: ${g}`);
      assert.equal(g.length, J.cuantasLineas(n) || 1);
    }
  assert.deepEqual(J.trozoDeLetra([{ t: null, texto: 'Barco' }], x, 1), ['•••']);
});

test('completa la frase', () => {
  for (let n = 1; n <= 8; n++)
    for (let i = 0; i < 60; i++) {
      const r = J.retoCompleta(frases, n)!;
      assert.ok(J.completaBien(r, r.faltan));
      assert.ok(!J.completaBien(r, r.faltan.map(() => 'zzzzz')));
      assert.equal(r.trozos.filter((t) => t === null).length, r.faltan.length);
      if (n <= 4) assert.ok(r.opciones.length === 4 && r.opciones.includes(r.faltan[0].toLowerCase()));
    }
  assert.equal(J.retoCompleta([{ t: null, texto: 'La' }], 3), null);
});

test('frases que suenan en el trozo', () => {
  assert.deepEqual(J.frasesEntre(frases, 4, 10), frases.slice(1, 3).map((f) => f.texto));
  assert.deepEqual(J.frasesEntre(frases, 6, 9), frases.slice(1, 3).map((f) => f.texto));
  assert.deepEqual(J.frasesEntre([{ t: null, texto: 'x' }], 0, 9), []);
});

test('pistas y puntos', () => {
  const x = c('a', 'Sol', 'Ana Luz', { ano: 1999, disco: 'Sol y sombra' });
  assert.ok(!J.pistas(x, 1).some((p) => p.que === 'Disco')); // el disco diría el título
  assert.equal(J.pistas({ ...x, disco: 'Luna' }, 8).length, 1);
  for (const [n, g, p] of [[8, 0, 800], [1, 0, 100], [8, 3, 200], [8, 9, 200], [4, 1, 300]]) assert.equal(J.puntos(n, g), p);
  assert.equal(J.puntosEscalera(0), 800);
  assert.equal(J.puntosEscalera(7), 100);
  const m = (media: number) => ({ media, aciertos: 1, rondas: 5, fecha: 0 });
  assert.ok(J.mejora(m(1)) && !J.mejora(m(0)) && !J.mejora(m(5), m(5)) && J.mejora(m(6), m(5)));
});

test('signos sueltos y letras sin espacios', () => {
  assert.equal(J.pistas(c('a', 'Mrs. Robinson', 'Simon & Garfunkel'), 1).find((p) => p.que === 'Iniciales del artista')!.dice, 'S····  G········');
  const jp = ['夜の街を歩いている', '君の声が聞こえない', '東京の空は青い'].map((texto) => ({ t: null, texto })), x = c('j', '東京');
  for (let i = 0; i < 30; i++) {
    assert.ok(!J.trozoDeLetra(jp, x, 8).join().includes('東京'));
    for (const n of [2, 5, 6, 7, 8]) {
      const r = J.retoCompleta(jp, n)!;
      assert.ok(J.completaBien(r, r.faltan));
    }
  }
});

test('ningún modo repite dificultad', () => {
  for (const m of Object.keys(J.MODOS) as J.Modo[]) {
    const v = J.nivelesDe(m).map((x) => J.nombreNivel(m, x.n));
    assert.equal(new Set(v).size, v.length, `${m}: ${v}`);
    for (let n = 1; n <= 8; n++) assert.ok(J.nivelesDe(m).some((x) => x.n === J.ajustarNivel(m, n)));
  }
});

test('salen antes las menos oídas', () => {
  const todas = ['a', 'b', 'c'].map((i) => c(i, i));
  assert.deepEqual(J.elegirCanciones(todas, 'fragmento', 2, { a: 3, b: 1 }).map((x) => x.id), ['c', 'b']);
  assert.equal(J.elegirCanciones(todas, 'capas', 5, {}).length, 0);
});
