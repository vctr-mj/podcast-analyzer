"""
Descarga audio de videos de YouTube usando yt-dlp.
Extrae solo el audio en formato m4a (nativo, sin re-encoding).
"""

import logging
import re
from pathlib import Path

import yt_dlp

from config.settings import AUDIO_DIR, MAX_AUDIO_SIZE_BYTES

logger = logging.getLogger(__name__)


def extract_video_id(url: str) -> str | None:
    """Extrae el ID del video de una URL de YouTube.

    Soporta formatos:
        - https://www.youtube.com/watch?v=VIDEO_ID
        - https://youtu.be/VIDEO_ID
        - https://www.youtube.com/embed/VIDEO_ID
    """
    patterns = [
        r"(?:v=|/v/|youtu\.be/|/embed/)([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def download_audio(video_url: str, video_id: str | None = None) -> Path:
    """Descarga el audio de un video de YouTube.

    Args:
        video_url: URL del video de YouTube.
        video_id: ID del video (opcional, se extrae de la URL si no se da).

    Returns:
        Path al archivo de audio descargado.

    Raises:
        ValueError: Si la URL no es válida.
        RuntimeError: Si la descarga falla.
    """
    if video_id is None:
        video_id = extract_video_id(video_url)
        if not video_id:
            raise ValueError(f"No se pudo extraer el video ID de: {video_url}")

    output_path = AUDIO_DIR / f"{video_id}.m4a"

    # Si ya existe, no descargar de nuevo
    if output_path.exists():
        size_mb = output_path.stat().st_size / (1024 * 1024)
        logger.info(
            "Audio ya descargado: %s (%.1f MB)", output_path.name, size_mb
        )
        return output_path

    logger.info("Descargando audio de: %s", video_url)

    ydl_opts = {
        # Extraer solo audio, preferir m4a (nativo de YouTube)
        "format": "bestaudio[ext=m4a]/bestaudio",
        "outtmpl": str(AUDIO_DIR / f"{video_id}.%(ext)s"),
        # No postprocesar (evitar re-encoding innecesario)
        "postprocessors": [],
        # Progreso
        "quiet": False,
        "no_warnings": False,
        # Limitar tamaño
        "max_filesize": MAX_AUDIO_SIZE_BYTES,
        # Reintentos
        "retries": 3,
        "fragment_retries": 3,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)

            # yt-dlp puede cambiar la extensión
            actual_ext = info.get("ext", "m4a")
            actual_path = AUDIO_DIR / f"{video_id}.{actual_ext}"

            if actual_path.exists():
                size_mb = actual_path.stat().st_size / (1024 * 1024)
                logger.info(
                    "Audio descargado: %s (%.1f MB)", actual_path.name, size_mb
                )
                return actual_path

            # Fallback: buscar cualquier archivo con el video_id
            for f in AUDIO_DIR.iterdir():
                if f.stem == video_id:
                    size_mb = f.stat().st_size / (1024 * 1024)
                    logger.info(
                        "Audio descargado: %s (%.1f MB)", f.name, size_mb
                    )
                    return f

            raise RuntimeError(
                f"Descarga completada pero no se encontró el archivo para {video_id}"
            )

    except Exception as e:
        logger.error("Error descargando audio de %s: %s", video_url, e)
        # Limpiar archivo parcial si existe
        for f in AUDIO_DIR.iterdir():
            if f.stem == video_id and f.suffix == ".part":
                f.unlink()
                logger.debug("Archivo parcial eliminado: %s", f.name)
        raise RuntimeError(f"Error descargando audio: {e}") from e


def get_video_info(video_url: str) -> dict:
    """Obtiene metadatos del video sin descargarlo.

    Returns:
        Dict con title, duration, channel, description, etc.
    """
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_url, download=False)

    return {
        "title": info.get("title", ""),
        "duration": info.get("duration", 0),
        "duration_string": info.get("duration_string", ""),
        "channel": info.get("channel", ""),
        "uploader": info.get("uploader", ""),
        "description": info.get("description", ""),
        "upload_date": info.get("upload_date", ""),
        "view_count": info.get("view_count", 0),
        "thumbnail": info.get("thumbnail", ""),
    }
