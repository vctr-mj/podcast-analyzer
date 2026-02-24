"""
Orquestador de extracción de conocimiento.
Coordina el pipeline: descarga -> Gemini (audio) -> Claude (LinkedIn).
"""

import logging
from pathlib import Path

from src.ai.claude_client import ClaudeClient
from src.ai.gemini_client import GeminiClient
from src.youtube.downloader import download_audio, extract_video_id, get_video_info

logger = logging.getLogger(__name__)


class KnowledgeExtractor:
    """Orquesta el proceso completo de extracción de conocimiento de un podcast."""

    def __init__(self):
        self.gemini = GeminiClient()
        self.claude = ClaudeClient()

    def process_video(self, video: dict) -> dict:
        """Procesa un video completo: descarga, analiza y genera contenido.

        Args:
            video: Dict con titulo, link, sobre del video.

        Returns:
            Dict con:
                - gemini_analysis: Análisis estructurado del audio
                - linkedin_result: Post de LinkedIn y metadata
                - audio_path: Path al archivo de audio
                - video_metadata: Metadata del video de YouTube
        """
        link = video["link"]
        video_id = extract_video_id(link)

        if not video_id:
            raise ValueError(f"URL de YouTube inválida: {link}")

        logger.info("=" * 60)
        logger.info("Procesando: %s", video["titulo"])
        logger.info("Video ID: %s", video_id)
        logger.info("=" * 60)

        # Paso 1: Obtener metadata del video
        logger.info("[1/4] Obteniendo metadata del video...")
        try:
            video_metadata = get_video_info(link)
            duration_str = video_metadata.get("duration_string", "desconocida")
            logger.info(
                "  Duración: %s | Canal: %s",
                duration_str,
                video_metadata.get("channel", "desconocido"),
            )
        except Exception as e:
            logger.warning("No se pudo obtener metadata: %s", e)
            video_metadata = {}

        # Paso 2: Descargar audio
        logger.info("[2/4] Descargando audio...")
        audio_path = download_audio(link, video_id)
        size_mb = audio_path.stat().st_size / (1024 * 1024)
        logger.info("  Audio: %s (%.1f MB)", audio_path.name, size_mb)

        # Paso 3: Analizar con Gemini
        logger.info("[3/4] Analizando audio con Gemini...")
        gemini_analysis = self.gemini.analyze_audio(audio_path, video)

        # Si hubo error de parseo, intentar refinar con Claude
        if "parse_error" in gemini_analysis:
            logger.warning("Análisis de Gemini tuvo errores, refinando con Claude...")
            gemini_analysis = self.claude.refine_analysis(gemini_analysis)

        self._log_analysis_summary(gemini_analysis)

        # Paso 4: Generar post de LinkedIn con Claude
        logger.info("[4/4] Generando post de LinkedIn con Claude...")
        linkedin_result = self.claude.generate_linkedin_post(
            gemini_analysis, video
        )

        logger.info(
            "Post generado: %d caracteres",
            len(linkedin_result.get("post_linkedin", "")),
        )

        return {
            "gemini_analysis": gemini_analysis,
            "linkedin_result": linkedin_result,
            "audio_path": audio_path,
            "video_metadata": video_metadata,
            "video_id": video_id,
        }

    def _log_analysis_summary(self, analysis: dict):
        """Muestra un resumen del análisis en los logs."""
        counts = {
            "Participantes": len(analysis.get("participantes", [])),
            "Temas": len(analysis.get("temas_principales", [])),
            "Frases": len(analysis.get("frases_destacadas", [])),
            "Libros": len(analysis.get("libros_mencionados", [])),
            "Anécdotas": len(analysis.get("anecdotas", [])),
            "Reflexiones": len(analysis.get("reflexiones_insights", [])),
            "Consejos": len(analysis.get("consejos_accionables", [])),
        }
        logger.info("  Resumen del análisis:")
        for key, count in counts.items():
            if count > 0:
                logger.info("    - %s: %d", key, count)
