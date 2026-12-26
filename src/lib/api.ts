import { invoke as tauri, isTauri } from '@tauri-apps/api/core';
import { listen } from '@tauri-apps/api/event';
import type { Cancion, Frase } from './juego.ts';

export type Encargo = { id: string; artista: string; titulo: string; estado: 'espera' | 'marcha' | 'fallo'; paso: string };
export type Hallada = { id: string; artista: string; titulo: string; disco: string; duracion: number; portada: string };
export type Grupo = { ref: string; nombre: string; imagen: string; n?: number };
export type Estado = {
  movil: boolean; canciones: Cancion[]; cola: Encargo[]; karaoke: number;
  compartir?: { activo: boolean; codigo: string; direccion: string; bloqueado: boolean };
};

// en el navegador, con `npm run dev`, hay canciones inventadas para ver las pantallas
const invoke: typeof tauri = async (orden, args) =>
  isTauri() || !import.meta.env.DEV ? tauri(orden, args) : ((await import('./demo.ts')).demo(orden, args as Record<string, unknown>) as never);

export const estado = () => invoke<Estado>('estado');
export const letra = (id: string) => invoke<Frase[]>('letra', { id });
export const sitio = (id: string, segundos: number, oye = segundos, pista: 'todo' | 'musica' = 'todo') => invoke<number>('sitio', { id, segundos, oye, pista });
export const clip = (id: string, pista: 'todo' | 'musica', inicio: number, segundos: number) => invoke<ArrayBuffer>('clip', { id, pista, inicio, segundos });
export const borrar = (id: string) => invoke('borrar', { id });
export const buscar = (texto: string) => invoke<{ canciones: Hallada[]; artistas: Grupo[]; listas: Grupo[] }>('buscar', { texto });
type Lista = { nombre: string; canciones: Hallada[]; aviso: string };
export const lista = (ref: string) => invoke<Lista>('lista', { ref });
export const listaCsv = (texto: string) => invoke<Lista>('lista_csv', { texto });
export const anadir = (canciones: Hallada[]) => invoke<number>('anadir', { canciones });
export const importarKaraoke = () => invoke<number>('importar_karaoke');
export const reintentar = () => invoke('reintentar');
export const quitar = (id: string | null) => invoke('quitar', { id });
export const compartir = (activo: boolean) => invoke('compartir', { activo });
export const cambiarCodigo = () => invoke('cambiar_codigo');
export const copiarDelPc = (direccion: string, codigo: string) => invoke<number>('copiar_del_pc', { direccion, codigo });

const urls = new Map<string, Promise<string>>();
export function portada(c: Cancion): Promise<string> {
  const k = `${c.id}:${c.rev}`;
  if (!urls.has(k)) {
    const p = invoke<ArrayBuffer>('portada', { id: c.id }).then((b) => URL.createObjectURL(new Blob([b], { type: 'image/jpeg' })));
    p.catch(() => urls.delete(k));
    urls.set(k, p);
  }
  return urls.get(k)!;
}

export const escuchar = <T>(ev: string, f: (x: T) => void) => (isTauri() ? listen<T>(ev, (e) => f(e.payload)) : Promise.resolve(() => {}));
export const texto = (e: unknown) => (typeof e === 'string' ? e : 'Algo ha fallado. Prueba otra vez.');
