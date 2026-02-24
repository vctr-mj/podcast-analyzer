"""
Cliente para lectura/escritura de Google Sheets.
Usa Service Account para autenticación sin intervención manual.
"""

import logging
from datetime import datetime

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from config.settings import (
    GOOGLE_SERVICE_ACCOUNT_FILE,
    GOOGLE_SPREADSHEET_ID,
    INPUT_COLUMNS,
    SHEET_INPUT,
    SHEET_OUTPUT,
)

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsClient:
    """Cliente para interactuar con Google Sheets."""

    def __init__(self):
        self._service = None

    @property
    def service(self):
        """Lazy init del servicio de Google Sheets."""
        if self._service is None:
            creds = Credentials.from_service_account_file(
                GOOGLE_SERVICE_ACCOUNT_FILE, scopes=SCOPES
            )
            self._service = build("sheets", "v4", credentials=creds)
        return self._service

    @property
    def sheets(self):
        return self.service.spreadsheets()

    def get_pending_videos(self) -> list[dict]:
        """Lee videos pendientes de analizar desde la hoja de entrada.

        Retorna lista de dicts con keys: titulo, link, sobre, row_number.
        Solo incluye filas que NO tienen estado "Procesado" en la hoja de resultados.
        """
        # Leer hoja de entrada
        result = (
            self.sheets.values()
            .get(
                spreadsheetId=GOOGLE_SPREADSHEET_ID,
                range=f"{SHEET_INPUT}!A:C",
            )
            .execute()
        )

        rows = result.get("values", [])
        if not rows:
            logger.warning("La hoja '%s' está vacía", SHEET_INPUT)
            return []

        # La primera fila son headers
        headers = rows[0]
        logger.info("Headers encontrados: %s", headers)

        # Obtener links ya procesados
        processed_links = self._get_processed_links()

        videos = []
        for i, row in enumerate(rows[1:], start=2):  # start=2 porque row 1 es header
            # Rellenar columnas faltantes con vacío
            while len(row) < len(INPUT_COLUMNS):
                row.append("")

            titulo = row[0].strip()
            link = row[1].strip()
            sobre = row[2].strip() if len(row) > 2 else ""

            if not link:
                logger.debug("Fila %d sin link, saltando", i)
                continue

            if link in processed_links:
                logger.debug("Video ya procesado: %s", titulo)
                continue

            videos.append(
                {
                    "titulo": titulo,
                    "link": link,
                    "sobre": sobre,
                    "row_number": i,
                }
            )

        logger.info(
            "Encontrados %d videos pendientes de %d totales",
            len(videos),
            len(rows) - 1,
        )
        return videos

    def _get_processed_links(self) -> set[str]:
        """Obtiene el set de links ya procesados desde la hoja de resultados."""
        try:
            result = (
                self.sheets.values()
                .get(
                    spreadsheetId=GOOGLE_SPREADSHEET_ID,
                    range=f"{SHEET_OUTPUT}!B:B",
                )
                .execute()
            )
            rows = result.get("values", [])
            # Saltar header
            return {row[0].strip() for row in rows[1:] if row}
        except Exception:
            # La hoja de resultados puede no existir aún
            logger.info(
                "Hoja '%s' no encontrada, se creará al guardar resultados",
                SHEET_OUTPUT,
            )
            return set()

    def _ensure_output_sheet_exists(self):
        """Crea la hoja de resultados si no existe, con headers."""
        try:
            spreadsheet = self.sheets.get(
                spreadsheetId=GOOGLE_SPREADSHEET_ID
            ).execute()
            sheet_names = [
                s["properties"]["title"] for s in spreadsheet["sheets"]
            ]

            if SHEET_OUTPUT not in sheet_names:
                # Crear la hoja
                self.sheets.batchUpdate(
                    spreadsheetId=GOOGLE_SPREADSHEET_ID,
                    body={
                        "requests": [
                            {
                                "addSheet": {
                                    "properties": {"title": SHEET_OUTPUT}
                                }
                            }
                        ]
                    },
                ).execute()

                # Agregar headers
                headers = [
                    "Titulo",
                    "Link",
                    "Estado",
                    "Fecha",
                    "Resumen",
                    "Post LinkedIn",
                    "Archivo Local",
                ]
                self.sheets.values().update(
                    spreadsheetId=GOOGLE_SPREADSHEET_ID,
                    range=f"{SHEET_OUTPUT}!A1",
                    valueInputOption="RAW",
                    body={"values": [headers]},
                ).execute()
                logger.info("Hoja '%s' creada con headers", SHEET_OUTPUT)
        except Exception as e:
            logger.error("Error verificando/creando hoja de resultados: %s", e)
            raise

    def save_result(self, video: dict, analysis: dict, local_file: str):
        """Guarda el resultado del análisis en la hoja de resultados.

        Args:
            video: Dict con titulo, link, sobre.
            analysis: Dict con resumen, linkedin_post.
            local_file: Ruta al archivo markdown local.
        """
        self._ensure_output_sheet_exists()

        row = [
            video["titulo"],
            video["link"],
            "Procesado",
            datetime.now().strftime("%Y-%m-%d %H:%M"),
            analysis.get("resumen", ""),
            analysis.get("linkedin_post", ""),
            str(local_file),
        ]

        self.sheets.values().append(
            spreadsheetId=GOOGLE_SPREADSHEET_ID,
            range=f"{SHEET_OUTPUT}!A:G",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": [row]},
        ).execute()

        logger.info("Resultado guardado en Sheets: %s", video["titulo"])
