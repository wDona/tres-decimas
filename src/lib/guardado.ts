/** Lo que recuerda este dispositivo: marcas, nombres y última partida elegida. */
import type { Marca, Modo } from './juego.ts';

export type Ajustes = { modo: Modo; nivel: number; rondas: number; grupo: boolean; nombres: string[] };
type Todo = { ajustes: Ajustes; marcas: Record<string, Marca>; veces: Record<string, number>; pc: { direccion: string; codigo: string } };

const VACIO: Todo = { ajustes: { modo: 'fragmento', nivel: 2, rondas: 10, grupo: false, nombres: ['', ''] }, marcas: {}, veces: {}, pc: { direccion: '', codigo: '' } };

export function leer<K extends keyof Todo>(k: K): Todo[K] {
  try {
    const v = JSON.parse(localStorage.getItem(k) ?? 'null');
    return v ? { ...VACIO[k], ...v } : structuredClone(VACIO[k]);
  } catch {
    return structuredClone(VACIO[k]);
  }
}
export const guardar = <K extends keyof Todo>(k: K, v: Todo[K]) => localStorage.setItem(k, JSON.stringify(v));
/** Escalera recorre todos los tiempos: tiene una sola marca. */
export const claveMarca = (modo: Modo, nivel: number) => (modo === 'escalera' ? modo : `${modo}:${nivel}`);
