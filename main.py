#!/usr/bin/env python3
"""
Podcast Analyzer - Entry Point Principal

Extrae conocimiento valioso de podcasts de YouTube y genera
contenido optimizado para LinkedIn.

Pipeline:
    Google Sheets -> Descarga Audio -> Gemini (análisis) -> Claude (LinkedIn) -> Output

Uso:
    python main.py                  # Procesa todos los videos pendientes
    python main.py --video URL      # Procesa un video específico
    python main.py --list           # Lista videos pendientes sin procesar
"""

import argparse
import logging
import sys
from pathlib import Path

# Agregar raíz del proyecto al path
sys.path.insert(0, str(Path(__file__).parent))

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm
from rich.table import Table

from config.settings import LOG_LEVEL, validate_config
from src.analysis.extractor import KnowledgeExtractor
from src.linkedin.formatter import format_post, get_post_stats
from src.output.writer import save_analysis_markdown
from src.sheets.client import SheetsClient

# Configurar logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

console = Console()


def check_configuration():
    """Valida la configuración antes de ejecutar."""
    errors = validate_config()
    if errors:
        console.print("\n[bold red]Errores de configuración:[/bold red]")
        for error in errors:
            console.print(f"  [red]- {error}[/red]")
        console.print(
            "\n[yellow]Revisa el archivo .env y asegúrate de tener "
            "todas las credenciales configuradas.[/yellow]"
        )
        console.print(
            "[yellow]Usa .env.example como referencia.[/yellow]\n"
        )
        sys.exit(1)


def list_pending_videos(sheets: SheetsClient):
    """Muestra una tabla con los videos pendientes de procesar."""
    videos = sheets.get_pending_videos()

    if not videos:
        console.print("\n[green]No hay videos pendientes de procesar.[/green]\n")
        return []

    table = Table(title=f"Videos Pendientes ({len(videos)})")
    table.add_column("#", style="dim", width=4)
    table.add_column("Título", style="bold")
    table.add_column("Sobre", style="italic")
    table.add_column("Link", style="dim", max_width=40)

    for i, video in enumerate(videos, 1):
        table.add_row(
            str(i),
            video["titulo"][:60],
            video["sobre"][:40] if video["sobre"] else "-",
            video["link"][:40] + "..." if len(video["link"]) > 40 else video["link"],
        )

    console.print()
    console.print(table)
    console.print()

    return videos


def process_single_video(
    video: dict,
    extractor: KnowledgeExtractor,
    sheets: SheetsClient,
    auto_confirm: bool = False,
) -> bool:
    """Procesa un solo video con confirmaciones interactivas.

    Returns:
        True si se procesó exitosamente, False si se saltó.
    """
    console.print(
        Panel(
            f"[bold]{video['titulo']}[/bold]\n"
            f"[dim]{video['link']}[/dim]\n"
            f"Tema: {video.get('sobre', 'N/A')}",
            title="Procesando Video",
            border_style="blue",
        )
    )

    if not auto_confirm:
        if not Confirm.ask("Procesar este video?", default=True):
            console.print("[yellow]Saltando...[/yellow]")
            return False

    try:
        # Ejecutar pipeline completo
        result = extractor.process_video(video)

        # Formatear post de LinkedIn
        linkedin_post = format_post(result["linkedin_result"], video)
        stats = get_post_stats(linkedin_post)

        # Mostrar preview del post
        console.print(
            Panel(
                linkedin_post,
                title="Post de LinkedIn Generado",
                border_style="green",
                subtitle=f"{stats['caracteres']} caracteres",
            )
        )

        # Confirmar guardado
        should_save = auto_confirm or Confirm.ask(
            "Guardar resultados?", default=True
        )

        if should_save:
            # Guardar markdown local
            local_file = save_analysis_markdown(video, result)
            console.print(
                f"[green]Markdown guardado:[/green] {local_file}"
            )

            # Guardar en Google Sheets
            analysis_for_sheets = {
                "resumen": result["linkedin_result"].get("resumen_corto", ""),
                "linkedin_post": linkedin_post,
            }
            sheets.save_result(video, analysis_for_sheets, local_file)
            console.print("[green]Resultado guardado en Google Sheets[/green]")

            return True
        else:
            console.print("[yellow]Resultados descartados[/yellow]")
            return False

    except Exception as e:
        console.print(f"[bold red]Error procesando video:[/bold red] {e}")
        logger.exception("Error procesando video: %s", video["titulo"])

        if not auto_confirm:
            if not Confirm.ask("Continuar con el siguiente video?", default=True):
                raise
        return False


def process_single_url(url: str, extractor: KnowledgeExtractor, sheets: SheetsClient):
    """Procesa un video por URL directa (sin leer de Sheets)."""
    from src.youtube.downloader import get_video_info

    console.print(f"\n[bold]Obteniendo info del video:[/bold] {url}")

    try:
        info = get_video_info(url)
        video = {
            "titulo": info.get("title", "Video sin título"),
            "link": url,
            "sobre": info.get("description", "")[:200],
            "row_number": -1,
        }

        console.print(f"[bold]Título:[/bold] {video['titulo']}")
        console.print(
            f"[bold]Duración:[/bold] {info.get('duration_string', 'N/A')}"
        )
        console.print(f"[bold]Canal:[/bold] {info.get('channel', 'N/A')}")
        console.print()

        process_single_video(video, extractor, sheets)

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Podcast Analyzer - Extrae conocimiento de podcasts de YouTube",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python main.py                     # Procesa todos los pendientes
  python main.py --list              # Lista videos pendientes
  python main.py --video URL         # Procesa un video específico
  python main.py --auto              # Modo automático (sin confirmaciones)
        """,
    )
    parser.add_argument(
        "--video", "-v", type=str, help="URL de un video específico para procesar"
    )
    parser.add_argument(
        "--list", "-l", action="store_true", help="Listar videos pendientes"
    )
    parser.add_argument(
        "--auto",
        "-a",
        action="store_true",
        help="Modo automático sin confirmaciones",
    )
    args = parser.parse_args()

    # Banner
    console.print(
        Panel(
            "[bold]Podcast Analyzer[/bold]\n"
            "Extrae conocimiento de podcasts de YouTube\n"
            "y genera contenido para LinkedIn",
            border_style="bright_blue",
        )
    )

    # Validar configuración
    check_configuration()

    # Inicializar clientes
    sheets = SheetsClient()

    if args.list:
        list_pending_videos(sheets)
        return

    extractor = KnowledgeExtractor()

    if args.video:
        process_single_url(args.video, extractor, sheets)
        return

    # Modo batch: procesar todos los pendientes
    videos = list_pending_videos(sheets)

    if not videos:
        return

    if not args.auto:
        if not Confirm.ask(
            f"\nProcesar {len(videos)} video(s)?", default=True
        ):
            console.print("[yellow]Cancelado.[/yellow]")
            return

    processed = 0
    failed = 0

    for i, video in enumerate(videos, 1):
        console.print(
            f"\n[bold cyan]--- Video {i}/{len(videos)} ---[/bold cyan]"
        )

        success = process_single_video(
            video, extractor, sheets, auto_confirm=args.auto
        )
        if success:
            processed += 1
        else:
            failed += 1

    # Resumen final
    console.print(
        Panel(
            f"[bold green]Procesados:[/bold green] {processed}\n"
            f"[bold red]Fallidos/Saltados:[/bold red] {failed}\n"
            f"[bold]Total:[/bold] {len(videos)}",
            title="Resumen",
            border_style="bright_blue",
        )
    )


if __name__ == "__main__":
    main()
