//! Cortes de audio exactos. Se descodifica en Rust y a la pantalla le llegan las muestras: así 0,3 s son 0,3 s en
//! cualquier dispositivo, sin depender de los códecs del navegador.

use std::{fs::File, path::Path};
use symphonia::core::{
    codecs::audio::AudioDecoderOptions,
    errors::Error,
    formats::{probe::Hint, SeekMode, SeekTo, TrackType},
    io::MediaSourceStream,
    units::Time,
};

pub const HZ: u32 = 44_100; // el motor lo deja todo así, en estéreo
const MARGEN: f64 = 0.1; // AAC necesita el paquete anterior para reconstruir el primero
const SILENCIO: f32 = 0.03;

/// Muestras estéreo intercaladas de `[inicio, inicio + segundos)`. Si la canción se acaba antes, menos.
pub fn cortar(ruta: &Path, inicio: f64, segundos: f64) -> Result<Vec<f32>, String> {
    let error = |e: Error| format!("No se puede leer el audio: {e}");
    let fichero = File::open(ruta).map_err(|_| "Falta el audio de esta canción.".to_string())?;
    let mss = MediaSourceStream::new(Box::new(fichero), Default::default());
    let mut pista = Hint::new();
    pista.with_extension("m4a");
    let mut formato = symphonia::default::get_probe().probe(&pista, mss, Default::default(), Default::default()).map_err(error)?;
    let t = formato.default_track(TrackType::Audio).ok_or("El fichero no tiene audio.")?;
    let id = t.id;
    let params = t.codec_params.as_ref().and_then(|p| p.audio()).ok_or("El fichero no tiene audio.")?;
    let mut deco = symphonia::default::get_codecs().make_audio_decoder(params, &AudioDecoderOptions::default()).map_err(error)?;

    let inicio = inicio.max(0.0);
    let desde = (inicio * HZ as f64).round() as i64;
    let total = (segundos * HZ as f64).round() as usize * 2;
    if inicio > MARGEN {
        let time = Time::try_from_secs_f64(inicio - MARGEN).ok_or("Posición no válida.")?;
        formato.seek(SeekMode::Accurate, SeekTo::Time { time, track_id: Some(id) }).map_err(error)?;
        deco.reset();
    }
    let (mut out, mut trozo): (Vec<f32>, Vec<f32>) = (Vec::with_capacity(total), Vec::new());
    while out.len() < total {
        let Some(paquete) = formato.next_packet().map_err(error)? else { break };
        if paquete.track_id != id {
            continue;
        }
        let buf = match deco.decode(&paquete) {
            Ok(b) => b,
            Err(Error::DecodeError(_)) => continue,
            Err(e) => return Err(error(e)),
        };
        if buf.spec().channels().count() != 2 {
            return Err("El audio no es estéreo.".into());
        }
        trozo.clear();
        buf.copy_to_vec_interleaved(&mut trozo);
        // en estos ficheros la marca de tiempo va en muestras
        let sobra = (desde - paquete.pts.get()).max(0) as usize * 2;
        if sobra < trozo.len() {
            let n = (total - out.len()).min(trozo.len() - sobra);
            out.extend_from_slice(&trozo[sobra..sobra + n]);
        }
    }
    Ok(out)
}

/// Formato para la pantalla: i16 little endian con 5 ms de entrada y salida, para que el corte no haga clic.
pub fn a_bytes(m: &[f32], db: f32) -> Vec<u8> {
    let (n, borde, volumen) = (m.len() / 2, HZ as usize / 200, 10f32.powf(db / 20.0));
    m.iter()
        .enumerate()
        .flat_map(|(i, x)| {
            let k = i / 2;
            let g = (k.min(n - 1 - k) as f32 / borde as f32).min(1.0);
            (((x * g * volumen).clamp(-1.0, 1.0) * i16::MAX as f32) as i16).to_le_bytes()
        })
        .collect()
}

/// Un sitio al azar donde de verdad suene algo nada más empezar. `oye`: lo que se va a oír primero.
pub fn sitio(ruta: &Path, duracion: f64, segundos: f64, oye: f64) -> Result<f64, String> {
    let hueco = (duracion * 0.94 - segundos).max(0.0);
    let mut mejor = (0.0, -1.0);
    for _ in 0..8 {
        let t = (duracion * 0.02 + azar() * hueco).min((duracion - segundos).max(0.0));
        let m = cortar(ruta, t, oye.clamp(0.05, 1.0))?;
        let rms = (m.iter().map(|x| x * x).sum::<f32>() / m.len().max(1) as f32).sqrt();
        if rms > SILENCIO {
            return Ok(t);
        }
        if rms > mejor.1 {
            mejor = (t, rms);
        }
    }
    Ok(mejor.0)
}

pub fn azar() -> f64 {
    let mut b = [0u8; 4];
    let _ = getrandom::fill(&mut b);
    u32::from_le_bytes(b) as f64 / (u32::MAX as f64 + 1.0)
}
