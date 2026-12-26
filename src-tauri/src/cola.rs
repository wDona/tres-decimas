//! La cola del PC: baja y prepara canciones con el motor de Python, varias a la vez.

use crate::datos::{escribir, id_valido, leer, Datos};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{
    fs::OpenOptions,
    io::{BufRead, BufReader, Write},
    path::PathBuf,
    process::{Child, Command, Stdio},
    sync::{Arc, Condvar, Mutex},
};

const A_LA_VEZ: usize = 6; // casi todo es esperar a la red; con más, YouTube empieza a bloquear

#[derive(Clone, Serialize, Deserialize)]
pub struct Encargo {
    pub id: String,
    pub artista: String,
    pub titulo: String,
    /// «espera», «marcha» o «fallo»
    pub estado: String,
    #[serde(default)]
    pub paso: String,
    /// distingue este encargo de otro anterior de la misma canción
    #[serde(skip)]
    pub turno: u64,
    /// lo que se le pasa al motor tal cual llegó del catálogo
    pub datos: Value,
}

#[derive(Default)]
struct Dentro {
    encargos: Vec<Encargo>,
    procesos: Vec<(String, u32)>,
    turnos: u64,
    parando: bool,
}

type Avisar = Box<dyn Fn() + Send + Sync>;

pub struct Cola {
    datos: Datos,
    motor: PathBuf,
    dentro: Mutex<Dentro>,
    despierta: Condvar,
    avisar: Avisar,
}

impl Cola {
    pub fn abrir(datos: Datos, motor: PathBuf, avisar: Avisar) -> Arc<Self> {
        datos.limpiar_borradores();
        let mut encargos: Vec<Encargo> = leer(&datos.0.join("cola.json")).unwrap_or_default();
        for e in encargos.iter_mut().filter(|e| e.estado == "marcha") {
            e.estado = "espera".into(); // se cerró la app a mitad
        }
        let cola = Arc::new(Self { datos, motor, dentro: Mutex::new(Dentro { encargos, ..Default::default() }), despierta: Condvar::new(), avisar });
        for _ in 0..A_LA_VEZ {
            let c = cola.clone();
            std::thread::spawn(move || loop {
                c.siguiente()
            });
        }
        cola
    }

    pub fn ver(&self) -> Vec<Encargo> {
        self.dentro.lock().unwrap().encargos.clone()
    }

    fn cambiar<T>(&self, f: impl FnOnce(&mut Dentro) -> T) -> T {
        let r = {
            let mut d = self.dentro.lock().unwrap();
            let r = f(&mut d);
            if let Err(e) = escribir(&self.datos.0.join("cola.json"), &d.encargos) {
                eprintln!("cola: {e}");
            }
            r
        };
        self.despierta.notify_all();
        (self.avisar)();
        r
    }

    /// Cuántas entran de verdad: ni las que ya están ni las que ya esperan.
    pub fn anadir(&self, canciones: Vec<Value>) -> usize {
        self.cambiar(|d| {
            let mut n = 0;
            for c in canciones {
                let texto = |k: &str| c[k].as_str().unwrap_or_default().to_string();
                let (id, artista, titulo) = (texto("id"), texto("artista"), texto("titulo"));
                if !id_valido(&id) || titulo.is_empty() || self.datos.cancion(&id).is_ok_and(|x| x.capas || c["karaoke"].is_null()) || d.encargos.iter().any(|e| e.id == id) {
                    continue;
                }
                d.encargos.push(Encargo { id, artista, titulo, estado: "espera".into(), paso: String::new(), turno: 0, datos: c });
                n += 1;
            }
            n
        })
    }

    pub fn reintentar(&self) {
        self.cambiar(|d| {
            for e in d.encargos.iter_mut().filter(|e| e.estado == "fallo") {
                (e.estado, e.paso) = ("espera".into(), String::new());
            }
        })
    }

    /// Sin `id`, quita todo lo que falta.
    pub fn quitar(&self, id: Option<&str>) {
        self.cambiar(|d| {
            let fuera = |x: &str| id.is_none_or(|i| i == x);
            d.encargos.retain(|e| !fuera(&e.id));
            d.procesos.iter().filter(|p| fuera(&p.0)).for_each(|p| matar(p.1));
        })
    }

    pub fn parar(&self) {
        let mut d = self.dentro.lock().unwrap();
        d.parando = true;
        d.procesos.iter().for_each(|p| matar(p.1));
    }

    fn siguiente(&self) {
        let e = {
            let mut d = self.dentro.lock().unwrap();
            loop {
                // si la misma canción aún se está parando en el otro hilo, que acabe antes
                let Dentro { encargos, procesos, turnos, parando } = &mut *d;
                let libre = |e: &&mut Encargo| e.estado == "espera" && !procesos.iter().any(|p| p.0 == e.id);
                if let Some(e) = encargos.iter_mut().find(libre).filter(|_| !*parando) {
                    *turnos += 1;
                    (e.estado, e.turno) = ("marcha".into(), *turnos);
                    break e.clone();
                }
                d = self.despierta.wait(d).unwrap();
            }
        };
        (self.avisar)();
        let r = self.preparar(&e);
        if self.dentro.lock().unwrap().parando {
            return; // se cierra la app: queda «en marcha» y se retoma al abrir
        }
        self.cambiar(|d| {
            d.procesos.retain(|p| p.0 != e.id);
            let Some(i) = d.encargos.iter().position(|x| x.id == e.id && x.turno == e.turno) else {
                let _ = std::fs::remove_dir_all(self.datos.canciones().join(format!(".{}", e.id))); // la quitaron a mitad
                return;
            };
            match r.and_then(|_| self.datos.publicar(&e.id)) {
                Ok(()) => drop(d.encargos.remove(i)),
                Err(m) => (d.encargos[i].estado, d.encargos[i].paso) = ("fallo".into(), m),
            }
        });
    }

    fn preparar(&self, e: &Encargo) -> Result<(), String> {
        let d = self.datos.borrador(&e.id)?;
        let destino = d.to_string_lossy();
        let origen = e.datos["karaoke"].as_str();
        let args: Vec<&str> = match origen {
            Some(o) => vec!["karaoke", o, &destino],
            None => vec!["preparar", &destino],
        };
        let mut p = self.lanzar(&args)?;
        {
            let mut dentro = self.dentro.lock().unwrap();
            if dentro.parando || !dentro.encargos.iter().any(|x| x.id == e.id && x.turno == e.turno) {
                matar(p.id()); // la quitaron justo ahora
            }
            dentro.procesos.push((e.id.clone(), p.id()));
        }
        if let Some(mut entrada) = p.stdin.take() {
            let _ = entrada.write_all(e.datos.to_string().as_bytes());
        }
        self.escuchar(p, |paso| {
            if let Some(x) = self.dentro.lock().unwrap().encargos.iter_mut().find(|x| x.id == e.id && x.turno == e.turno) {
                x.paso = paso.into();
            }
            (self.avisar)();
        })
        .map(|_| ())
    }

    /// Orden corta (buscar, leer una lista): devuelve lo que diga el motor.
    pub fn pedir(&self, orden: &str, arg: &str, paso: impl Fn(&str)) -> Result<Value, String> {
        let p = self.lanzar(&[orden, arg])?;
        self.escuchar(p, paso)
    }

    /// Como `pedir`, con un texto largo por la entrada.
    pub fn pedir_con(&self, orden: &str, entrada: &str, paso: impl Fn(&str)) -> Result<Value, String> {
        let mut p = self.lanzar(&[orden])?;
        if let Some(mut e) = p.stdin.take() {
            let _ = e.write_all(entrada.as_bytes()); // si el motor se cierra antes, lo cuenta `escuchar`
        }
        self.escuchar(p, paso)
    }

    fn lanzar(&self, args: &[&str]) -> Result<Child, String> {
        let registro = OpenOptions::new().create(true).append(true).open(self.datos.0.join("motor.log")).map_err(|e| e.to_string())?;
        let mut c = Command::new("uv");
        c.args(["run", "-q", "--script"]).arg(&self.motor).args(args).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(registro);
        #[cfg(unix)]
        std::os::unix::process::CommandExt::process_group(&mut c, 0); // para poder parar también lo que lance
        c.spawn().map_err(|_| "Falta «uv». Instálalo para poder añadir canciones: https://docs.astral.sh/uv".into())
    }

    fn escuchar(&self, mut p: Child, paso: impl Fn(&str)) -> Result<Value, String> {
        let mut r = Err("El motor se ha cerrado antes de tiempo.".to_string());
        for linea in BufReader::new(p.stdout.take().unwrap()).lines().map_while(Result::ok) {
            let Ok(v) = serde_json::from_str::<Value>(&linea) else { continue };
            match v["ev"].as_str() {
                Some("paso") => paso(v["texto"].as_str().unwrap_or_default()),
                Some("hecho") => r = Ok(v),
                Some("error") => r = Err(v["texto"].as_str().unwrap_or("Algo ha fallado.").into()),
                _ => {}
            }
        }
        let _ = p.wait();
        r
    }
}

fn matar(pid: u32) {
    #[cfg(unix)]
    unsafe {
        libc::kill(-(pid as i32), libc::SIGKILL);
    }
    #[cfg(not(unix))]
    let _ = pid; // ponytail: en Windows termina lo que tenga a medias y se descarta
}
