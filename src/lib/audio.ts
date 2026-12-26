/** Reproducir trozos cortos sin perder el principio. */

const HZ = 44100;
let ctx: AudioContext | null = null;
let sonando: AudioBufferSourceNode | null = null;

/** Deja la salida de audio abierta, en silencio: si se abre justo al sonar, se come las primeras décimas. */
export function despertar() {
  if (!ctx) {
    ctx = new AudioContext({ latencyHint: 'interactive' });
    const nada = ctx.createConstantSource(), mudo = ctx.createGain();
    mudo.gain.value = 0;
    nada.connect(mudo).connect(ctx.destination);
    nada.start();
  }
  if (ctx.state !== 'running') void ctx.resume();
}

export function dormir() {
  callar();
  void ctx?.suspend();
}

export function callar() {
  const s = sonando;
  sonando = null;
  s?.stop();
}

/** `alEmpezar` recibe los segundos que dura; la promesa se cumple al terminar o al callarlo. */
export async function tocar(bytes: ArrayBuffer, { reves = false, alEmpezar }: { reves?: boolean; alEmpezar?: (s: number) => void } = {}) {
  despertar();
  callar();
  if (ctx!.state !== 'running') await ctx!.resume();
  const m = new Int16Array(bytes), n = m.length >> 1, buf = ctx!.createBuffer(2, n, HZ);
  for (const canal of [0, 1]) {
    const d = buf.getChannelData(canal);
    for (let i = 0; i < n; i++) d[reves ? n - 1 - i : i] = m[i * 2 + canal] / 32768;
  }
  const s = ctx!.createBufferSource();
  s.buffer = buf;
  s.connect(ctx!.destination);
  sonando = s;
  s.start(ctx!.currentTime + 0.05);
  alEmpezar?.(buf.duration);
  await new Promise((r) => (s.onended = r));
  if (sonando === s) sonando = null;
}
