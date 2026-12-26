<script lang="ts">
  import { Check, FileUp, Plus, RotateCw, Search, Trash2, X } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import * as api from '../lib/api.ts';
  import { clave, plano, plural, type Cancion } from '../lib/juego.ts';
  import Portada from '../lib/Portada.svelte';

  let { datos, refrescar }: { datos: api.Estado; refrescar: () => Promise<void> } = $props();

  let texto = $state(''), filtro = $state('');
  let buscando = $state(false), error = $state(''), aviso = $state('');
  let halladas = $state<api.Hallada[] | null>(null), grupos = $state<api.Grupo[]>([]);
  let abierta = $state(''); // nombre de la lista que se está viendo
  let quitar = $state<Cancion | null>(null), dialogo = $state<HTMLDialogElement>();
  let archivo = $state<HTMLInputElement>();
  let leyendo = $state(''); // «40 de 230» mientras se lee una lista larga
  let turno = 0;

  onMount(() => {
    const fin = api.escuchar<string>('leyendo', (x) => (leyendo = x));
    return () => void fin.then((f) => f());
  });

  const tengo = $derived(new Set([...datos.canciones, ...datos.cola].map(clave)));
  const nuevas = $derived([...new Map((halladas ?? []).filter((h) => !tengo.has(clave(h))).map((h) => [clave(h), h])).values()]);
  const vistas = $derived(datos.canciones.filter((c) => plano(`${c.titulo} ${c.artista}`).includes(plano(filtro))));
  const fallidas = $derived(datos.cola.filter((e) => e.estado === 'fallo').length);
  const LETRA = { tiempos: '', texto: 'Letra sin tiempos', no: 'Sin letra' };

  async function pedir(f: () => Promise<void>) {
    const mio = ++turno;
    [buscando, error, aviso, leyendo] = [true, '', '', ''];
    try {
      await f();
    } catch (e) {
      if (mio === turno) error = api.texto(e);
    }
    if (mio === turno) buscando = false;
  }

  const enviar = () =>
    pedir(async () => {
      const q = texto.trim(), mio = turno;
      if (q.length < 2) return cerrar();
      if (/^(https?:\/\/|open\.spotify|www\.deezer|deezer\.com|link\.deezer|(www\.|m\.|music\.)?youtu)/i.test(q)) return abrir({ ref: q, nombre: '', imagen: '' });
      const r = await api.buscar(q);
      if (mio === turno) [halladas, grupos, abierta] = [r.canciones, [...r.artistas, ...r.listas], ''];
    });
  async function abrir(g: api.Grupo) {
    const mio = turno, r = await api.lista(g.ref);
    if (mio === turno) [halladas, grupos, abierta, aviso] = [r.canciones, [], g.nombre || r.nombre || 'Del enlace', r.aviso];
  }
  function importar(e: Event & { currentTarget: HTMLInputElement }) {
    const f = e.currentTarget.files?.[0];
    e.currentTarget.value = ''; // para poder elegir otra vez el mismo
    if (!f) return;
    void pedir(async () => {
      if (f.size > 5_000_000) throw 'Ese archivo es demasiado grande para ser una lista de canciones.';
      const mio = turno, r = await api.listaCsv(await f.text());
      if (mio === turno) [halladas, grupos, abierta, aviso] = [r.canciones, [], f.name.replace(/\.csv$/i, '').replaceAll('_', ' '), r.aviso];
    });
  }
  async function anadir(v: api.Hallada[]) {
    try {
      const n = await api.anadir($state.snapshot(v));
      aviso = `${plural(n, 'canción', 'canciones')} en camino.`;
    } catch (e) {
      error = api.texto(e);
    }
    await refrescar();
  }
  async function hacer(f: () => Promise<unknown>) {
    try {
      await f();
    } catch (e) {
      error = api.texto(e);
    }
    await refrescar();
  }
  function cerrar() {
    turno++;
    [halladas, grupos, abierta, texto, buscando, error] = [null, [], '', '', false, ''];
  }
</script>

<h1>Canciones</h1>

{#if !datos.movil}
  <form role="search" onsubmit={(e) => { e.preventDefault(); void enviar(); }}>
    <label class="oculto" for="q">Buscar una canción, artista o lista, o pegar un enlace</label>
    <input id="q" class="campo" type="search" autocomplete="off" placeholder="Canción, artista, lista o enlace de Spotify, Deezer o YouTube" bind:value={texto} />
    <button class="pieza azul" disabled={buscando}><Search size={18} aria-hidden="true" />{buscando ? 'Buscando…' : 'Buscar'}</button>
  </form>
  <p class="aviso" role="status">{#if error}<span class="fallo">{error}</span>{:else if buscando && leyendo}<span class="num">Leyendo la lista: {leyendo}</span>{:else}{aviso}{/if}</p>
  <p class="importar nota"><span>¿Una lista de Spotify de más de 100? Sácala en CSV con exportify.net.</span><button class="plano" disabled={buscando} onclick={() => archivo?.click()}><FileUp size={18} aria-hidden="true" />Importar CSV</button></p>
  <input type="file" accept=".csv,text/csv" hidden bind:this={archivo} onchange={importar} />

  {#if halladas}
    <section class="panel">
      <header>
        <h2 class="corta">{abierta || 'Resultados'}</h2>
        {#if abierta && nuevas.length > 0}<button class="pieza roja" onclick={() => anadir(nuevas)}><Plus size={18} aria-hidden="true" />{nuevas.length === 1 ? 'Añadir la que falta' : `Añadir las ${nuevas.length}`}</button>{/if}
        <button class="plano" onclick={cerrar}><X size={18} aria-hidden="true" />Cerrar</button>
      </header>
      {#if grupos.length}
        <ul class="grupos">
          {#each grupos as g (g.ref)}
            <li><button class="plano" disabled={buscando} onclick={() => pedir(() => abrir(g))}>{#if g.imagen}<img src={g.imagen} alt="" width="40" height="40" />{/if}<span><b>{g.nombre}</b><small class="nota">{g.n ? `Lista · ${plural(g.n, 'canción', 'canciones')}` : 'Artista · las más oídas'}</small></span></button></li>
          {/each}
        </ul>
      {/if}
      {#if !halladas.length}<p>No hay canciones con «{texto}». Prueba con el nombre del artista.</p>{/if}
      <ul class="lista">
        {#each halladas as h (h.id)}
          <li>
            {#if h.portada}<img src={h.portada} alt="" width="48" height="48" loading="lazy" />{:else}<span class="hueco"></span>{/if}
            <span class="que"><b class="corta">{h.titulo}</b><small class="corta">{h.artista}</small></span>
            {#if tengo.has(clave(h))}<span class="nota ya"><Check size={18} aria-hidden="true" />Añadida</span>
            {:else}<button class="plano" aria-label="Añadir {h.titulo}, de {h.artista}" onclick={() => anadir([h])}><Plus size={18} aria-hidden="true" />Añadir</button>{/if}
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  {#if datos.karaoke}
    <p class="karaoke"><span>{plural(datos.karaoke, 'canción', 'canciones')} de Karaoke con la voz separada, para el modo «Por capas».</span><button class="pieza" onclick={() => hacer(api.importarKaraoke)}>Importar de Karaoke</button></p>
  {/if}

  {#if datos.cola.length}
    <section>
      <header>
        <h2>En camino · <span class="num">{datos.cola.length}</span></h2>
        {#if fallidas}<button class="plano" onclick={() => hacer(api.reintentar)}><RotateCw size={18} aria-hidden="true" />Reintentar fallidas</button>{/if}
        <button class="plano" onclick={() => hacer(() => api.quitar(null))}>Cancelar todas</button>
      </header>
      <ul class="lista cola">
        {#each datos.cola as e (e.id)}
          <li>
            <span class="que"><b class="corta">{e.titulo}</b><small class="corta">{e.artista}</small></span>
            <span class={e.estado === 'fallo' ? 'fallo paso' : 'nota paso'}>{e.estado === 'espera' ? 'En espera' : e.paso || 'Empezando'}</span>
            <button class="plano" aria-label="Quitar {e.titulo}" onclick={() => hacer(() => api.quitar(e.id))}><X size={18} aria-hidden="true" /></button>
          </li>
        {/each}
      </ul>
    </section>
  {/if}
{/if}

<section>
  <header>
    <h2>Para jugar · <span class="num">{datos.canciones.length}</span></h2>
    {#if datos.canciones.length > 12}<input class="campo filtro" type="search" aria-label="Filtrar tus canciones" placeholder="Filtrar" bind:value={filtro} />{/if}
  </header>
  {#if !datos.canciones.length}
    <p>{datos.movil ? 'Aún no hay ninguna. Cópialas del PC en «Copiar».' : 'Aún no hay ninguna. Busca un artista que te guste y añade sus canciones más oídas, o pega el enlace de una lista.'}</p>
  {:else if !vistas.length}<p>Ninguna coincide con «{filtro}». <button class="plano" onclick={() => (filtro = '')}>Quitar filtro</button></p>{/if}
  <ul class="lista">
    {#each vistas as c (c.id)}
      <li>
        <Portada {c} />
        <span class="que"><b class="corta">{c.titulo}</b><small class="corta">{c.artista}</small></span>
        <span class="nota paso">{[c.capas && 'Por capas', LETRA[c.letra]].filter(Boolean).join(' · ')}</span>
        <button class="plano" aria-label="Borrar {c.titulo}" onclick={() => { quitar = c; dialogo?.showModal(); }}><Trash2 size={18} aria-hidden="true" /></button>
      </li>
    {/each}
  </ul>
</section>

<dialog bind:this={dialogo} aria-labelledby="borrar">
  <h2 id="borrar">¿Borrar «{quitar?.titulo}»?</h2>
  <p>Se quita de este dispositivo. Para volver a tenerla habrá que {datos.movil ? 'copiarla del PC' : 'añadirla'} otra vez.</p>
  <div class="botones">
    <button class="plano" onclick={() => dialogo?.close()}>Cancelar</button>
    <button class="pieza roja" onclick={() => { dialogo?.close(); if (quitar) void hacer(() => api.borrar(quitar!.id)); }}>Borrar canción</button>
  </div>
</dialog>

<style>
  form { display: flex; gap: var(--e3); margin-top: var(--e4); }
  .aviso { min-height: 1.5rem; margin: var(--e1) 0; }
  .importar { display: flex; flex-wrap: wrap; align-items: center; gap: 0 var(--e3); }
  section { margin-top: var(--e5); }
  header { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e2) var(--e4); margin-bottom: var(--e2); }
  header h2 { flex: 1; min-width: 10rem; }
  .filtro { width: 14rem; }
  .lista li { display: flex; align-items: center; gap: var(--e3); min-height: 64px; padding: var(--e2) 0; border-top: 1px solid oklch(from var(--texto) l c h / 0.15); }
  .lista img, .hueco { flex: none; width: 48px; height: 48px; border-radius: 8px; background: var(--superficie-2); }
  .que { flex: 1 1 40%; min-width: 0; display: grid; }
  .que b { font-weight: 600; }
  .que small { font-size: var(--t-1); color: var(--texto-2); }
  .paso { flex: 0 1 auto; text-align: right; font-size: var(--t-1); }
  .ya { display: flex; align-items: center; gap: var(--e1); }
  .grupos { display: flex; flex-wrap: wrap; gap: var(--e2); margin-bottom: var(--e3); }
  .grupos button { text-align: left; background: var(--superficie-2); padding: var(--e2) var(--e4) var(--e2) var(--e2); }
  .grupos img { border-radius: 8px; }
  .grupos span { display: grid; padding-left: var(--e1); line-height: 1.3; }
  .grupos small { font-weight: 400; }
  .karaoke { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--e3); margin-top: var(--e5); }
  dialog p { margin: var(--e3) 0 var(--e5); }
  .botones { display: flex; justify-content: flex-end; gap: var(--e3); }
  @media (max-width: 40rem) {
    form { flex-wrap: wrap; } form .pieza { flex: 1; }
    .cola li { flex-wrap: wrap; } .cola .que { flex-basis: 70%; } .cola .paso { order: 3; flex-basis: 100%; text-align: left; }
  }
</style>
