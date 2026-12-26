<script lang="ts">
  import { onMount } from 'svelte';
  import * as api from '../lib/api.ts';
  import { guardar, leer } from '../lib/guardado.ts';
  import { plural } from '../lib/juego.ts';

  let { datos, refrescar }: { datos: api.Estado; refrescar: () => Promise<void> } = $props();
  const c = $derived(datos.compartir);

  let pc = $state(leer('pc'));
  let marcha = $state<{ hechas: number; total: number; titulo: string } | null>(null);
  let copiando = $state(false);
  let error = $state(''), hecho = $state('');

  onMount(() => {
    const fin = api.escuchar<{ hechas: number; total: number; titulo: string }>('copia', (x) => { marcha = x; copiando = x.hechas < x.total; });
    return () => void fin.then((f) => f());
  });

  async function hacer(f: () => Promise<unknown>) {
    error = '';
    try {
      await f();
    } catch (e) {
      error = api.texto(e);
    }
    await refrescar();
  }

  async function copiar(e: SubmitEvent) {
    e.preventDefault();
    if (copiando) return;
    if (!pc.direccion.trim() || !pc.codigo.trim()) return void (error = 'Escribe la dirección y el código que salen en el PC.');
    guardar('pc', $state.snapshot(pc));
    [copiando, hecho, marcha] = [true, '', null];
    await hacer(async () => {
      const n = await api.copiarDelPc(pc.direccion, pc.codigo);
      hecho = n ? `${plural(n, 'canción copiada', 'canciones copiadas')}. Ya puedes jugar sin conexión.` : 'Ya lo tenías todo.';
    });
    copiando = false;
  }
</script>

{#if datos.movil}
  <h1>Copiar del PC</h1>
  <p class="intro">En el PC, abre Tres Décimas, entra en «Móvil» y activa «Compartir». Los dos tienen que estar en la misma wifi.</p>
  <form onsubmit={copiar}>
    <label>Dirección<input class="campo num" inputmode="decimal" autocomplete="off" placeholder="192.168.1.20" bind:value={pc.direccion} /></label>
    <label>Código<input class="campo codigo-campo" autocapitalize="characters" autocomplete="off" spellcheck="false" maxlength="12" bind:value={pc.codigo} /></label>
    <button class="pieza roja grande" disabled={copiando}>{copiando ? 'Copiando…' : 'Copiar canciones'}</button>
    {#if copiando && marcha?.total}
      <progress max={marcha.total} value={marcha.hechas} aria-label="Canciones copiadas"></progress>
      <p class="nota num">{marcha.hechas} de {marcha.total} · {marcha.titulo}</p>
    {/if}
    <p role="status">{#if error}<span class="fallo">{error}</span>{:else}{hecho}{/if}</p>
  </form>
{:else if c}
  <h1>Llévatelas al móvil</h1>
  <p class="intro">El móvil copia tus canciones por la wifi de casa y luego juega sin conexión, donde sea.</p>
  {#if c.activo}
    <div class="datos">
      <div><span class="nota">Dirección</span><strong class="num">{c.direccion || 'Sin red'}</strong></div>
      <div><span class="nota">Código</span><strong class="codigo" aria-label={[...c.codigo].join(' ')}>{#each c.codigo as l}<i aria-hidden="true">{l}</i>{/each}</strong></div>
    </div>
    {#if c.bloqueado}<p class="fallo">Ha habido demasiados códigos equivocados. Cambia el código para volver a compartir.</p>{/if}
    <p class="intro">En el móvil, entra en «Copiar» y escribe estos dos datos. Se comparte mientras esta ventana esté abierta, solo con quien tenga el código.</p>
    <div class="fila">
      <button class="pieza" onclick={() => hacer(() => api.compartir(false))}>Dejar de compartir</button>
      <button class="plano" onclick={() => hacer(api.cambiarCodigo)}>Cambiar código</button>
    </div>
  {:else}
    <button class="pieza roja grande" onclick={() => hacer(() => api.compartir(true))}>Compartir con el móvil</button>
  {/if}
  {#if error}<p class="fallo" role="alert">{error}</p>{/if}
{/if}

<style>
  .intro { margin: var(--e3) 0 var(--e5); max-width: 40rem; }
  form { display: grid; gap: var(--e4); max-width: 26rem; }
  label { display: grid; gap: var(--e1); font-weight: 600; }
  .codigo-campo { text-transform: uppercase; letter-spacing: 0.15em; font-weight: 700; }
  progress { width: 100%; height: 14px; accent-color: var(--verde); }
  .datos { display: flex; flex-wrap: wrap; gap: var(--e5) var(--e7); }
  .datos div { display: grid; gap: var(--e2); }
  strong { font: 800 var(--t3) / 1.3 var(--fuente-titulo); }
  .codigo { display: flex; gap: var(--e2); }
  .codigo i { display: grid; place-items: center; width: 1.5em; height: 1.5em; border-radius: 10px; font-style: normal; background: var(--amarillo); color: var(--tinta); box-shadow: var(--canto); }
  .fila { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e3); }
  .fallo { margin-top: var(--e4); }
  @media (max-width: 30rem) { .codigo { gap: var(--e1); } }
</style>
