"""
Escritor de resultados: genera archivos Markdown locales
y actualiza Google Sheets con los resultados del análisis.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from config.settings import ANALYSIS_DIR

logger = logging.getLogger(__name__)


def save_analysis_markdown(
    video: dict,
    result: dict,
) -> Path:
    """Guarda el análisis completo como archivo Markdown.

    Args:
        video: Dict con titulo, link, sobre del video.
        result: Dict con gemini_analysis, linkedin_result, video_metadata, video_id.

    Returns:
        Path al archivo Markdown generado.
    """
    video_id = result["video_id"]
    analysis = result["gemini_analysis"]
    linkedin = result["linkedin_result"]
    metadata = result.get("video_metadata", {})

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    filename = f"{video_id}_{_sanitize_filename(video['titulo'])}.md"
    filepath = ANALYSIS_DIR / filename

    lines = []
    lines.append(f"# {video['titulo']}")
    lines.append("")
    lines.append(f"**Fecha de análisis:** {timestamp}")
    lines.append(f"**Link:** {video['link']}")
    lines.append(f"**Tema:** {video.get('sobre', 'N/A')}")

    if metadata:
        lines.append(f"**Canal:** {metadata.get('channel', 'N/A')}")
        lines.append(f"**Duración:** {metadata.get('duration_string', 'N/A')}")

    lines.append("")
    lines.append("---")
    lines.append("")

    # Resumen ejecutivo
    lines.append("## Resumen Ejecutivo")
    lines.append("")
    lines.append(analysis.get("resumen_ejecutivo", "Sin resumen disponible."))
    lines.append("")

    # Participantes
    participantes = analysis.get("participantes", [])
    if participantes:
        lines.append("## Participantes")
        lines.append("")
        for p in participantes:
            lines.append(
                f"- **{p['nombre']}** ({p.get('rol', 'Participante')}): "
                f"{p.get('descripcion', '')}"
            )
        lines.append("")

    # Temas principales
    temas = analysis.get("temas_principales", [])
    if temas:
        lines.append("## Temas Principales")
        lines.append("")
        for t in temas:
            lines.append(f"### {t['tema']}")
            lines.append("")
            lines.append(t.get("resumen", ""))
            puntos = t.get("puntos_clave", [])
            if puntos:
                lines.append("")
                for punto in puntos:
                    lines.append(f"- {punto}")
            lines.append("")

    # Frases destacadas
    frases = analysis.get("frases_destacadas", [])
    if frases:
        lines.append("## Frases Destacadas")
        lines.append("")
        for f in frases:
            lines.append(f"> \"{f['frase']}\"")
            lines.append(f"> — {f.get('autor', 'Desconocido')}")
            if f.get("contexto"):
                lines.append(f"> *{f['contexto']}*")
            lines.append("")

    # Libros mencionados
    libros = analysis.get("libros_mencionados", [])
    if libros:
        lines.append("## Libros Mencionados")
        lines.append("")
        for libro in libros:
            autor = f" - {libro['autor']}" if libro.get("autor") else ""
            lines.append(f"- **{libro['titulo']}**{autor}")
            if libro.get("contexto"):
                lines.append(f"  - {libro['contexto']}")
        lines.append("")

    # Herramientas y recursos
    recursos = analysis.get("herramientas_recursos", [])
    if recursos:
        lines.append("## Herramientas y Recursos")
        lines.append("")
        for r in recursos:
            lines.append(f"- **{r['nombre']}** ({r.get('tipo', 'Recurso')})")
            if r.get("contexto"):
                lines.append(f"  - {r['contexto']}")
        lines.append("")

    # Anécdotas
    anecdotas = analysis.get("anecdotas", [])
    if anecdotas:
        lines.append("## Anécdotas")
        lines.append("")
        for a in anecdotas:
            lines.append(f"### {a.get('titulo_corto', 'Anécdota')}")
            lines.append(f"*Contada por: {a.get('narrador', 'Desconocido')}*")
            lines.append("")
            lines.append(a.get("contenido", ""))
            if a.get("leccion"):
                lines.append("")
                lines.append(f"**Lección:** {a['leccion']}")
            lines.append("")

    # Reflexiones e insights
    reflexiones = analysis.get("reflexiones_insights", [])
    if reflexiones:
        lines.append("## Reflexiones e Insights")
        lines.append("")
        for r in reflexiones:
            lines.append(f"- **{r['insight']}**")
            if r.get("autor"):
                lines.append(f"  - *{r['autor']}*")
            if r.get("explicacion"):
                lines.append(f"  - {r['explicacion']}")
        lines.append("")

    # Datos y estadísticas
    datos = analysis.get("datos_estadisticas", [])
    if datos:
        lines.append("## Datos y Estadísticas")
        lines.append("")
        for d in datos:
            lines.append(f"- {d['dato']}")
            if d.get("fuente"):
                lines.append(f"  - Fuente: {d['fuente']}")
        lines.append("")

    # Consejos accionables
    consejos = analysis.get("consejos_accionables", [])
    if consejos:
        lines.append("## Consejos Accionables")
        lines.append("")
        for c in consejos:
            lines.append(f"- **{c['consejo']}**")
            if c.get("autor"):
                lines.append(f"  - *{c['autor']}*")
            if c.get("aplicacion"):
                lines.append(f"  - Cómo aplicarlo: {c['aplicacion']}")
        lines.append("")

    # Post de LinkedIn
    lines.append("---")
    lines.append("")
    lines.append("## Post de LinkedIn (listo para copiar)")
    lines.append("")
    lines.append("```")
    lines.append(linkedin.get("post_linkedin", "Sin post generado."))
    lines.append("```")
    lines.append("")

    # Personas para tagear
    personas = linkedin.get("personas_mencionadas", [])
    if personas:
        lines.append("### Personas para tagear en LinkedIn")
        lines.append("")
        for p in personas:
            lines.append(
                f"- {p['nombre']} ({p.get('contexto', '')}): "
                f"Buscar en LinkedIn para tagear"
            )
        lines.append("")

    # Metadata JSON (para referencia)
    lines.append("---")
    lines.append("")
    lines.append("<details>")
    lines.append("<summary>Datos raw del análisis (JSON)</summary>")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(analysis, ensure_ascii=False, indent=2))
    lines.append("```")
    lines.append("")
    lines.append("</details>")
    lines.append("")

    content = "\n".join(lines)
    filepath.write_text(content, encoding="utf-8")

    logger.info("Análisis guardado en: %s", filepath)
    return filepath


def _sanitize_filename(name: str) -> str:
    """Sanitiza un nombre para usarlo como nombre de archivo."""
    # Reemplazar caracteres no válidos
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        name = name.replace(char, "")
    # Limitar longitud y limpiar espacios
    name = name.strip().replace(" ", "_")[:50]
    return name
