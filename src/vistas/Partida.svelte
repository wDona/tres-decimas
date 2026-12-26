<script lang="ts">
  import { Check, ChevronsUp, Layers, Play, Square, X } from '@lucide/svelte';
  import { onMount, untrack } from 'svelte';
  import * as api from '../lib/api.ts';
  import { callar, despertar, dormir, tocar } from '../lib/audio.ts';
  import { claveMarca, guardar, leer, type Ajustes } from '../lib/guardado.ts';
  import * as J from '../lib/juego.ts';
  import Portada from '../lib/Portada.svelte';
  import Respuesta from '../lib/Respuesta.svelte';

  let { ajustes, canciones, salir = $bindable(), terminar }: { ajustes: Ajustes; canciones: J.Cancion[]; salir: boolean; terminar: () => void } = $props();

  // la partida se juega con lo que había al empezar, aunque entren canciones nuevas
  const { modo, nivel } = untrack(() => ajustes);
  const todas = untrack(() => canciones.slice());
  const jugadores = untrack(() => (ajustes.grupo ? ajustes.nombres.map((n) => n.trim()).filter(Boolean) : ['']));
  const enGrupo = jugadores.length > 1;
  const suena = ['fragmento', 'reves', 'capas', 'escalera'].includes(modo);
  const PELDANOS = [...J.NIVELES].reverse();
  const COLORES = ['roja', 'amarilla', 'verde', 'azul'];

  // en «10 s + letra», las que no tienen letra solo salen si no hay otras
  const conTexto = todas.filter((x) => x.letra !== 'no');
  const candidatas = nivel === 1 && suena && conTexto.length >= J.MIN_CANCIONES ? conTexto : todas;

  type Hecha = { c: J.Cancion; quien: number; ok: boolean; puntos: number };
  let cola = $state.raw<J.Cancion[]>([]);
  let i = $state(0);
  let hechas = $state<Hecha[]>([]);
  let fase = $state<'pase' | 'cargando' | 'juega' | 'resuelta' | 'fin'>('cargando');
  let error = $state('');
  let record = $state(false);

  // la ronda
  let c = $state.raw<J.Cancion | null>(null);
  let inicio = 0, frases: J.Frase[] = [];
  let gastado = $state(0), intentos = $state(0), oida = $state(false), repetidas = $state(0), peldano = $state(0), foco = $state(0), vistas = $state(1);
  let dicho = $state(''); // el artista, ya acertado
  let consuelo = $state(0); // puntos por el artista: solo cuentan si no sale la canción
  let conVoz = $state(false), mensaje = $state(''), sonando = $state(0), vez = $state(0);
  let opciones = $state.raw<J.Cancion[]>([]), reto = $state.raw<J.Reto | null>(null), trozo = $state.raw<string[]>([]), deOtra = $state(false);
  let dichas = $state<string[]>([]), elegida = $state('');
  let lienzo = $state<HTMLCanvasElement>(), dibujo: HTMLImageElement | null = null;
  let dialogo = $state<HTMLDialogElement>();

  const quien = $derived(i % jugadores.length);
  const tiempo = $derived(modo === 'escalera' ? PELDANOS[peldano] : J.NIVELES[nivel - 1]);
  const conLetra = $derived(suena && tiempo.n === 1 && trozo.length > 0);
  const lasPistas = $derived(modo === 'pistas' && c ? J.pistas(c, nivel) : []);
  const vale = $derived(modo === 'escalera' ? J.puntosEscalera(peldano) : J.puntos(nivel, gastado + J.gastoRepetir(repetidas) + (modo === 'portada' ? foco * 0.4 : 0)));
  const total = (q: number) => hechas.reduce((s, h) => s + (h.quien === q ? h.puntos : 0), 0);
  const ultima = $derived(hechas.at(-1));
  const tabla = $derived(jugadores.map((nombre, q) => ({ nombre, puntos: total(q), aciertos: hechas.filter((h) => h.quien === q && h.ok).length })).sort((a, b) => b.puntos - a.puntos));

  let mia = 0; // cambia en cada ronda: lo que llegue tarde de la anterior se tira

  function nueva() {
    const veces = leer('veces'), pide = untrack(() => ajustes.rondas) * jugadores.length;
    let v = J.elegirCanciones(candidatas, modo, pide, veces);
    if (v.length >= jugadores.length) v = v.slice(0, v.length - (v.length % jugadores.length)); // todos, las mismas rondas
    else while (v.length < jugadores.length) v = [...v, ...v].slice(0, jugadores.length);
    [cola, i, hechas, record] = [v, 0, [], false];
    turno();
  }

  const turno = () => (enGrupo ? (fase = 'pase') : preparar());

  async function preparar() {
    const yo = ++mia;
    callar();
    [fase, error, c] = ['cargando', '', cola[i]];
    [gastado, intentos, oida, peldano, foco, vistas, conVoz, mensaje, sonando, elegida, dichas, trozo, deOtra, reto, frases, opciones] = [0, 0, false, 0, 0, 1, false, '', 0, '', [], [], false, null, [], []];
    [consuelo, dicho, repetidas] = [0, '', 0];
    const x = cola[i];
    try {
      const leida = x.letra === 'no' || modo === 'portada' || modo === 'pistas' ? [] : await api.letra(x.id);
      let ini = 0, r: J.Reto | null = null, t: string[] = [], otra = false;
      if (modo === 'completa' && !(r = J.retoCompleta(leida, nivel))) throw 'La letra de esta canción es demasiado corta para este nivel.';
      if (modo === 'letra') t = J.trozoDeLetra(leida, x, nivel);
      if (suena) {
        const s = modo === 'escalera' ? 10 : J.NIVELES[nivel - 1].s, quiere = s === 10 && (nivel === 1 || modo === 'escalera') && leida.length > 0;
        for (let n = 0; n < (quiere && x.letra === 'tiempos' ? 5 : 1) && !t.length; n++) {
          ini = await api.sitio(x.id, s, modo === 'escalera' ? PELDANOS[0].s : s, modo === 'capas' ? 'musica' : 'todo');
          if (quiere) t = J.frasesEntre(leida, ini, ini + s).filter((l, k, v) => l !== v[k - 1]).slice(0, 6);
        }
        if (quiere && !t.length) [t, otra] = [J.trozoDeLetra(leida, x, 2), true]; // sin tiempos, o un trozo sin voz
      }
      if (modo === 'portada') {
        dibujo = new Image();
        dibujo.src = await api.portada(x);
        await dibujo.decode();
      }
      if (yo !== mia) return;
      [inicio, frases, reto, trozo, deOtra] = [ini, leida, r, t, otra];
      dichas = r ? r.faltan.map(() => '') : [];
      opciones = J.seElige(modo, nivel) && modo !== 'completa' ? J.opciones(x, todas) : [];
      fase = 'juega';
    } catch (e) {
      if (yo === mia) error = api.texto(e);
    }
  }

  async function reproducir(pista: 'todo' | 'musica', desde: number, segundos: number, reves = false) {
    const yo = mia, esta = ++vez;
    sonando = segundos; // desde ya: un segundo toque no cuenta como otra escucha
    try {
      const b = await api.clip(c!.id, pista, desde, segundos);
      if (yo !== mia || esta !== vez) return;
      await tocar(b, { reves, alEmpezar: (s) => (sonando = s) });
    } catch (e) {
      if (yo === mia) mensaje = api.texto(e);
    } finally {
      if (esta === vez) sonando = 0;
    }
  }

  /** Se puede oír las veces que se quiera. En Escalera no resta: ahí lo que cuesta es subir. */
  function oir(gratis = false) {
    if (fase !== 'juega' || !suena || sonando) return;
    if (oida && !gratis && modo !== 'escalera') repetidas++;
    oida = true;
    void reproducir(modo === 'capas' && !conVoz ? 'musica' : 'todo', inicio, tiempo.s, modo === 'reves');
  }
  function subir() {
    if (peldano >= PELDANOS.length - 1) return resolver(false);
    peldano++;
    callar();
    sonando = 0;
    oir(true);
  }
  function meterVoz() {
    conVoz = true;
    gastado += 2;
    callar();
    sonando = 0;
    oir(true);
  }

  function resolver(ok: boolean) {
    if (fase !== 'juega') return;
    const p = ok ? vale : consuelo;
    hechas.push({ c: c!, quien, ok, puntos: p });
    const veces = leer('veces');
    guardar('veces', { ...veces, [c!.id]: (veces[c!.id] ?? 0) + 1 });
    mensaje = '';
    callar();
    fase = 'resuelta';
    const yo = mia;
    void (async () => {
      const d = suena ? inicio : await api.sitio(c!.id, 15).catch(() => 0);
      if (yo === mia && fase === 'resuelta') await reproducir('todo', d, 15);
    })();
  }

  function fallar(queDice: string) {
    if (modo === 'escalera') {
      const queda = peldano < PELDANOS.length - 1;
      mensaje = queda ? `${queDice} Subes un peldaño.` : '';
      return subir();
    }
    intentos++;
    gastado++;
    const q = J.INTENTOS - intentos;
    if (q <= 0) return resolver(false);
    mensaje = `${queDice} ${q === 1 ? 'Te queda 1 intento.' : `Te quedan ${q} intentos.`}`;
  }
  function responder(texto: string, x?: J.Cancion) {
    if (x ? J.mismaCancion(x, c!) : J.acierta(texto, c!)) return resolver(true);
    if (x || !J.aciertaArtista(texto, c!)) return fallar(`«${texto}» no es.`);
    // decir el artista no gasta intento. Si ya lo enseñó una pista, tampoco da puntos
    if (!consuelo && !lasPistas.slice(0, vistas).some((p) => p.que === 'Artista')) consuelo = J.puntosArtista(vale);
    mensaje = '';
    dicho = c!.artista;
  }
  function elegir(x: J.Cancion) {
    if (fase !== 'juega') return;
    elegida = x.id;
    resolver(x.id === c!.id);
  }
  function elegirPalabra(w: string) {
    if (fase !== 'juega') return;
    elegida = w;
    resolver(J.completaBien(reto!, [w]));
  }
  function completar(e: SubmitEvent) {
    e.preventDefault();
    if (!dichas.some((d) => d.trim())) return;
    if (J.completaBien(reto!, dichas)) resolver(true);
    else {
      dichas = dichas.map(() => ''); // se empieza de cero
      fallar('No es eso.');
      if (matchMedia('(hover: hover)').matches) campos()[0]?.focus({ preventScroll: true });
    }
  }

  function siguiente() {
    mia++; // lo que venga de camino ya no suena
    vez++;
    callar();
    sonando = 0;
    if (i + 1 < cola.length) {
      i++;
      return turno();
    }
    fase = 'fin';
    if (!enGrupo) {
      const marcas = leer('marcas'), k = claveMarca(modo, nivel);
      const m = { media: Math.round(total(0) / hechas.length), aciertos: hechas.filter((h) => h.ok).length, rondas: hechas.length, fecha: Date.now() };
      record = J.mejora(m, marcas[k]);
      if (record) guardar('marcas', { ...marcas, [k]: m });
    }
  }
  function saltar() {
    const otra = J.elegirCanciones(candidatas, modo, todas.length, leer('veces')).find((x) => !cola.includes(x));
    if (otra) {
      cola = cola.map((x, n) => (n === i ? otra : x));
      return void preparar();
    }
    // sin repuesto: en grupo se quita la ronda entera, para que todos jueguen las mismas
    const desde = i - quien;
    hechas = hechas.slice(0, desde);
    cola = [...cola.slice(0, desde), ...cola.slice(desde + jugadores.length)];
    error = '';
    i = desde;
    if (i < cola.length) return void turno();
    if (!hechas.length) return terminar();
    i = cola.length - 1;
    siguiente();
  }

  // Portada: se enfoca sola
  $effect(() => {
    if (fase !== 'juega' || modo !== 'portada' || salir) return;
    const t = setInterval(() => { if (foco < J.topeEnfoque(nivel)) foco++; }, 2500);
    return () => clearInterval(t);
  });
  $effect(() => {
    if (!lienzo || !dibujo) return;
    const n = J.PIXELES[foco];
    lienzo.width = lienzo.height = n;
    const g = lienzo.getContext('2d')!;
    g.imageSmoothingQuality = 'high';
    g.drawImage(dibujo, 0, 0, n, n);
  });

  $effect(() => { if (salir) untrack(() => (fase === 'fin' ? terminar() : dialogo?.showModal())); });

  const hayAyuda = $derived((modo === 'escalera' && peldano < PELDANOS.length - 1) || (modo === 'capas' && !conVoz) || (modo === 'pistas' && vistas < lasPistas.length));
  function ayuda() {
    if (fase !== 'juega' || !hayAyuda) return;
    if (modo === 'escalera') subir();
    else if (modo === 'capas') meterVoz();
    else {
      vistas++;
      gastado++;
    }
    // el foco vuelve a la respuesta: si se quedara en el botón, Espacio pediría otra ayuda sin querer
    if (document.activeElement instanceof HTMLButtonElement) document.activeElement.blur();
    if (matchMedia('(hover: hover)').matches) campos()[0]?.focus({ preventScroll: true });
  }

  let raiz: HTMLElement;
  const campos = () => [...raiz.querySelectorAll<HTMLInputElement>('.responde .campo')];

  // Pedir ayuda: la tecla a la derecha de la S de dvorak (Ñ o ; en qwerty), por su sitio y no por lo que escribe.
  // Lo que lleva pintado depende de la distribución, y se aprende de lo que se teclea.
  const DVORAK: Record<string, string> = { KeyS: 'o', KeyD: 'e', KeyF: 'u', KeyJ: 'h', KeyK: 't', KeyL: 'n', Semicolon: 's' };
  let teclaAyuda = $state(localStorage.teclaAyuda ?? "'");
  function aprender(e: KeyboardEvent) {
    const t = e.code === 'Quote' ? (e.key === 'Dead' ? '´' : e.key) : DVORAK[e.code] && (e.key.toLowerCase() === DVORAK[e.code]) !== (teclaAyuda === '-') ? (teclaAyuda === '-' ? "'" : '-') : teclaAyuda;
    if (t.length === 1 && t !== teclaAyuda && !e.shiftKey && !e.ctrlKey) localStorage.teclaAyuda = teclaAyuda = t;
  }

  /** Toda la partida se juega sin ratón. Las teclas están escritas en los botones. */
  function tecla(e: KeyboardEvent) {
    if (salir || e.isComposing || e.metaKey || e.altKey) return;
    aprender(e);
    const campo = e.target instanceof HTMLInputElement ? e.target : null, boton = e.target instanceof HTMLButtonElement;
    const hacer = (f: () => void) => {
      e.preventDefault(); // si no, la misma pulsación actúa también sobre lo que salga después
      if (!e.repeat) f();
    };
    if (e.key === 'Escape') return hacer(() => { if (fase === 'fin') terminar(); else salir = true; });
    if (e.key === 'Enter' && e.repeat) return e.preventDefault(); // dejarla pulsada no se salta la solución
    if (fase !== 'juega') {
      if (e.key === 'Enter' && !boton) hacer(() => raiz.querySelector<HTMLButtonElement>('.centro .grande')?.click());
      return;
    }
    if (e.ctrlKey) {
      if (e.key === 'Enter') hacer(() => resolver(false));
      else if (e.key === ' ') hacer(oir);
      else if (e.code === 'Quote' && hayAyuda) hacer(ayuda);
      return;
    }
    const vacio = !campo?.value;
    if (e.key === ' ' && vacio && !boton && suena) return hacer(oir);
    // el guion no sale en casi ningún título: ese vale también a medio escribir
    if (hayAyuda && ((e.key === 'ArrowRight' && vacio) || (e.code === 'Quote' && (vacio || e.key === '-')))) return hacer(ayuda);
    if (campo && reto) {
      const v = campos(), n = v.indexOf(campo);
      const va = e.key === 'Enter' ? v.slice(n + 1).find((x) => !x.value.trim()) : e.key === 'ArrowDown' ? v[n + 1] : e.key === 'ArrowUp' ? v[n - 1] : undefined;
      if (va) hacer(() => va.focus());
      return;
    }
    if (campo) return;
    const n = Number(e.key) - 1;
    if (opciones[n]) hacer(() => elegir(opciones[n]));
    else if (reto?.opciones[n]) hacer(() => elegirPalabra(reto!.opciones[n]));
    else if (e.key.length === 1 && e.key !== ' ') campos()[0]?.focus(); // se puede empezar a escribir sin pinchar en el campo
  }
  const enfocar = (n: HTMLElement) => { n.focus({ preventScroll: true }); };

  onMount(() => {
    if (suena) despertar();
    nueva();
    return () => { mia++; vez++; dormir(); };
  });
</script>

<svelte:window onkeydown={tecla} />

<div class="partida" bind:this={raiz}>
  <header>
    <button class="plano" onclick={() => (fase === 'fin' ? terminar() : (salir = true))}><X size={20} aria-hidden="true" />Salir<kbd aria-hidden="true">Esc</kbd></button>
    {#if fase !== 'fin'}
      <p class="num"><span class="oculto">Canción</span> {Math.floor(i / jugadores.length) + 1} de {Math.ceil(cola.length / jugadores.length)}</p>
      <p class="num marcador">{#if enGrupo}<span class="corta">{jugadores[quien]}</span>{/if}<b>{total(quien)}</b> puntos</p>
    {/if}
  </header>

  {#if error}
    <section class="centro">
      <h1>Esta canción no se puede jugar</h1>
      <p>{error}</p>
      <button class="pieza roja grande" onclick={saltar}>Saltar canción</button>
    </section>
  {:else if fase === 'pase'}
    <section class="centro">
      <p class="turno">Le toca a</p>
      <h1 class="nombre">{jugadores[quien]}</h1>
      <button class="pieza roja grande" {@attach enfocar} onclick={() => { if (suena) despertar(); void preparar(); }}>Empezar turno</button>
    </section>
  {:else if fase === 'juega' && c}
    <section class="juego">
      <h1 class="oculto">{J.MODOS[modo].nombre}</h1>
      <div class="cosa">
        {#if suena}
          <button class={["disco", { hundida: sonando > 0, chico: conLetra }]} onclick={() => oir()}
            aria-label={sonando ? 'Sonando' : `${oida ? 'Oír otra vez' : 'Oír'} ${tiempo.nombre}`}>
            {#if sonando}<Square size={56} fill="currentColor" aria-hidden="true" />{:else}<Play size={72} fill="currentColor" aria-hidden="true" />{/if}
          </button>
          <div class="regla" aria-hidden="true">
            <div class="surco"><div class="trozo {COLORES[(tiempo.n - 1) % 4]}" style:width="{Math.max(3, tiempo.s * 10)}%">{#if sonando}{#key vez}<i style:animation-duration="{sonando}s"></i>{/key}{/if}</div></div>
          </div>
          <p class="nota num">
            <kbd aria-hidden="true">Espacio</kbd> <b>{tiempo.s.toLocaleString('es')} s</b>
            {#if modo === 'escalera'}· peldaño {peldano + 1} de 8{:else if oida}· {repetidas < J.TOPE_REPETIR ? 'repetir resta un 10 %' : 'repetir ya no resta más'}{/if}
          </p>
          {#if conLetra}<blockquote>{#each trozo as l}<p>{l}</p>{/each}{#if deOtra}<footer class="nota">De otra parte de la canción</footer>{/if}</blockquote>{/if}
        {:else if modo === 'letra'}
          <blockquote class="gorda">{#each trozo as l}<p>{l}</p>{/each}</blockquote>
        {:else if modo === 'portada'}
          <div class="cuadro" role="img" aria-label="Portada desenfocada. Se aclara poco a poco."><canvas bind:this={lienzo}></canvas></div>
        {:else if modo === 'pistas'}
          <dl aria-live="polite">{#each lasPistas.slice(0, vistas) as p (p.que)}<div><dt class="nota">{p.que}</dt><dd>{p.dice}</dd></div>{/each}</dl>
        {:else if reto}
          <div class="de"><Portada {c} lado={56} /><p><b class="corta">{c.titulo}</b><span class="nota corta">{c.artista}</span></p></div>
          <blockquote class="gorda">
            {#if reto.antes}<p class="previa">{reto.antes}</p>{/if}
            {#if reto.entera}<p>¿Cómo sigue?</p>{:else}<p>{#each reto.trozos as t}{#if t === null}<span class="hueco"><span class="oculto">hueco</span></span>{:else}{t}{/if}{' '}{/each}</p>{/if}
          </blockquote>
        {/if}
      </div>

      <div class="responde">
        <p class="aviso" role="status">{#if mensaje}<span class="fallo">{mensaje}</span>{:else if dicho}<span class="bien num">Es de {dicho}{consuelo ? `: +${consuelo}` : ''}. ¿Y la canción?</span>{:else}<span class="nota num">Vale {vale} puntos</span>{/if}</p>
        {#if opciones.length || reto?.opciones.length}
          <div class="opciones">
            {#each opciones as o, n (o.id)}<button class="pieza {COLORES[n]}" onclick={() => elegir(o)}><kbd aria-hidden="true">{n + 1}</kbd><span><b>{o.titulo}</b><small>{o.artista}</small></span></button>{/each}
            {#if reto}{#each reto.opciones as o, n (o)}<button class="pieza {COLORES[n]}" onclick={() => elegirPalabra(o)}><kbd aria-hidden="true">{n + 1}</kbd><span><b>{o}</b></span></button>{/each}{/if}
          </div>
        {:else if reto}
          <form class="huecos" onsubmit={completar}>
            {#each reto.faltan as _, n}<input class="campo" aria-label={reto.entera ? 'La frase siguiente' : `Hueco ${n + 1}`} placeholder={reto.entera ? 'La frase siguiente' : `Hueco ${n + 1}`} autocomplete="off" autocapitalize="off" spellcheck="false" bind:value={dichas[n]} {@attach (x) => { if (n === 0 && matchMedia('(hover: hover)').matches) x.focus({ preventScroll: true }); }} />{/each}
            <button class="pieza verde">Responder<kbd aria-hidden="true">↵</kbd></button>
          </form>
        {:else}
          <Respuesta {todas} enviar={responder} vacio={() => oir()} />
        {/if}
        <div class="ayudas">
          {#if modo === 'escalera' && peldano < 7}<button class="pieza amarilla" onclick={ayuda}><ChevronsUp size={20} aria-hidden="true" />Oír {PELDANOS[peldano + 1].nombre}<kbd aria-hidden="true">{teclaAyuda}</kbd></button>{/if}
          {#if modo === 'capas' && !conVoz}<button class="pieza amarilla" onclick={ayuda}><Layers size={20} aria-hidden="true" />Meter la voz<kbd aria-hidden="true">{teclaAyuda}</kbd></button>{/if}
          {#if modo === 'pistas' && vistas < lasPistas.length}<button class="pieza amarilla" onclick={ayuda}>Ver otra pista<kbd aria-hidden="true">{teclaAyuda}</kbd></button>{/if}
          <button class="plano" onclick={() => resolver(false)}>No la sé<kbd aria-hidden="true">Ctrl ↵</kbd></button>
        </div>
        {#if !opciones.length && !reto}<p class="nota truco"><kbd>Tab</kbd> elige una sugerencia{#if suena}{' · '}<kbd>Ctrl Espacio</kbd> vuelve a sonar mientras escribes{/if}</p>{/if}
      </div>
    </section>
  {:else if fase === 'resuelta' && c && ultima}
    <section class="centro resuelta">
      <p class="veredicto {ultima.ok ? 'verde' : 'azul'}" role="status">{#if ultima.ok}<Check size={24} aria-hidden="true" />+{ultima.puntos}{:else if ultima.puntos}Artista +{ultima.puntos}{:else}Era esta{/if}</p>
      <div class="cae"><Portada {c} lado={240} /></div>
      <h1>{c.titulo}</h1>
      <p class="autor">{c.artista}{c.ano ? ` · ${c.ano}` : ''}</p>
      {#if reto}<p class="solucion">{reto.entera ? reto.faltan[0] : reto.trozos.map((t) => t ?? '\u0000').join(' ').split('\u0000').flatMap((t, n) => [t, reto!.faltan[n] ?? '']).join('')}</p>{/if}
      <button class="pieza roja grande" {@attach enfocar} onclick={siguiente}>{i + 1 < cola.length ? 'Siguiente canción' : 'Ver resultado'}<kbd aria-hidden="true">↵</kbd></button>
    </section>
  {:else if fase === 'fin'}
    <section class="centro fin">
      {#if enGrupo}
        <h1>{tabla[0].puntos === tabla[1].puntos ? 'Empate' : `Gana ${tabla[0].nombre}`}</h1>
        <ol>
          {#each tabla as t, n (t.nombre)}
            <li class="podio {['amarilla', 'roja', 'verde', 'azul'][n % 4]}" style:--ancho="{Math.max(46, tabla[0].puntos ? (t.puntos / tabla[0].puntos) * 100 : 100)}%"><span class="corta">{t.nombre}</span><b class="num">{t.puntos}</b></li>
          {/each}
        </ol>
      {:else}
        <p class="turno">{record ? 'Nueva marca' : `${J.MODOS[modo].nombre}${modo === 'escalera' ? '' : ` · ${J.nombreNivel(modo, nivel)}`}`}</p>
        <h1 class="nombre num">{total(0)}</h1>
        <p>{hechas.filter((h) => h.ok).length} de {hechas.length} acertadas</p>
      {/if}
      <div class="acciones"><button class="pieza roja grande" {@attach enfocar} onclick={nueva}>Jugar otra</button><button class="plano" onclick={terminar}>Cambiar de modo</button></div>
      <ul class="repaso">
        {#each hechas as h}
          <li><Portada c={h.c} lado={40} /><span class="que"><b class="corta">{h.c.titulo}</b><small class="nota corta">{h.c.artista}{enGrupo ? ` · ${jugadores[h.quien]}` : ''}</small></span><span class="num">{h.ok ? `+${h.puntos}` : h.puntos ? `Artista +${h.puntos}` : 'Fallada'}</span></li>
        {/each}
      </ul>
    </section>
  {/if}
</div>

<dialog bind:this={dialogo} aria-labelledby="salir" onclose={() => (salir = false)}>
  <h2 id="salir">¿Salir de la partida?</h2>
  <p>Se pierden los puntos de esta partida.</p>
  <div class="botones"><button class="plano" onclick={terminar}>Salir de la partida</button><button class="pieza roja" onclick={() => dialogo?.close()}>Seguir jugando</button></div>
</dialog>

<style>
  .partida { display: flex; flex-direction: column; min-height: 100dvh; max-width: 60rem; margin: 0 auto; padding: calc(var(--e3) + env(safe-area-inset-top)) var(--e4) calc(var(--e4) + env(safe-area-inset-bottom)); }
  header { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: var(--e3); }
  header .plano { justify-self: start; }
  header p { font-weight: 600; }
  .marcador { display: flex; justify-content: flex-end; align-items: baseline; gap: var(--e1); min-width: 0; }
  .marcador b { font: 800 var(--t1) / 1 var(--fuente-titulo); }
  .marcador .corta { margin-right: var(--e2); }
  .juego { flex: 1; display: grid; grid-template: 1fr auto / minmax(0, 1fr); gap: var(--e4); }
  .cosa { display: grid; place-content: center; justify-items: center; gap: var(--e4); min-width: 0; grid-template-columns: minmax(0, 1fr); padding: var(--e4) 0; }
  .disco { display: grid; place-items: center; width: clamp(9rem, 28vh, 14rem); aspect-ratio: 1; border: 0; border-radius: 50%; background: var(--rojo); color: var(--nata); box-shadow: 0 10px 0 var(--madera), 0 13px 0 var(--madera-2); margin-bottom: 13px; transition: transform 120ms var(--sale), box-shadow 120ms var(--sale); }
  .chico { width: clamp(6rem, 16vh, 9rem); }
  .disco:active, .disco.hundida { transform: translateY(8px); box-shadow: 0 2px 0 var(--madera), 0 5px 0 var(--madera-2); }
  .disco :global(svg.lucide-play) { margin-left: 8px; }
  .regla { width: min(34rem, 100%); }
  .surco { height: 32px; padding: 6px; border-radius: 16px; background: var(--madera); box-shadow: inset 0 3px 0 var(--madera-2); }
  .trozo { position: relative; height: 20px; overflow: hidden; border-radius: 6px; background: var(--cara); transition: width 300ms var(--sale); }
  .trozo.roja { --cara: var(--rojo); } .trozo.amarilla { --cara: var(--amarillo); } .trozo.verde { --cara: var(--verde); } .trozo.azul { --cara: var(--azul); }
  .trozo i { position: absolute; inset: 0; background: var(--nata); transform-origin: left; animation: llenar linear both; }
  @keyframes llenar { from { transform: scaleX(0); } }
  blockquote { width: min(40rem, 100%); text-align: center; font: 600 var(--t1) / 1.35 var(--fuente-titulo); text-wrap: balance; overflow-wrap: anywhere; }
  .gorda { font-size: var(--t3); line-height: 1.25; }
  .previa { color: var(--texto-2); font-size: var(--t1); margin-bottom: var(--e2); }
  .hueco { display: inline-block; width: 3.2em; height: 1em; vertical-align: -0.12em; border-radius: 8px; background: var(--madera); box-shadow: inset 0 4px 0 var(--madera-2); }
  .cuadro { width: min(46vh, 100%); max-width: 22rem; }
  canvas { display: block; width: 100%; aspect-ratio: 1; image-rendering: pixelated; border-radius: var(--r-pieza); box-shadow: var(--canto); }
  dl { display: grid; gap: var(--e3); width: min(30rem, 100%); }
  dl div { padding: var(--e3) var(--e4); border-radius: var(--r-pieza); background: var(--superficie); }
  dd { margin: 0; font: 700 var(--t2) / 1.2 var(--fuente-titulo); overflow-wrap: anywhere; }
  .de { display: flex; align-items: center; gap: var(--e3); max-width: 100%; }
  .de p { display: grid; min-width: 0; }
  .responde { display: grid; grid-template-columns: minmax(0, 1fr); gap: var(--e3); width: min(44rem, 100%); margin: 0 auto; }
  .aviso { min-height: 1.5rem; text-align: center; }
  .opciones { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--e3); }
  .opciones .pieza { justify-content: flex-start; min-height: 72px; padding: var(--e2) var(--e4); gap: var(--e3); text-align: left; }
  .opciones span { min-width: 0; }
  .opciones b { display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; line-clamp: 2; overflow: hidden; font-size: var(--t1); line-height: 1.15; }
  .opciones small { display: block; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; font: 500 var(--t-1) / 1.3 var(--fuente); }
  .truco { text-align: center; }
  .nota kbd { margin-right: 2px; }
  @media (hover: none) { .truco { display: none; } }
  .huecos { display: flex; flex-wrap: wrap; gap: var(--e3); }
  .huecos .campo { flex: 1 1 9rem; width: auto; }
  .ayudas { display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: var(--e2) var(--e4); }
  .centro { flex: 1; display: grid; align-content: center; justify-items: center; gap: var(--e3); text-align: center; padding: var(--e4) 0; grid-template-columns: minmax(0, 1fr); }
  .centro .grande { min-width: min(18rem, 100%); margin-top: var(--e4); }
  .turno { font-weight: 600; }
  .nombre { font-size: var(--t4); overflow-wrap: anywhere; }
  .veredicto { display: flex; align-items: center; gap: var(--e2); padding: var(--e2) var(--e5); border-radius: var(--r-control); background: var(--cara); color: var(--sobre); font: 800 var(--t2) / 1.1 var(--fuente-titulo); }
  .cae { animation: caer 380ms var(--cae) both; border-radius: var(--r-pieza); box-shadow: 0 8px 0 var(--madera), 0 11px 0 var(--madera-2); margin: var(--e3) 0 var(--e4); }
  @keyframes caer { from { opacity: 0; transform: translateY(-48px) rotate(-5deg); } }
  .autor { font-size: var(--t1); }
  .solucion { max-width: 36rem; font-weight: 600; }
  .fin { align-content: start; padding-top: var(--e6); }
  .fin ol { display: grid; justify-items: center; width: min(30rem, 100%); margin-top: var(--e3); }
  .podio { display: flex; justify-content: space-between; align-items: center; gap: var(--e3); width: var(--ancho); min-height: 52px; margin-bottom: 7px; padding: 0 var(--e4); border-radius: 12px; background: var(--cara); color: var(--sobre); box-shadow: var(--canto); font: 700 var(--t1) / 1 var(--fuente-titulo); }
  .acciones { display: grid; justify-items: center; gap: var(--e2); }
  .repaso { width: min(34rem, 100%); margin-top: var(--e4); text-align: left; }
  .repaso li { display: flex; align-items: center; gap: var(--e3); padding: var(--e2) 0; border-top: 1px solid oklch(from var(--texto) l c h / 0.15); }
  .que { flex: 1; min-width: 0; display: grid; }
  .que b { font-weight: 600; }
  dialog p { margin: var(--e3) 0 var(--e5); }
  .botones { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: var(--e3); }
  @media (max-width: 40rem) {
    .opciones { gap: var(--e2); }
    .opciones .pieza { padding: var(--e2) var(--e3); }
    .opciones b { font-size: var(--t0); }
    .disco:not(.chico) { width: 9.5rem; }
    .huecos .pieza { flex: 1 1 100%; }
  }
</style>
