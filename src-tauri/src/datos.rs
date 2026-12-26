//! Lo que hay en el disco: una carpeta por canción, con meta.json, letra.json, portada.jpg y los audios.

use serde::{de::DeserializeOwned, Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
};

pub const FICHEROS: [&str; 6] = ["audio.m4a", "letra.json", "meta.json", "musica.m4a", "portada.jpg", "voz.m4a"];

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Cancion {
    pub id: String,
    pub artista: String,
    pub titulo: String,
    #[serde(default)]
    pub disco: String,
    #[serde(default)]
    pub ano: u32,
    pub duracion: f64,
    /// «tiempos», «texto» o «no»
    pub letra: String,
    #[serde(default)]
    pub capas: bool,
    /// dB que hay que darle para que todas suenen igual de fuerte
    #[serde(default)]
    pub ganancia: f32,
    #[serde(default)]
    pub portada: bool,
    #[serde(default)]
    pub rev: u64,
}

/// Los nombres llegan de la red y de la pantalla: aquí solo pasan letras, números y guiones, así que nunca salen de su carpeta.
pub fn id_valido(id: &str) -> bool {
    !id.is_empty() && id.len() <= 400 && !id.starts_with('-') && id.chars().all(|c| c.is_alphanumeric() || c == '-')
}

pub fn leer<T: DeserializeOwned>(p: &Path) -> Option<T> {
    serde_json::from_slice(&fs::read(p).ok()?).ok()
}

pub fn escribir<T: Serialize>(p: &Path, v: &T) -> Result<(), String> {
    let tmp = p.with_extension("tmp");
    fs::write(&tmp, serde_json::to_vec(v).map_err(|e| e.to_string())?)
        .and_then(|_| fs::rename(&tmp, p))
        .map_err(|e| format!("No se puede guardar: {e}"))
}

#[derive(Clone)]
pub struct Datos(pub PathBuf);

impl Datos {
    pub fn abrir(raiz: PathBuf) -> Result<Self, String> {
        fs::create_dir_all(raiz.join("canciones")).map_err(|e| format!("No se puede crear {}: {e}", raiz.display()))?;
        Ok(Self(raiz))
    }

    pub fn canciones(&self) -> PathBuf {
        self.0.join("canciones")
    }

    pub fn fichero(&self, id: &str, nombre: &str) -> Result<PathBuf, String> {
        if !id_valido(id) || !FICHEROS.contains(&nombre) {
            return Err("Esa canción no existe.".into());
        }
        Ok(self.canciones().join(id).join(nombre))
    }

    pub fn cancion(&self, id: &str) -> Result<Cancion, String> {
        leer(&self.fichero(id, "meta.json")?).ok_or_else(|| "Esa canción ya no está.".into())
    }

    pub fn biblioteca(&self) -> Vec<Cancion> {
        let mut v: Vec<Cancion> = fs::read_dir(self.canciones())
            .into_iter()
            .flatten()
            .flatten()
            .filter(|d| id_valido(&d.file_name().to_string_lossy()))
            .filter_map(|d| leer(&d.path().join("meta.json")))
            .collect();
        v.sort_by_key(|c| std::cmp::Reverse(c.rev));
        v
    }

    /// Carpeta de trabajo vacía para una canción a medias.
    pub fn borrador(&self, id: &str) -> Result<PathBuf, String> {
        if !id_valido(id) {
            return Err("Esa canción no existe.".into());
        }
        let d = self.canciones().join(format!(".{id}"));
        let _ = fs::remove_dir_all(&d);
        fs::create_dir_all(&d).map_err(|e| format!("No se puede guardar: {e}"))?;
        Ok(d)
    }

    /// El borrador pasa a ser la canción, de golpe: nunca se ve a medias.
    pub fn publicar(&self, id: &str) -> Result<(), String> {
        let (de, a) = (self.canciones().join(format!(".{id}")), self.canciones().join(id));
        let _ = fs::remove_dir_all(&a);
        fs::rename(de, a).map_err(|e| format!("No se puede guardar: {e}"))
    }

    pub fn borrar(&self, id: &str) -> Result<(), String> {
        self.fichero(id, "meta.json")?;
        fs::remove_dir_all(self.canciones().join(id)).map_err(|e| format!("No se puede borrar: {e}"))
    }

    pub fn limpiar_borradores(&self) {
        for d in fs::read_dir(self.canciones()).into_iter().flatten().flatten() {
            if d.file_name().to_string_lossy().starts_with('.') {
                let _ = fs::remove_dir_all(d.path());
            }
        }
    }
}
