"""
Cliente de Claude (Anthropic) para refinamiento de análisis
y generación de contenido optimizado para LinkedIn.
"""

import json
import logging

import anthropic

from config.settings import ANTHROPIC_API_KEY, CLAUDE_MODEL

logger = logging.getLogger(__name__)

LINKEDIN_PROMPT = """Eres un experto en creación de contenido para LinkedIn en español. Tu especialidad es convertir insights de podcasts en posts virales y valiosos.

DATOS DEL ANÁLISIS DEL PODCAST:
{analysis_json}

INFORMACIÓN DEL VIDEO:
- Título: {titulo}
- Link de YouTube: {link}
- Tema: {sobre}

PARTICIPANTES DEL PODCAST:
{participantes_text}

INSTRUCCIONES:
Genera UN post de LinkedIn optimizado para engagement que extraiga lo más valioso del podcast. El post debe:

1. **HOOK** (primera línea): Una frase impactante, pregunta provocadora o dato sorprendente que detenga el scroll. NO uses emojis en el hook.

2. **CUERPO**: Desarrolla 3-5 insights clave del podcast de forma narrativa. Cada punto debe:
   - Ser accionable o provocar reflexión
   - Incluir contexto suficiente para entenderse sin ver el podcast
   - Usar frases textuales del podcast cuando sean poderosas (entre comillas)

3. **LIBROS/RECURSOS**: Si se mencionaron libros o recursos, inclúyelos de forma natural en el texto o al final como recomendaciones.

4. **CIERRE**: Una reflexión final o pregunta que invite a la conversación en los comentarios.

5. **CRÉDITOS Y LINKS**:
   - Tagea a los participantes del podcast usando el formato: {{nombre_participante}} (yo luego reemplazaré con el tag real de LinkedIn)
   - Incluye el link del video de YouTube
   - Agrega 3-5 hashtags relevantes

FORMATO DE RESPUESTA:
Responde con un JSON con esta estructura exacta:
{{
    "post_linkedin": "El texto completo del post listo para copiar y pegar en LinkedIn",
    "resumen_corto": "Resumen de 1-2 oraciones del podcast (para la columna de Google Sheets)",
    "hashtags": ["#hashtag1", "#hashtag2"],
    "personas_mencionadas": [
        {{
            "nombre": "Nombre de la persona",
            "contexto": "Rol en el podcast",
            "linkedin_tag_placeholder": "{{nombre_persona}}"
        }}
    ]
}}

REGLAS:
1. El post debe estar 100% en español
2. Longitud ideal: 1200-1800 caracteres (LinkedIn permite hasta 3000 pero el engagement cae)
3. Usa saltos de línea para facilitar la lectura
4. NO uses emojis excesivos - máximo 3-4 en todo el post y solo si agregan valor
5. El tono debe ser profesional pero cercano
6. NO inventes información que no esté en el análisis
7. Responde SOLO con el JSON, sin texto adicional
"""


class ClaudeClient:
    """Cliente para análisis con Claude y generación de contenido LinkedIn."""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    def generate_linkedin_post(
        self, analysis: dict, video_info: dict
    ) -> dict:
        """Genera un post de LinkedIn basado en el análisis del podcast.

        Args:
            analysis: Dict con el análisis estructurado de Gemini.
            video_info: Dict con titulo, link, sobre del video.

        Returns:
            Dict con post_linkedin, resumen_corto, hashtags, personas_mencionadas.
        """
        # Preparar texto de participantes
        participantes = analysis.get("participantes", [])
        if participantes:
            participantes_text = "\n".join(
                f"- {p['nombre']} ({p.get('rol', 'Participante')}): {p.get('descripcion', '')}"
                for p in participantes
            )
        else:
            participantes_text = "No se identificaron participantes específicos."

        # Preparar el análisis como JSON (sin raw_response para ahorrar tokens)
        analysis_clean = {
            k: v for k, v in analysis.items() if k != "raw_response"
        }

        prompt = LINKEDIN_PROMPT.format(
            analysis_json=json.dumps(analysis_clean, ensure_ascii=False, indent=2),
            titulo=video_info.get("titulo", ""),
            link=video_info.get("link", ""),
            sobre=video_info.get("sobre", ""),
            participantes_text=participantes_text,
        )

        logger.info("Generando post de LinkedIn con Claude (%s)...", CLAUDE_MODEL)

        raw_text = ""
        try:
            message = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=4096,
                temperature=0.7,
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
            )

            raw_text = message.content[0].text.strip()

            # Limpiar marcadores de código si los hay
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            raw_text = raw_text.strip()

            result = json.loads(raw_text)

            logger.info(
                "Post de LinkedIn generado (%d caracteres)",
                len(result.get("post_linkedin", "")),
            )

            return result

        except json.JSONDecodeError as e:
            logger.error("Error parseando JSON de Claude: %s", e)
            logger.debug("Respuesta raw: %s", raw_text[:500])
            return {
                "post_linkedin": raw_text,
                "resumen_corto": "Error en formato de respuesta",
                "hashtags": [],
                "personas_mencionadas": [],
                "parse_error": str(e),
            }
        except Exception as e:
            logger.error("Error en Claude: %s", e)
            raise

    def refine_analysis(self, analysis: dict) -> dict:
        """Refina el análisis de Gemini si es necesario (opcional).

        Útil cuando el análisis de Gemini tiene errores de parseo
        o necesita limpieza adicional.
        """
        if "parse_error" not in analysis:
            return analysis

        raw = analysis.get("raw_response", "")
        if not raw:
            return analysis

        logger.info("Refinando análisis con Claude debido a error de parseo...")

        try:
            message = self.client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=8192,
                temperature=0.1,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            "El siguiente texto es un análisis de un podcast que debía "
                            "estar en formato JSON pero tuvo errores de formato. "
                            "Extrae la información y devuélvela como un JSON válido "
                            "con las siguientes claves: resumen_ejecutivo, participantes, "
                            "temas_principales, frases_destacadas, libros_mencionados, "
                            "herramientas_recursos, anecdotas, reflexiones_insights, "
                            "datos_estadisticas, consejos_accionables.\n\n"
                            f"TEXTO:\n{raw[:10000]}"
                        ),
                    }
                ],
            )

            raw_text = message.content[0].text.strip()
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]

            refined = json.loads(raw_text.strip())
            logger.info("Análisis refinado exitosamente con Claude")
            return refined

        except Exception as e:
            logger.warning("No se pudo refinar el análisis: %s", e)
            return analysis
