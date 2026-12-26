mod audio;
#[cfg(desktop)]
mod cola;
mod datos;
mod wifi;

use datos::{Cancion, Datos};
use serde_json::{json, Value};
use std::path::PathBuf;
use tauri::{ipc::Response, AppHandle, Emitter, Manager, State};

type R<T> = Result<T, String>;

#[cfg(desktop)]
struct Pc {
    cola: std::sync::Arc<cola::Cola>,
    compartir: std::sync::Arc<wifi::pc::Compartir>,
}

// ---------------------------------------------------------------- las dos

#[tauri::command(async)]
fn estado(app: AppHandle, datos: State<Datos>) -> Value {
    let mut v = json!({"movil": cfg!(mobile), "canciones": datos.biblioteca(), "cola": [], "karaoke": 0});
    #[cfg(desktop)]
    {
        let pc = app.state::<Pc>();
        v["cola"] = json!(pc.cola.ver());
        v["compartir"] = pc.compartir.ver();
        v["karaoke"] = json!(del_karaoke(&datos).len());
    }
    let _ = (&app, &mut v);
    v
}

#[tauri::command(async)]
fn letra(datos: State<Datos>, id: String) -> R<Value> {
    Ok(datos::leer(&datos.fichero(&id, "letra.json")?).unwrap_or(json!([])))
}

#[tauri::command(async)]
fn portada(datos: State<Datos>, id: String) -> R<Response> {
    std::fs::read(datos.fichero(&id, "portada.jpg")?).map(Response::new).map_err(|_| "Sin portada.".into())
}

fn fichero_de(pista: &str) -> &'static str {
    if pista == "musica" { "musica.m4a" } else { "audio.m4a" }
}

#[tauri::command(async)]
fn sitio(datos: State<Datos>, id: String, segundos: f64, oye: f64, pista: String) -> R<f64> {
    let c: Cancion = datos.cancion(&id)?;
    audio::sitio(&datos.fichero(&id, fichero_de(&pista))?, c.duracion, segundos, oye)
}

#[tauri::command(async)]
fn clip(datos: State<Datos>, id: String, pista: String, inicio: f64, segundos: f64) -> R<Response> {
    let m = audio::cortar(&datos.fichero(&id, fichero_de(&pista))?, inicio, segundos.clamp(0.05, 30.0))?;
    if m.is_empty() {
        return Err("Esa parte de la canción no se puede leer.".into());
    }
    Ok(Response::new(audio::a_bytes(&m, datos.cancion(&id)?.ganancia)))
}

#[tauri::command(async)]
fn borrar(app: AppHandle, datos: State<Datos>, id: String) -> R<()> {
    datos.borrar(&id)?;
    let _ = app.emit("cambio", ());
    Ok(())
}

#[tauri::command(async)]
fn copiar_del_pc(app: AppHandle, datos: State<Datos>, direccion: String, codigo: String) -> R<usize> {
    wifi::copiar(&datos, &direccion, &codigo, |hechas, total, titulo| {
        let _ = app.emit("copia", json!({"hechas": hechas, "total": total, "titulo": titulo}));
        let _ = app.emit("cambio", ());
    })
}

// ---------------------------------------------------------------- solo PC

#[cfg(desktop)]
mod pc {
    use super::*;

    #[tauri::command(async)]
    pub fn buscar(pc: State<Pc>, texto: String) -> R<Value> {
        pc.cola.pedir("buscar", &texto, |_| ())
    }

    #[tauri::command(async)]
    pub fn lista(app: AppHandle, pc: State<Pc>, r#ref: String) -> R<Value> {
        pc.cola.pedir("lista", &r#ref, |p| drop(app.emit("leyendo", p)))
    }

    #[tauri::command(async)]
    pub fn lista_csv(app: AppHandle, pc: State<Pc>, texto: String) -> R<Value> {
        pc.cola.pedir_con("csv", &texto, |p| drop(app.emit("leyendo", p)))
    }

    #[tauri::command(async)]
    pub fn anadir(pc: State<Pc>, canciones: Vec<Value>) -> usize {
        // «karaoke» es una ruta del disco: solo la pone importar_karaoke
        pc.cola.anadir(canciones.into_iter().filter(|c| c.get("karaoke").is_none()).collect())
    }

    #[tauri::command(async)]
    pub fn importar_karaoke(pc: State<Pc>, datos: State<Datos>) -> usize {
        pc.cola.anadir(del_karaoke(&datos))
    }

    #[tauri::command(async)]
    pub fn reintentar(pc: State<Pc>) {
        pc.cola.reintentar()
    }

    #[tauri::command(async)]
    pub fn quitar(pc: State<Pc>, id: Option<String>) {
        pc.cola.quitar(id.as_deref())
    }

    #[tauri::command(async)]
    pub fn compartir(pc: State<Pc>, activo: bool) -> R<()> {
        pc.compartir.activar(activo)
    }

    #[tauri::command(async)]
    pub fn cambiar_codigo(pc: State<Pc>) -> R<()> {
        pc.compartir.cambiar_codigo()
    }
}

/// Canciones de la app Karaoke que aún no están aquí con sus capas.
#[cfg(desktop)]
fn del_karaoke(datos: &Datos) -> Vec<Value> {
    let raiz = std::env::var_os("KARAOKE_DATA").map(PathBuf::from).unwrap_or_else(|| "/data/karaoke".into()).join("songs");
    std::fs::read_dir(raiz)
        .into_iter()
        .flatten()
        .flatten()
        .filter(|d| !d.file_name().to_string_lossy().starts_with('.') && d.path().join("music.m4a").exists() && d.path().join("voice.m4a").exists())
        .filter_map(|d| {
            let m: Value = datos::leer(&d.path().join("meta.json"))?;
            let id = m["id"].as_str()?;
            (!datos.cancion(id).is_ok_and(|c| c.capas)).then(|| json!({"id": id, "artista": m["artist"], "titulo": m["title"], "karaoke": d.path()}))
        })
        .collect()
}

#[cfg(desktop)]
fn raiz(app: &AppHandle) -> PathBuf {
    if let Some(d) = std::env::var_os("TRES_DECIMAS_DATOS") {
        return d.into();
    }
    // si hay un disco de datos montado en /data, las canciones van ahí
    let data = PathBuf::from("/data/tres-decimas");
    if std::fs::create_dir_all(&data).is_ok() {
        return data;
    }
    app.path().app_data_dir().expect("sin carpeta de datos")
}

#[cfg(mobile)]
fn raiz(app: &AppHandle) -> PathBuf {
    app.path().app_data_dir().expect("sin carpeta de datos")
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let b = tauri::Builder::default().setup(|app| {
        let datos = Datos::abrir(raiz(app.handle()))?;
        #[cfg(desktop)]
        {
            // el motor va dentro del ejecutable: así funciona igual instalado, suelto o en desarrollo
            let motor = datos.0.join("motor");
            std::fs::create_dir_all(&motor)?;
            std::fs::write(motor.join("letras.py"), include_str!("../../motor/letras.py"))?;
            std::fs::write(motor.join("motor.py"), include_str!("../../motor/motor.py"))?;
            let motor = motor.join("motor.py");
            let h = app.handle().clone();
            let cola = cola::Cola::abrir(datos.clone(), motor, Box::new(move || drop(h.emit("cambio", ()))));
            app.manage(Pc { cola, compartir: wifi::pc::Compartir::abrir(datos.clone()) });
        }
        app.manage(datos);
        Ok(())
    });
    #[cfg(desktop)]
    let b = b.invoke_handler(tauri::generate_handler![
        estado, letra, portada, sitio, clip, borrar, copiar_del_pc, pc::buscar, pc::lista, pc::lista_csv, pc::anadir, pc::importar_karaoke, pc::reintentar,
        pc::quitar, pc::compartir, pc::cambiar_codigo
    ]);
    #[cfg(mobile)]
    let b = b.invoke_handler(tauri::generate_handler![estado, letra, portada, sitio, clip, borrar, copiar_del_pc]);
    b.build(tauri::generate_context!()).expect("no se puede abrir Tres Décimas").run(|_app, _ev| {
        #[cfg(desktop)]
        if let tauri::RunEvent::Exit = _ev {
            _app.state::<Pc>().cola.parar();
        }
    });
}

#[cfg(test)]
mod pruebas;
