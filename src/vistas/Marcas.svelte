<script lang="ts">
  import Figura from '../lib/Figura.svelte';
  import { claveMarca, leer } from '../lib/guardado.ts';
  import { MODOS, NIVELES, nombreNivel, type Modo } from '../lib/juego.ts';

  const marcas = leer('marcas');
  const filas = (Object.keys(MODOS) as Modo[]).map((modo) => ({
    modo,
    suyas: (modo === 'escalera' ? [{ n: 1 }] : NIVELES).flatMap(({ n }) => {
      const m = marcas[claveMarca(modo, n)];
      return m ? [{ n, m, nivel: modo === 'escalera' ? 'Todos los tiempos' : nombreNivel(modo, n) }] : [];
    }),
  })).filter((f) => f.suyas.length);
  const dia = new Intl.DateTimeFormat('es', { day: 'numeric', month: 'short', year: 'numeric' });
</script>

<h1>Marcas</h1>
{#if !filas.length}
  <p class="nada">Aquí se guarda tu mejor partida en solitario de cada modo y dificultad. Aún no has jugado ninguna. <a href="#jugar">Jugar la primera</a></p>
{:else}
  <p class="nota">Puntos de media por canción, en solitario.</p>
  {#each filas as { modo, suyas } (modo)}
    <section>
      <Figura {modo} />
      <div>
        <h2>{MODOS[modo].nombre}</h2>
        <ul>
          {#each suyas as { n, m, nivel } (n)}
            <li><span>{nivel}</span><b class="num">{m.media}</b><span class="nota num">{m.aciertos} de {m.rondas} · {dia.format(m.fecha)}</span></li>
          {/each}
        </ul>
      </div>
    </section>
  {/each}
{/if}

<style>
  .nada { margin-top: var(--e4); max-width: 36rem; }
  a { color: inherit; font-weight: 600; }
  section { display: flex; gap: var(--e4); margin-top: var(--e6); max-width: 44rem; }
  section > div { flex: 1; min-width: 0; }
  li { display: grid; grid-template-columns: 1fr 4rem 12rem; align-items: baseline; gap: var(--e3); padding: var(--e2) 0; border-top: 1px solid oklch(from var(--texto) l c h / 0.15); }
  h2 { margin-bottom: var(--e2); }
  b { font: 800 var(--t1) / 1 var(--fuente-titulo); text-align: right; }
  @media (max-width: 40rem) { li { grid-template-columns: 1fr auto; } li .nota { grid-column: 1 / -1; } }
</style>
