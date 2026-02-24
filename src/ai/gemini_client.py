"""
Cliente de Gemini para transcripción y análisis de audio de podcasts.
Usa la API de Google GenAI con soporte nativo de audio.
Gemini puede procesar hasta 9.5 horas de audio directamente.
"""

import json
import logging
import re
import time
from pathlib import Path

from google import genai
from google.genai import types
from google.genai.errors import ClientError

from config.settings import GEMINI_API_KEY, GEMINI_MODEL, MAX_RETRIES, RETRY_BASE_DELAY

logger = logging.getLogger(__name__)

# Prompt diseñado para extraer conocimiento estructurado del podcast
EXTRACTION_PROMPT = """Eres un experto en análisis de contenido de podcasts. Escucha atentamente este audio y extrae TODO el conocimiento valioso de forma estructurada.

CONTEXTO DEL VIDEO:
- Título: {titulo}
- Tema: {sobre}

INSTRUCCIONES:
Analiza el audio completo y genera un JSON con la siguiente estructura exacta. Sé exhaustivo y detallado.

{{
    "resumen_ejecutivo": "Resumen de 3-5 oraciones del contenido principal del podcast",

    "participantes": [
        {{
            "nombre": "Nombre completo de la persona",
            "rol": "Entrevistador/Invitado/Co-host",
            "descripcion": "Breve descripción de quién es (profesión, empresa, etc.)"
        }}
    ],

    "temas_principales": [
        {{
            "tema": "Nombre del tema discutido",
            "resumen": "Resumen detallado de lo discutido sobre este tema",
            "puntos_clave": ["punto 1", "punto 2"]
        }}
    ],

    "frases_destacadas": [
        {{
            "frase": "La frase textual o parafraseo cercano",
            "autor": "Quien la dijo",
            "contexto": "En qué momento o contexto se dijo"
        }}
    ],

    "libros_mencionados": [
        {{
            "titulo": "Título del libro",
            "autor": "Autor del libro",
            "contexto": "Por qué se mencionó o recomendó"
        }}
    ],

    "herramientas_recursos": [
        {{
            "nombre": "Nombre del recurso, herramienta, app, etc.",
            "tipo": "Libro/App/Herramienta/Podcast/etc.",
            "contexto": "Por qué se mencionó"
        }}
    ],

    "anecdotas": [
        {{
            "titulo_corto": "Título descriptivo de la anécdota",
            "narrador": "Quién la contó",
            "contenido": "Resumen detallado de la anécdota",
            "leccion": "Lección o moraleja si la hay"
        }}
    ],

    "reflexiones_insights": [
        {{
            "insight": "La reflexión o insight clave",
            "autor": "Quién lo expresó",
            "explicacion": "Explicación más detallada"
        }}
    ],

    "datos_estadisticas": [
        {{
            "dato": "El dato o estadística mencionada",
            "fuente": "Fuente si se mencionó",
            "contexto": "En qué contexto se mencionó"
        }}
    ],

    "consejos_accionables": [
        {{
            "consejo": "El consejo práctico dado",
            "autor": "Quién lo dio",
            "aplicacion": "Cómo aplicarlo"
        }}
    ]
}}

REGLAS:
1. Si una categoría no tiene contenido, usa una lista vacía []
2. Sé fiel al contenido original - no inventes información
3. Captura frases textuales cuando sea posible
4. Incluye TODOS los libros, herramientas y recursos mencionados
5. Las reflexiones deben ser ideas profundas, no observaciones triviales
6. Responde SOLO con el JSON, sin texto adicional antes o después
"""


class GeminiClient:
    """Cliente para análisis de audio con Gemini."""

    def __init__(self):
        self.client = genai.Client(api_key=GEMINI_API_KEY)

    def analyze_audio(self, audio_path: Path, video_info: dict) -> dict:
        """Analiza un archivo de audio y extrae conocimiento estructurado.

        Args:
            audio_path: Ruta al archivo de audio.
            video_info: Dict con titulo y sobre del video.

        Returns:
            Dict con el análisis estructurado del podcast.
        """
        logger.info("Subiendo audio a Gemini: %s", audio_path.name)

        # Subir el archivo de audio a Gemini
        audio_file = self._upload_file(audio_path)

        # Preparar el prompt con contexto del video
        prompt = EXTRACTION_PROMPT.format(
            titulo=video_info.get("titulo", "Sin título"),
            sobre=video_info.get("sobre", "Sin descripción"),
        )

        logger.info(
            "Enviando audio a Gemini (%s) para análisis...", GEMINI_MODEL
        )

        response = None
        try:
            response = self._generate_with_retry(audio_file, prompt)

            # Parsear respuesta JSON
            raw_text = response.text.strip()

            # Limpiar marcadores de código si los hay
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            raw_text = raw_text.strip()

            analysis = json.loads(raw_text)
            logger.info(
                "Análisis completado. Categorías extraídas: %s",
                list(analysis.keys()),
            )

            return analysis

        except json.JSONDecodeError as e:
            logger.error("Error parseando JSON de Gemini: %s", e)
            raw_response = response.text if response else ""
            logger.debug("Respuesta raw: %s", raw_response[:500])
            # Retornar estructura mínima con el texto raw
            return {
                "resumen_ejecutivo": raw_response[:1000],
                "raw_response": raw_response,
                "parse_error": str(e),
                "participantes": [],
                "temas_principales": [],
                "frases_destacadas": [],
                "libros_mencionados": [],
                "herramientas_recursos": [],
                "anecdotas": [],
                "reflexiones_insights": [],
                "datos_estadisticas": [],
                "consejos_accionables": [],
            }
        except Exception as e:
            logger.error("Error en análisis de Gemini: %s", e)
            raise
        finally:
            # Limpiar el archivo subido
            self._delete_file(audio_file)

    def _generate_with_retry(self, audio_file, prompt: str):
        """Llama a generate_content con retry automático para errores 429.

        Usa backoff exponencial: espera el delay sugerido por la API,
        o RETRY_BASE_DELAY * 2^intento si no hay sugerencia.
        """
        last_exception = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                return self.client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=[
                        types.Content(
                            parts=[
                                types.Part.from_uri(
                                    file_uri=audio_file.uri,
                                    mime_type=audio_file.mime_type,
                                ),
                                types.Part.from_text(text=prompt),
                            ]
                        )
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0.3,
                        max_output_tokens=8192,
                    ),
                )
            except ClientError as e:
                if e.code != 429:
                    raise

                last_exception = e

                if attempt >= MAX_RETRIES:
                    logger.error(
                        "Cuota agotada tras %d reintentos. Abortando.",
                        MAX_RETRIES,
                    )
                    raise

                delay = self._extract_retry_delay(e) or (
                    RETRY_BASE_DELAY * (2 ** attempt)
                )
                logger.warning(
                    "Rate limit alcanzado (429). Reintento %d/%d en %ds...",
                    attempt + 1,
                    MAX_RETRIES,
                    delay,
                )
                time.sleep(delay)

        # No debería llegar aquí, pero por seguridad
        raise last_exception

    @staticmethod
    def _extract_retry_delay(error: ClientError) -> int | None:
        """Extrae el retryDelay sugerido por la API desde el mensaje de error.

        Busca patrones como 'Please retry in 54.42s' o 'retryDelay: 54s'.
        """
        error_str = str(error)

        # Patrón: "Please retry in XXs" o "Please retry in XX.XXs"
        match = re.search(r"retry in (\d+(?:\.\d+)?)s", error_str, re.IGNORECASE)
        if match:
            return int(float(match.group(1))) + 1  # +1 segundo de margen

        # Patrón: "retryDelay": "XXs"
        match = re.search(r"retryDelay.*?(\d+(?:\.\d+)?)s", error_str)
        if match:
            return int(float(match.group(1))) + 1

        return None

    def _upload_file(self, file_path: Path):
        """Sube un archivo a la API de Gemini y espera a que esté listo."""
        uploaded = self.client.files.upload(file=file_path)
        logger.info("Archivo subido: %s (state: %s)", uploaded.name, uploaded.state)

        # Esperar a que el archivo esté procesado
        while uploaded.state == "PROCESSING":
            logger.debug("Esperando procesamiento del archivo...")
            time.sleep(5)
            uploaded = self.client.files.get(name=uploaded.name)

        if uploaded.state == "FAILED":
            raise RuntimeError(
                f"Error procesando archivo en Gemini: {uploaded.state}"
            )

        logger.info("Archivo listo para análisis: %s", uploaded.name)
        return uploaded

    def _delete_file(self, uploaded_file):
        """Elimina un archivo subido a Gemini para liberar espacio."""
        try:
            self.client.files.delete(name=uploaded_file.name)
            logger.debug("Archivo eliminado de Gemini: %s", uploaded_file.name)
        except Exception as e:
            logger.warning(
                "No se pudo eliminar archivo de Gemini: %s", e
            )
