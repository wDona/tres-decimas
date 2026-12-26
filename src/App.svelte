<script lang="ts">
  import { Library, Play, Smartphone, Trophy } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import * as api from './lib/api.ts';
  import type { Ajustes } from './lib/guardado.ts';
  import Canciones from './vistas/Canciones.svelte';
  import Jugar from './vistas/Jugar.svelte';
  import Marcas from './vistas/Marcas.svelte';
  import Movil from './vistas/Movil.svelte';
  import Partida from './vistas/Partida.svelte';

  const RUTAS = [
    { id: 'jugar', nombre: 'Jugar', Icono: Play },
    { id: 'canciones', nombre: 'Canciones', Icono: Library },
    { id: 'marcas', nombre: 'Marcas', Icono: Trophy },
    { id: 'movil', nombre: 'Móvil', Icono: Smartphone },
  ];
  const deHash = () => RUTAS.find((r) => `#${r.id}` === location.hash)?.id ?? 'jugar';

  let ruta = $state(deHash());
  let datos = $state<api.Estado | null>(null);
  let error = $state('');
  let partida = $state<Ajustes | null>(null);
  let salir = $state(false); // han pulsado «atrás» a mitad de partida

  let otra = false, leyendo = false;
  async function refrescar() {
    otra = true;
    if (leyendo) return; // llegan muchos avisos seguidos mientras se preparan canciones
    leyendo = true;
    while (otra) {
      otra = false;
      try {
        datos = await api.estado();
        error = '';
      } catch (e) {
        error = api.texto(e);
      }
    }
    leyendo = false;
  }

  onMount(() => {
    void refrescar();
    const fin = api.escuchar('cambio', refrescar);
    return () => void fin.then((f) => f());
  });

  function empezar(a: Ajustes) {
    history.pushState(null, '', '#partida'); // así el botón «atrás» del móvil sale de la partida, no de la app
    partida = a;
    scrollTo(0, 0);
  }
  function terminar() {
    partida = null;
    salir = false;
    if (location.hash === '#partida') history.back();
  }
  function navegar() {
    if (partida && location.hash !== '#partida') {
      history.pushState(null, '', '#partida');
      salir = true;
    } else if (!partida) {
      if (location.hash === '#partida') history.replaceState(null, '', '#jugar');
      ruta = deHash();
      scrollTo(0, 0);
    }
  }
</script>

<svelte:window onpopstate={navegar} />

{#if partida && datos}
  <Partida ajustes={partida} canciones={datos.canciones} bind:salir {terminar} />
{:else}
  <div class="marco">
    <nav aria-label="Secciones">
      <a class="marca" href="#jugar" aria-label="Tres Décimas, inicio"><i class="r"></i><i class="a"></i><i class="v"></i><span>Tres Décimas</span></a>
      <ul>
        {#each RUTAS as { id, nombre, Icono } (id)}
          <li><a href="#{id}" aria-current={ruta === id ? 'page' : undefined}><Icono size={20} aria-hidden="true" />{id === 'movil' && datos?.movil ? 'Copiar' : nombre}</a></li>
        {/each}
      </ul>
    </nav>
    <main>
      {#if error}
        <div class="panel"><p class="fallo">{error}</p><button class="plano" onclick={refrescar}>Reintentar</button></div>
      {:else if datos}
        {#if ruta === 'canciones'}<Canciones {datos} {refrescar} />
        {:else if ruta === 'marcas'}<Marcas />
        {:else if ruta === 'movil'}<Movil {datos} {refrescar} />
        {:else}<Jugar {datos} {empezar} />{/if}
      {/if}
    </main>
  </div>
{/if}

<style>
  .marco { max-width: 1120px; margin: 0 auto; padding: 0 var(--e5) var(--e6); }
  nav { display: flex; align-items: center; justify-content: space-between; gap: var(--e5); padding: var(--e4) 0 var(--e5); }
  nav ul { display: flex; gap: var(--e1); }
  nav li a { display: flex; align-items: center; gap: var(--e2); min-height: 44px; padding: 0 var(--e4); border-radius: var(--r-control); color: var(--texto); font-weight: 600; text-decoration: none; }
  nav li a[aria-current] { background: var(--texto); color: var(--fondo); }
  .marca { display: grid; grid-template-columns: auto 1fr; column-gap: var(--e3); align-items: center; color: inherit; text-decoration: none; font: 800 var(--t1) / 1 var(--fuente-titulo); letter-spacing: -0.02em; }
  .marca i { grid-column: 1; justify-self: center; height: 8px; border-radius: 3px; }
  .marca span { grid-area: 1 / 2 / 4 / 3; }
  .marca .r { order: 3; width: 30px; background: var(--rojo); }
  .marca .a { order: 2; width: 20px; background: var(--amarillo); }
  .marca .v { order: 1; width: 10px; background: var(--verde); }
  @media (max-width: 44rem) {
    .marco { padding: calc(var(--e4) + env(safe-area-inset-top)) var(--e4) calc(6rem + env(safe-area-inset-bottom)); }
    nav { display: block; padding: 0; }
    .marca { display: none; }
    nav ul { position: fixed; z-index: 5; inset: auto 0 0; justify-content: space-around; padding: var(--e2) var(--e2) calc(var(--e2) + env(safe-area-inset-bottom)); background: var(--superficie); }
    nav li { flex: 1; }
    nav li a { flex-direction: column; justify-content: center; gap: 0; min-height: 52px; padding: var(--e1); font-size: var(--t-1); }
  }
</style>
