//! Lo delicado: cortes exactos, nombres que llegan de la red y la copia por wifi de punta a punta.

use crate::{audio, datos::*, wifi};
use std::{path::PathBuf, process::Command};

fn carpeta(n: &str) -> Datos {
    let d = std::env::temp_dir().join(format!("tres-decimas-{n}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&d);
    Datos::abrir(d).unwrap()
}

/// 3 s de silencio y luego un tono: el corte que empiece en 3 s tiene que sonar desde el principio.
fn cancion(d: &Datos, id: &str) -> PathBuf {
    let b = d.borrador(id).unwrap();
    let a = b.join("audio.m4a");
    let ok = Command::new("ffmpeg")
        .args(["-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:r=44100:d=9,volume=4,adelay=3000", "-ac", "2", "-c:a", "aac"])
        .arg(&a)
        .status()
        .unwrap();
    assert!(ok.success());
    let c = Cancion { id: id.into(), artista: "Ártista".into(), titulo: "Título".into(), disco: String::new(), ano: 0, duracion: 12.0, letra: "no".into(), capas: false, ganancia: 0.0, portada: false, rev: 7 };
    escribir(&b.join("meta.json"), &c).unwrap();
    d.publicar(id).unwrap();
    d.fichero(id, "audio.m4a").unwrap()
}

#[test]
fn el_corte_dura_lo_que_dice_y_empieza_donde_dice() {
    let d = carpeta("corte");
    let a = cancion(&d, "a");
    let rms = |m: &[f32]| (m.iter().map(|x| x * x).sum::<f32>() / m.len() as f32).sqrt();
    for s in [0.3, 0.5, 1.0, 10.0] {
        assert_eq!(audio::cortar(&a, 0.7, s).unwrap().len(), (s * 44100.0) as usize * 2, "{s}");
    }
    assert!(rms(&audio::cortar(&a, 2.6, 0.3).unwrap()) < 0.01);
    assert!(rms(&audio::cortar(&a, 3.1, 0.3).unwrap()) > 0.1);
    let m = audio::cortar(&a, 2.0, 2.0).unwrap();
    let empieza = m.iter().position(|x| x.abs() > 0.05).unwrap() as f64 / 88200.0;
    assert!((empieza - 1.0).abs() < 0.03, "{empieza}");
    assert!(audio::cortar(&a, 11.9, 1.0).unwrap().len() < 88200);
    for _ in 0..20 {
        assert!(audio::sitio(&a, 12.0, 5.0, 0.3).unwrap() > 2.0); // nunca en el silencio
    }
}

#[test]
fn los_nombres_no_salen_de_su_carpeta() {
    let d = carpeta("nombres");
    for malo in ["", "..", "../x", "a/b", "/etc", ".a", "-a", "a.b"] {
        assert!(d.fichero(malo, "meta.json").is_err(), "{malo}");
    }
    assert!(d.fichero("a", "../cola.json").is_err());
    assert!(d.fichero("margø-東京", "meta.json").is_ok());
}

#[test]
fn el_movil_copia_lo_que_falta_solo_con_el_codigo() {
    let (pc, movil) = (carpeta("pc"), carpeta("movil"));
    cancion(&pc, "margø-東京");
    let c = wifi::pc::Compartir::abrir(pc.clone());
    c.activar(true).unwrap();
    let codigo = c.ver()["codigo"].as_str().unwrap().to_string();
    let copiar = |cod: &str| wifi::copiar(&movil, "127.0.0.1", cod, |_, _, _| ());
    assert!(copiar("MALO").unwrap_err().contains("código"));
    assert!(movil.biblioteca().is_empty());
    assert_eq!(copiar(&format!(" {} ", codigo.to_lowercase())), Ok(1));
    assert_eq!(copiar(&codigo), Ok(0)); // ya la tiene
    assert_eq!(std::fs::read(pc.fichero("margø-東京", "audio.m4a").unwrap()).unwrap(), std::fs::read(movil.fichero("margø-東京", "audio.m4a").unwrap()).unwrap());
    for _ in 0..20 {
        let _ = copiar("MALO");
    }
    assert!(copiar(&codigo).unwrap_err().contains("Demasiados"));
    c.cambiar_codigo().unwrap();
    assert_eq!(copiar(c.ver()["codigo"].as_str().unwrap()), Ok(0));
    c.activar(false).unwrap();
}
