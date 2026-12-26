<script lang="ts">
  import { portada } from './api.ts';
  import type { Cancion } from './juego.ts';
  let { c, lado = 48 }: { c: Cancion; lado?: number } = $props();
</script>

<div class="hueco" style:--lado="{lado}px" style:border-radius={lado > 100 ? 'var(--r-pieza)' : '8px'}>
  {#if c.portada}{#await portada(c) then src}<img {src} alt="" width={lado} height={lado} />{:catch}{/await}{/if}
</div>

<style>
  .hueco { flex: none; width: var(--lado); aspect-ratio: 1; overflow: hidden; background: var(--superficie-2); }
  img { display: block; width: 100%; height: 100%; object-fit: cover; }
</style>
