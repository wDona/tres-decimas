//! Del PC al móvil por la wifi de casa: el PC sirve sus canciones a quien traiga el código y el móvil copia las que le falten.

use crate::datos::{Cancion, Datos, FICHEROS};
use serde::{Deserialize, Serialize};
use std::{io::Read, time::Duration};

pub const PUERTO: u16 = 4703;
const MAX_FICHERO: u64 = 60 << 20;

#[derive(Serialize, Deserialize)]
pub struct Oferta {
    pub cancion: Cancion,
    /// nombre y tamaño
    pub ficheros: Vec<(String, u64)>,
}

/// Los identificadores llevan letras de cualquier alfabeto: en la dirección van en hexadecimal.
fn a_hex(s: &str) -> String {
    s.bytes().map(|b| format!("{b:02x}")).collect()
}

fn de_hex(s: &str) -> Option<String> {
    let b: Option<Vec<u8>> = s.as_bytes().chunks(2).map(|c| u8::from_str_radix(std::str::from_utf8(c).ok()?, 16).ok()).collect();
    String::from_utf8(b?).ok()
}

pub fn limpiar_codigo(s: &str) -> String {
    s.chars().filter(|c| c.is_ascii_alphanumeric()).collect::<String>().to_uppercase()
}

// ---------------------------------------------------------------- móvil

/// Copia lo que falte o haya cambiado. Devuelve cuántas canciones han llegado.
pub fn copiar(datos: &Datos, direccion: &str, codigo: &str, avisar: impl Fn(usize, usize, &str)) -> Result<usize, String> {
    static UNA: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let _una = UNA.try_lock().map_err(|_| "Ya se están copiando. Espera a que termine.".to_string())?;
    let direccion = direccion.trim().trim_start_matches("http://").trim_end_matches('/');
    let direccion = if direccion.contains(':') { direccion.to_string() } else { format!("{direccion}:{PUERTO}") };
    if !direccion.chars().all(|c| c.is_ascii_alphanumeric() || ".:-".contains(c)) {
        return Err("Esa dirección no es válida. Cópiala tal como sale en el PC.".into());
    }
    let codigo = limpiar_codigo(codigo);
    let agente: ureq::Agent =
        ureq::Agent::config_builder().timeout_connect(Some(Duration::from_secs(6))).timeout_global(Some(Duration::from_secs(180))).build().into();
    let pedir = |ruta: &str| {
        agente.get(format!("http://{direccion}/{ruta}")).header("X-Codigo", &codigo).call().map_err(|e| match e {
            ureq::Error::StatusCode(401) => "El código no coincide con el del PC.".to_string(),
            ureq::Error::StatusCode(429) => "Demasiados códigos equivocados. Cambia el código en el PC.".into(),
            ureq::Error::StatusCode(404) => "Una canción ya no está en el PC. Vuelve a copiar.".into(),
            _ => "No llego al PC. Comprueba que los dos estén en la misma wifi y que «Compartir» esté activado.".into(),
        })
    };
    let texto = pedir("biblioteca")?.body_mut().with_config().limit(20 << 20).read_to_string().map_err(|_| "El PC ha cortado la conexión.".to_string())?;
    let ofertas: Vec<Oferta> = serde_json::from_str(&texto).map_err(|_| "Eso no parece Tres Décimas. Revisa la dirección.".to_string())?;
    let faltan: Vec<_> = ofertas.into_iter().filter(|o| datos.cancion(&o.cancion.id).map_or(true, |c| c.rev != o.cancion.rev)).collect();
    for (i, o) in faltan.iter().enumerate() {
        avisar(i, faltan.len(), &o.cancion.titulo);
        let d = datos.borrador(&o.cancion.id)?;
        for (nombre, tam) in &o.ficheros {
            if !FICHEROS.contains(&nombre.as_str()) || *tam > MAX_FICHERO {
                return Err("El PC ha enviado algo que no esperaba.".into());
            }
            let mut r = pedir(&format!("cancion/{}/{nombre}", a_hex(&o.cancion.id)))?;
            let mut f = std::fs::File::create(d.join(nombre)).map_err(|e| format!("No se puede guardar: {e}"))?;
            let n = std::io::copy(&mut r.body_mut().as_reader().take(MAX_FICHERO), &mut f).map_err(|_| "Se ha cortado la copia. Vuelve a copiar y sigue donde estaba.".to_string())?;
            if n != *tam {
                return Err("Se ha cortado la copia. Vuelve a copiar y sigue donde estaba.".into());
            }
        }
        datos.publicar(&o.cancion.id)?;
    }
    avisar(faltan.len(), faltan.len(), "");
    Ok(faltan.len())
}

// ---------------------------------------------------------------- PC

#[cfg(desktop)]
pub mod pc {
    use super::*;
    use crate::datos::{escribir, leer};
    use std::{
        fs::File,
        net::UdpSocket,
        sync::{
            atomic::{AtomicUsize, Ordering},
            Arc, Mutex,
        },
    };
    use tiny_http::{Request, Response, Server};

    const MAX_FALLOS: usize = 20;

    #[derive(Default, Clone, Serialize, Deserialize)]
    pub struct Ajuste {
        pub activo: bool,
        pub codigo: String,
    }

    pub struct Compartir {
        datos: Datos,
        ajuste: Mutex<Ajuste>,
        servidor: Mutex<Option<Arc<Server>>>,
        fallos: AtomicUsize,
    }

    impl Compartir {
        pub fn abrir(datos: Datos) -> Arc<Self> {
            let ajuste: Ajuste = leer(&datos.0.join("compartir.json")).unwrap_or_default();
            let activo = ajuste.activo;
            let c = Arc::new(Self { datos, ajuste: Mutex::new(ajuste), servidor: Mutex::new(None), fallos: AtomicUsize::new(0) });
            if activo {
                if let Err(e) = c.activar(true) {
                    eprintln!("compartir: {e}");
                }
            }
            c
        }

        pub fn ver(&self) -> serde_json::Value {
            let a = self.ajuste.lock().unwrap();
            let activo = self.servidor.lock().unwrap().is_some();
            serde_json::json!({"activo": activo, "codigo": a.codigo, "direccion": ip_local(), "bloqueado": self.fallos.load(Ordering::Relaxed) >= MAX_FALLOS})
        }

        pub fn activar(self: &Arc<Self>, si: bool) -> Result<(), String> {
            let mut s = self.servidor.lock().unwrap();
            if si && s.is_none() {
                let nuevo = Arc::new(Server::http(("0.0.0.0", PUERTO)).map_err(|_| format!("El puerto {PUERTO} está ocupado. ¿Hay otra ventana de Tres Décimas abierta?"))?);
                *s = Some(nuevo.clone());
                for _ in 0..3 {
                    let (srv, yo) = (nuevo.clone(), self.clone());
                    std::thread::spawn(move || {
                        while let Ok(r) = srv.recv() {
                            yo.atender(r);
                        }
                    });
                }
            } else if !si {
                if let Some(v) = s.take() {
                    (0..3).for_each(|_| v.unblock());
                }
            }
            drop(s);
            let mut a = self.ajuste.lock().unwrap();
            a.activo = si;
            if a.codigo.is_empty() {
                a.codigo = codigo_nuevo();
            }
            escribir(&self.datos.0.join("compartir.json"), &*a)
        }

        pub fn cambiar_codigo(&self) -> Result<(), String> {
            let mut a = self.ajuste.lock().unwrap();
            a.codigo = codigo_nuevo();
            self.fallos.store(0, Ordering::Relaxed);
            escribir(&self.datos.0.join("compartir.json"), &*a)
        }

        fn atender(&self, r: Request) {
            let estado = |n: u16| Response::empty(n);
            let codigo = r.headers().iter().find(|h| h.field.equiv("X-Codigo")).map(|h| h.value.to_string()).unwrap_or_default();
            if self.fallos.load(Ordering::Relaxed) >= MAX_FALLOS {
                let _ = r.respond(estado(429));
                return;
            }
            if codigo.is_empty() || codigo != self.ajuste.lock().unwrap().codigo {
                self.fallos.fetch_add(1, Ordering::Relaxed);
                let _ = r.respond(estado(401));
                return;
            }
            let url = r.url().to_string();
            let _ = match url.trim_start_matches('/').split('/').collect::<Vec<_>>()[..] {
                ["biblioteca"] => r.respond(Response::from_data(serde_json::to_vec(&self.ofertas()).unwrap_or_default())),
                ["cancion", id, nombre] => {
                    match de_hex(id).and_then(|id| self.datos.fichero(&id, nombre).ok()).and_then(|p| File::open(p).ok()) {
                        Some(f) => r.respond(Response::from_file(f)),
                        None => r.respond(estado(404)),
                    }
                }
                _ => r.respond(estado(404)),
            };
        }

        fn ofertas(&self) -> Vec<Oferta> {
            self.datos
                .biblioteca()
                .into_iter()
                .map(|c| {
                    let tam = |n: &str| Some((n.to_string(), self.datos.fichero(&c.id, n).ok()?.metadata().ok()?.len()));
                    Oferta { ficheros: FICHEROS.iter().filter_map(|n| tam(n)).collect(), cancion: c }
                })
                .collect()
        }
    }

    /// Sin 0, O, 1, I ni L: se lee en una pantalla y se escribe en otra.
    fn codigo_nuevo() -> String {
        const LETRAS: &[u8] = b"ABCDEFGHJKMNPQRSTUVWXYZ23456789";
        (0..6).map(|_| LETRAS[(crate::audio::azar() * LETRAS.len() as f64) as usize] as char).collect()
    }

    /// La IP con la que este PC sale a la red. No envía nada: solo pregunta qué interfaz se usaría.
    fn ip_local() -> String {
        UdpSocket::bind("0.0.0.0:0").and_then(|s| s.connect("192.0.2.1:9").and_then(|_| s.local_addr())).map(|a| a.ip().to_string()).unwrap_or_default()
    }
}
