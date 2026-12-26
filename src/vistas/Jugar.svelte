<script lang="ts">
  import { Play, Plus, X } from '@lucide/svelte';
  import type { Estado } from '../lib/api.ts';
  import Figura from '../lib/Figura.svelte';
  import { guardar, leer, type Ajustes } from '../lib/guardado.ts';
  import { ajustarNivel, MIN_CANCIONES, MODOS, NIVELES, nivelesDe, nombreNivel, seElige, type Modo } from '../lib/juego.ts';

  let { datos, empezar }: { datos: Estado; empezar: (a: Ajustes) => void } = $props();

  const modos = Object.keys(MODOS) as Modo[];
  const PINTURAS = ['roja', 'amarilla', 'verde', 'azul', 'roja', 'amarilla', 'verde', 'azul'];
  let a = $state(leer('ajustes'));
  $effect(() => { a.nivel = ajustarNivel(a.modo, a.nivel); });
  $effect(() => guardar('ajustes', $state.snapshot(a)));

  const hay = $derived(Object.fromEntries(modos.map((m) => [m, datos.canciones.filter(MODOS[m].vale).length])) as Record<Modo, number>);
  const nombres = $derived(a.nombres.map((n) => n.trim()).filter(Boolean));
  const pega = $derived(
    hay[a.modo] < MIN_CANCIONES ? `«${MODOS[a.modo].nombre}» necesita ${MIN_CANCIONES} canciones ${MODOS[a.modo].falta} y tienes ${hay[a.modo]}.`
      : a.grupo && nombres.length < 2 ? 'Escribe al menos dos nombres.'
      : a.grupo && new Set(nombres.map((n) => n.toLowerCase())).size < nombres.length ? 'Hay dos nombres iguales.' : '',
  );
  const RONDAS = [5, 10, 20];
  let formulario = $state<HTMLFormElement>();
  function tecla(e: KeyboardEvent) {
    if (e.key !== 'Enter' || e.repeat || e.target !== document.body) return;
    e.preventDefault();
    formulario?.requestSubmit();
  }
</script>

<svelte:window onkeydown={tecla} />

{#if datos.canciones.length < MIN_CANCIONES}
  <section class="vacio">
    <div class="torrecita" aria-hidden="true"><i class="azul"></i><i class="roja"></i><i class="amarilla"></i></div>
    <h1>{datos.canciones.length ? 'Faltan canciones para jugar' : 'Primero, tus canciones'}</h1>
    {#if datos.movil}
      <p>Prepáralas en el PC y cópialas aquí por la wifi. Después se juega sin conexión.</p>
      <a class="pieza roja grande" href="#movil">Copiar canciones</a>
    {:else}
      <p>Con {MIN_CANCIONES} ya se puede jugar. Puedes añadir una lista entera de golpe.{datos.cola.length ? ` Se están preparando ${datos.cola.length}.` : ''}</p>
      <a class="pieza roja grande" href="#canciones">Añadir canciones</a>
    {/if}
  </section>
{:else}
  <form bind:this={formulario} onsubmit={(e) => { e.preventDefault(); if (!pega) empezar($state.snapshot(a)); }}>
    <h1 class="oculto">Jugar</h1>
    <fieldset class="modos">
      <legend><h2>¿Cómo la adivinas?</h2></legend>
      <div class="fichas">
        {#each modos as m (m)}
          <label class={["ficha", { puesta: a.modo === m, falta: hay[m] < MIN_CANCIONES }]}>
            <input class="oculto" type="radio" name="modo" value={m} bind:group={a.modo} />
            <Figura modo={m} /><span><b>{MODOS[m].nombre}</b><small>{MODOS[m].que}</small></span>
          </label>
        {/each}
      </div>
    </fieldset>

    <div class="lado">
      {#if a.modo === 'escalera'}
        <div class="torre-caja">
          <h2>Todos los tiempos</h2>
          <p class="nota">De 0,3 s a 10 s con letra. Cuanto antes la digas, más puntos.</p>
          <div class="torre" aria-hidden="true">
            {#each [...NIVELES].reverse() as v (v.n)}<span class="piso {PINTURAS[v.n - 1]}" style:--ancho="{100 - (v.n - 1) * 10.5}%">{v.nombre}</span>{/each}
          </div>
        </div>
      {:else}
        <fieldset class="torre-caja">
          <legend><h2>Dificultad</h2></legend>
          <p class="nota">{seElige(a.modo, a.nivel) ? 'Eliges entre cuatro respuestas.' : 'Escribes la respuesta.'}</p>
          <div class="torre">
            {#each nivelesDe(a.modo).reverse() as v (v.n)}
              <label class={['piso', v.n <= a.nivel ? PINTURAS[v.n - 1] : 'cruda', { puesta: v.n === a.nivel }]} style:--ancho="{100 - (v.n - 1) * 10.5}%">
                <input class="oculto" type="radio" name="nivel" value={v.n} bind:group={a.nivel} /><span class="oculto">Nivel {v.n}:</span>{nombreNivel(a.modo, v.n)}
              </label>
            {/each}
          </div>
        </fieldset>
      {/if}
    </div>

    <div class="pie">
      <fieldset class="quien">
        <legend class="oculto">Quién juega</legend>
        <div class="tiras">
          <label><input class="oculto" type="radio" name="grupo" value={false} bind:group={a.grupo} />En solitario</label>
          <label><input class="oculto" type="radio" name="grupo" value={true} bind:group={a.grupo} />En grupo</label>
        </div>
      </fieldset>
      <fieldset class="quien">
        <legend class="oculto">Canciones {a.grupo ? 'por persona' : 'por partida'}</legend>
        <div class="tiras">
          {#each RONDAS as r (r)}<label><input class="oculto" type="radio" name="rondas" value={r} bind:group={a.rondas} />{r}</label>{/each}
          <span class="nota">canciones{a.grupo ? ' cada uno' : ''}</span>
        </div>
      </fieldset>
      {#if a.grupo}
        <ul class="nombres">
          {#each a.nombres as _, i}
            <li>
              <input class="campo" aria-label="Nombre {i + 1}" placeholder="Nombre {i + 1}" maxlength="16" bind:value={a.nombres[i]} />
              {#if a.nombres.length > 2}<button type="button" class="plano" aria-label="Quitar a {a.nombres[i] || `nombre ${i + 1}`}" onclick={() => a.nombres.splice(i, 1)}><X size={18} /></button>{/if}
            </li>
          {/each}
          {#if a.nombres.length < 8}<li><button type="button" class="plano" onclick={() => a.nombres.push('')}><Plus size={18} />Añadir persona</button></li>{/if}
        </ul>
      {/if}
      <div class="ya">
        <button class="pieza roja grande" disabled={!!pega}><Play size={22} fill="currentColor" aria-hidden="true" />Jugar<kbd aria-hidden="true">↵</kbd></button>
        {#if pega}<p class="nota" role="status">{pega}</p>{/if}
      </div>
    </div>
  </form>
{/if}

<style>
  form { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: var(--e5) var(--e7); align-items: start; }
  h2 { margin-bottom: var(--e3); }
  .fichas { display: grid; grid-template-columns: 1fr 1fr; gap: var(--e3); }
  .ficha { display: flex; align-items: center; gap: var(--e3); min-height: 84px; padding: var(--e3) var(--e4); border-radius: var(--r-pieza); background: var(--superficie); box-shadow: var(--canto); margin-bottom: 7px; transition: transform 120ms var(--sale), box-shadow 120ms var(--sale); }
  .ficha b { display: block; font: 700 var(--t1) / 1.2 var(--fuente-titulo); }
  .ficha small { display: block; font-size: var(--t-1); line-height: 1.3; color: var(--texto-2); }
  .ficha.puesta { transform: translateY(4px); box-shadow: var(--canto-bajo), inset 0 0 0 3px var(--texto); }
  .ficha.falta :global(svg) { opacity: 0.4; }
  .torre-caja .nota { margin-bottom: var(--e4); }
  .torre { display: grid; justify-items: center; }
  .piso {
    --cara: var(--madera); --sobre: var(--tinta);
    position: relative; display: grid; place-items: center; width: var(--ancho); min-width: 72px; height: 44px; margin-bottom: 7px; padding: 0 var(--e1); border-radius: 10px; white-space: nowrap;
    background: var(--cara); color: var(--sobre); box-shadow: var(--canto); font: 700 var(--t0) / 1 var(--fuente-titulo); transition: background-color 180ms ease;
  }
  .cruda { background: light-dark(oklch(0.87 0.055 74), oklch(0.74 0.065 70)); }
  .piso.roja { --cara: var(--rojo); --sobre: var(--nata); } .piso.amarilla { --cara: var(--amarillo); } .piso.verde { --cara: var(--verde); --sobre: var(--nata); } .piso.azul { --cara: var(--azul); --sobre: var(--nata); }
  .piso.puesta { box-shadow: var(--canto), 0 0 0 3px var(--fondo), 0 0 0 6px var(--texto); z-index: 1; }
  .ficha:has(:focus-visible), .piso:has(:focus-visible), .tiras label:has(:focus-visible) { outline: 3px solid var(--foco); outline-offset: 6px; }
  .pie { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; gap: var(--e4) var(--e5); }
  .tiras { display: flex; align-items: center; gap: var(--e1); padding: var(--e1); border-radius: var(--r-pieza); background: var(--superficie); }
  .tiras label { display: grid; place-items: center; min-height: 44px; min-width: 44px; padding: 0 var(--e4); border-radius: var(--r-control); font-weight: 600; }
  .tiras label:has(:checked) { background: var(--texto); color: var(--fondo); }
  .tiras .nota { padding: 0 var(--e3) 0 var(--e1); }
  .nombres { order: 1; flex-basis: 100%; display: grid; grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr)); gap: var(--e3); }
  .nombres li { display: flex; }
  .ya { margin-left: auto; display: flex; flex-direction: row-reverse; align-items: center; gap: var(--e4); }
  .ya .pieza { min-width: 13rem; }
  .vacio { display: grid; justify-items: center; gap: var(--e4); max-width: 30rem; margin: 10vh auto 0; text-align: center; }
  .torrecita { display: grid; justify-items: center; }
  .torrecita i { height: 34px; margin-bottom: 7px; border-radius: 10px; box-shadow: var(--canto); }
  .torrecita .azul { width: 48px; background: var(--azul); } .torrecita .roja { width: 96px; background: var(--rojo); } .torrecita .amarilla { width: 150px; background: var(--amarillo); }
  .vacio a { text-decoration: none; margin-top: var(--e3); }
  @media (max-width: 56rem) { form { gap: var(--e5); } .fichas { grid-template-columns: 1fr; } }
  @media (max-width: 44rem) {
    form { grid-template-columns: 1fr; }
    .fichas { grid-template-columns: 1fr 1fr; gap: var(--e2); }
    .ficha { min-height: 64px; padding: var(--e2) var(--e3); }
    .ficha :global(svg) { width: 32px; height: 32px; }
    .ficha b { font-size: var(--t0); }
    .ficha small { display: none; }
    /* siempre a mano, encima de la navegación */
    .ya { position: fixed; z-index: 4; inset: auto 0 calc(68px + env(safe-area-inset-bottom)); flex-direction: column-reverse; align-items: stretch; gap: var(--e1); padding: var(--e2) var(--e4) var(--e1); background: var(--fondo); }
    .ya .nota { text-align: center; }
    form { padding-bottom: 6rem; }
  }
</style>
