<script lang="ts">
  import type { Modo } from './juego.ts';
  let { modo }: { modo: Modo } = $props();
</script>

<!-- cada modo, un juguete hecho con las mismas piezas -->
<svg viewBox="0 0 48 48" width="48" height="48" aria-hidden="true">
  {#if modo === 'fragmento'}<rect class="m" x="2" y="15" width="44" height="18" rx="9" /><rect class="r" x="17" y="19" width="10" height="10" rx="3" />
  {:else if modo === 'escalera'}<rect class="v" x="3" y="32" width="12" height="12" rx="3" /><rect class="a" x="18" y="20" width="12" height="24" rx="3" /><rect class="r" x="33" y="6" width="12" height="38" rx="3" />
  {:else if modo === 'reves'}<path class="z" d="M24 7v34L4 24z" stroke-linejoin="round" /><path class="a" d="M44 7v34L24 24z" />
  {:else if modo === 'capas'}<rect class="z" x="5" y="29" width="38" height="13" rx="4" /><rect class="a" x="5" y="17" width="38" height="13" rx="4" /><path class="r" d="M12 18a12 12 0 0 1 24 0z" />
  {:else if modo === 'letra'}<rect class="r" x="3" y="8" width="34" height="9" rx="4" /><rect class="v" x="3" y="20" width="42" height="9" rx="4" /><rect class="z" x="3" y="32" width="24" height="9" rx="4" />
  {:else if modo === 'completa'}<rect class="z" x="3" y="16" width="13" height="16" rx="4" /><rect class="h" x="19" y="17" width="10" height="14" rx="3" /><rect class="z" x="32" y="16" width="13" height="16" rx="4" />
  {:else if modo === 'portada'}<rect class="a" x="5" y="5" width="19" height="19" /><rect class="r" x="24" y="5" width="19" height="19" /><rect class="v" x="5" y="24" width="19" height="19" /><rect class="z" x="24" y="24" width="19" height="19" />
  {:else}<circle class="r" cx="12" cy="24" r="9" /><rect class="a" x="19" y="15" width="0" height="18" /><circle class="a" cx="28" cy="24" r="6.5" /><circle class="v" cx="40.5" cy="24" r="4.5" />{/if}
</svg>

<style>
  svg { flex: none; }
  .r { fill: var(--rojo); } .a { fill: var(--amarillo); } .v { fill: var(--verde); } .m { fill: var(--madera); }
  .z { fill: light-dark(var(--azul), oklch(0.68 0.12 262)); }
  .h { fill: none; stroke: currentColor; stroke-width: 2; stroke-dasharray: 4 3; }
</style>
