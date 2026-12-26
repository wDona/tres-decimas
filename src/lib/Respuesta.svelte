<script lang="ts">
  import { sugerencias, type Cancion } from './juego.ts';

  let { todas, enviar, vacio }: { todas: Cancion[]; enviar: (texto: string, elegida?: Cancion) => void; vacio?: () => void } = $props();
  let texto = $state(''), activa = $state(-1), cerrada = $state(false);
  let campo: HTMLInputElement;
  const salen = $derived(cerrada ? [] : sugerencias(texto, todas));

  // en el móvil no: el teclado taparía el trozo antes de oírlo
  $effect(() => { if (matchMedia('(hover: hover)').matches) campo.focus({ preventScroll: true }); });

  function mandar(c?: Cancion) {
    const t = c?.titulo ?? texto.trim();
    if (!t) return vacio?.();
    enviar(t, c);
    [texto, activa] = ['', -1];
  }
  function tecla(e: KeyboardEvent) {
    if (['ArrowDown', 'ArrowUp', 'Tab'].includes(e.key)) {
      if (!salen.length) return;
      const baja = e.key === 'ArrowDown' || (e.key === 'Tab' && !e.shiftKey);
      e.preventDefault();
      activa = (activa + (baja ? 1 : -1) + salen.length + (activa < 0 && !baja ? 1 : 0)) % salen.length;
    } else if (e.key === 'Escape' && salen.length) {
      e.stopPropagation();
      cerrada = true;
    }
  }
</script>

<form onsubmit={(e) => { e.preventDefault(); mandar(salen[activa]); }}>
  <div class="caja">
    <label class="oculto" for="r">Título de la canción</label>
    <input id="r" class="campo" bind:this={campo} bind:value={texto} oninput={() => { activa = -1; cerrada = false; }} onkeydown={tecla} placeholder="¿Qué canción es?"
      role="combobox" aria-expanded={salen.length > 0} aria-controls="salen" aria-autocomplete="list" aria-activedescendant={activa >= 0 ? `s${activa}` : undefined}
      autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="send" />
    <ul id="salen" role="listbox" aria-label="Tus canciones" hidden={!salen.length}>
      {#each salen as c, i (c.id)}
        <!-- svelte-ignore a11y_click_events_have_key_events -- con el teclado se recorre desde el campo -->
        <li id="s{i}" role="option" aria-selected={i === activa} onclick={() => mandar(c)}><b class="corta">{c.titulo}</b><small class="corta">{c.artista}</small></li>
      {/each}
    </ul>
  </div>
  <button class="pieza verde">Responder<kbd aria-hidden="true">↵</kbd></button>
</form>

<style>
  form { display: flex; gap: var(--e3); width: 100%; }
  .caja { position: relative; flex: 1; min-width: 0; }
  ul { position: absolute; z-index: 3; inset: auto 0 calc(100% + 6px); padding: var(--e1); border-radius: var(--r-control); background: var(--superficie); box-shadow: 0 0 0 2px var(--texto); }
  li { display: grid; min-height: 48px; align-content: center; padding: var(--e1) var(--e3); border-radius: 8px; line-height: 1.25; }
  li[aria-selected='true'] { background: var(--superficie-2); }
  @media (hover: hover) { li:hover { background: var(--superficie-2); } }
  b { font-weight: 600; }
  small { color: var(--texto-2); }
</style>
