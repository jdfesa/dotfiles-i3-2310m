# Background YouTube player

## Usage

1. Copiar un enlace a un video o directo público de YouTube en Helium.
2. Abrir Rofi con **Super+Space**, buscar **Play YouTube Link**, pegar el
   enlace en **YouTube URL** con **Ctrl+V** y pulsar **Enter**.
3. Elegir **Audio Only** (primera opción) para escuchar sin decodificar la
   imagen, o **Video** para verla. La ventana de mpv permanece disponible en
   ambos modos. Cambiar a otro escritorio de i3 o aplicación no lo pausa.
4. Volver a la ventana de mpv y pulsar **Space** para pausar o reanudar;
   **q** o el cierre normal de la ventana termina la reproducción.

Se admite un solo video, directo o Short, también desde un enlace de
YouTube Music o `youtu.be`. Se conserva el identificador de video, no la
lista de reproducción, la marca de tiempo ni los parámetros compartidos.
**Escape** cancela sin iniciar mpv. No se lee el portapapeles automáticamente.

El modo **Video** elige H.264 hasta 720p60 y usa OpenGL con VA-API para la
Intel HD 3000. Si el enlace no ofrece H.264 compatible, usar **Audio Only**
o Helium en vez de seleccionar silenciosamente VP9 o AV1. El modo de audio
prefiere un flujo de sólo audio y usa los controles nativos de mpv, sin
portadas. No se leen cookies ni se cambia la configuración de Helium,
la salida ALSA o el volumen del mezclador USB. No hay servicios, arranque
automático ni una instancia que siga ejecutándose al cerrar la ventana.

La reproducción directa no utiliza la extensión de Helium ni ofrece una
garantía de bloquear anuncios o saltar patrocinios. Conservar Helium con su
extensión para enlaces que requieran cuenta, cambien su formato o no
funcionen por esta vía.

## Dependencies and installation

Usar `mpv` (Debian 13, 0.40.0) e `i965-va-driver` (2.4.1) de
los repositorios Debian ya configurados. Rofi, Python 3, curl, unzip y
los certificados ya forman parte de la instalación de referencia.
El auxiliar de extracción usa el ejecutable Unix de
[yt-dlp 2026.11.23](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.11.23)
y el binario Linux amd64 de
[Deno v2.9.8](https://github.com/denoland/deno/releases/tag/v2.9.8).
El primero incluye los resolutores EJS; Deno se ejecuta sólo cuando
yt-dlp necesita resolver desafíos JavaScript de YouTube.

Simular primero y revisar dependencias, espacio y ausencia de
actualizaciones o bajas no relacionadas. No añadir repositorios ni
recomendados para esta función:

```sh
apt-get -s install --no-install-recommends mpv i965-va-driver
sudo apt-get install --no-install-recommends mpv i965-va-driver
```

Desde la raíz del checkout, preparar los binarios en privado como `jd`.
Si `/opt/bgh-youtube-player` ya existe, revisar sus permisos y respaldar
sus archivos fuera del árbol activo antes de sustituirlos. Instalar como
archivos regulares `root:root 755`; no ejecutar binarios del proveedor
como root ni ponerlos en el PATH general:

```sh
(
    set -eu
    umask 077
    sums="$PWD/config/youtube-player/runtime-sha256.txt"
    stage=$(mktemp -d)
    trap 'rm -rf -- "$stage"' EXIT
    cd "$stage"
    curl -fsSLO https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.23/yt-dlp
    curl -fsSLO https://github.com/denoland/deno/releases/download/v2.9.8/deno-x86_64-unknown-linux-gnu.zip
    sha256sum --check "$sums"
    unzip -q deno-x86_64-unknown-linux-gnu.zip deno
    sudo install -d -o root -g root -m 755 /opt/bgh-youtube-player
    sudo install -T -o root -g root -m 755 yt-dlp /opt/bgh-youtube-player/yt-dlp
    sudo install -T -o root -g root -m 755 deno /opt/bgh-youtube-player/deno
    cmp yt-dlp /opt/bgh-youtube-player/yt-dlp
    cmp deno /opt/bgh-youtube-player/deno
)
```

El SHA-256 fijado se verifica antes de extraer o instalar. Actualizar
manualmente revisando versión, procedencia, hashes y reproducción real; no
usar `latest` ni actualizar desde el lanzador. APT mantiene sólo sus
paquetes Debian.

Con las dependencias comprobadas, revisar y aplicar sólo el enlace de
[User configuration links](user-config-links.md). El ejecutable permanece
en el checkout según el [Manifest](../config/manifest.json).

```sh
entry=config/youtube-player/bgh-youtube-player.desktop
python3 tools/link-user-config.py --source "$entry"
backup="$HOME/.local/state/bgh-config-backups/youtube-player-$(date -u +%Y%m%dT%H%M%SZ)"
python3 tools/link-user-config.py --source "$entry" --apply --backup-dir "$backup"
```

## Verification

```sh
mpv --version
/opt/bgh-youtube-player/yt-dlp --version
/opt/bgh-youtube-player/deno --version
readlink "$HOME/.local/share/applications/bgh-youtube-player.desktop"
stat -Lc '%U:%G %a %n' /opt/bgh-youtube-player/yt-dlp /opt/bgh-youtube-player/deno
desktop-file-validate config/youtube-player/bgh-youtube-player.desktop
python3 -B -m unittest discover -s tests -p test_youtube_player.py
```

Desde la sesión Xorg/i3 activa, `scripts/play-youtube-link.py --preview`
permite probar ambos cuadros de Rofi y **Escape** sin abrir el video.
Para una prueba audible, elegir y reproducir un enlace localmente a un
volumen cómodo. Verificar que **Audio Only** conserva una ventana y que
**Space** y **q** funcionan al volver desde otro escritorio. En
**Video**, **i** permite inspeccionar el códec y el decodificador; si
falta sonido, consultar [USB audio](audio-setup.md).

## Porting and maintenance

- [`youtube-playback.py`](../scripts/youtube-playback.py) valida el enlace con
  `video_id_from_url` y arma el argumento canónico y el resto de `argv` con
  `mpv_command`. No abre ventanas, accede al disco ni crea procesos. Las rutas
  de binarios y las opciones de plataforma se reciben del adaptador, no del
  texto pegado.
- [`play-youtube-link.py`](../scripts/play-youtube-link.py) es el adaptador
  de esta portátil: Rofi, rutas instaladas, opciones X11/ALSA/VA-API y
  controles de la ventana. Carga el módulo sólo al aceptar un enlace y se
  reemplaza por mpv al reproducir. No añade requisitos al arranque ni deja
  un proceso Python junto al reproductor.

Para usar otra interfaz o plataforma, conservar la validación y construir un
adaptador con las rutas y opciones adecuadas para su reproductor. Mantener
ambos archivos juntos y probar por separado el módulo sin escritorio y el
adaptador de destino; esta separación no implica que otros entornos estén
comprobados. Para cambiar los formatos compartidos, ajustar el módulo y sus
pruebas, no duplicar los selectores en cada interfaz.

## Recovery

Cerrar la ventana de mpv. Revertir sólo el enlace con
`python3 tools/link-user-config.py --rollback "$backup/journal.json"`
usando el directorio privado de este despliegue. Restaurar los binarios
respaldados o, si no existían, retirar los dos archivos regulares de
`/opt/bgh-youtube-player/` y su directorio vacío. No hay que recargar i3.
No retirar bibliotecas compartidas: si mpv o i965 se instalaron únicamente
para este flujo, simular su retirada con APT y revisar la lista antes de
aplicar, sin ejecutar `autoremove` a ciegas.
