"""
Formateador de posts para LinkedIn.
Aplica el template y ajusta el formato para optimizar engagement.
"""

import logging
from pathlib import Path

from config.settings import PROJECT_ROOT

logger = logging.getLogger(__name__)

TEMPLATE_PATH = PROJECT_ROOT / "templates" / "linkedin_post.txt"


def format_post(linkedin_result: dict, video_info: dict) -> str:
    """Formatea el post de LinkedIn final listo para copiar y pegar.

    Aplica ajustes finales:
    - Asegura que el link del video esté presente
    - Formatea hashtags
    - Limpia espacios y saltos de línea excesivos

    Args:
        linkedin_result: Dict de Claude con post_linkedin, hashtags, etc.
        video_info: Dict con titulo, link, sobre.

    Returns:
        String con el post formateado listo para copy-paste.
    """
    post = linkedin_result.get("post_linkedin", "")

    if not post:
        logger.warning("Post de LinkedIn vacío")
        return ""

    # Asegurar que el link del video esté presente
    video_link = video_info.get("link", "")
    if video_link and video_link not in post:
        post += f"\n\n{video_link}"

    # Limpiar saltos de línea excesivos (más de 2 seguidos)
    while "\n\n\n" in post:
        post = post.replace("\n\n\n", "\n\n")

    # Asegurar que los hashtags estén al final
    hashtags = linkedin_result.get("hashtags", [])
    if hashtags:
        hashtags_text = " ".join(hashtags)
        # Si los hashtags ya están en el post, no duplicar
        if hashtags_text not in post and hashtags[0] not in post:
            post += f"\n\n{hashtags_text}"

    return post.strip()


def get_post_stats(post: str) -> dict:
    """Obtiene estadísticas del post para validar que cumple con buenas prácticas.

    Returns:
        Dict con caracteres, lineas, tiene_hook, tiene_hashtags, etc.
    """
    lines = post.split("\n")
    non_empty_lines = [l for l in lines if l.strip()]

    return {
        "caracteres": len(post),
        "lineas": len(non_empty_lines),
        "tiene_hook": len(lines[0]) > 10 if lines else False,
        "tiene_hashtags": "#" in post,
        "tiene_link": "http" in post,
        "longitud_ok": 800 <= len(post) <= 3000,
    }


def print_post_preview(post: str, stats: dict):
    """Imprime una vista previa del post con estadísticas.

    Se usa para la confirmación interactiva antes de guardar.
    """
    separator = "=" * 50
    print(f"\n{separator}")
    print("VISTA PREVIA DEL POST DE LINKEDIN")
    print(separator)
    print(post)
    print(separator)
    print(f"Caracteres: {stats['caracteres']}")
    print(f"Líneas: {stats['lineas']}")
    print(f"Link incluido: {'Si' if stats['tiene_link'] else 'No'}")
    print(f"Hashtags: {'Si' if stats['tiene_hashtags'] else 'No'}")

    if not stats["longitud_ok"]:
        if stats["caracteres"] < 800:
            print("AVISO: El post es corto (< 800 caracteres)")
        else:
            print("AVISO: El post es largo (> 3000 caracteres)")

    print(separator)
