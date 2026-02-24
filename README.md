# Podcast Analyzer

Extrae conocimiento valioso de podcasts de YouTube y genera contenido optimizado para LinkedIn.

## Que hace

1. Lee una lista de videos de YouTube desde Google Sheets
2. Descarga el audio del podcast
3. Analiza el contenido con **Gemini** (audio directo, soporta hasta 9.5 horas)
4. Genera un post de LinkedIn optimizado con **Claude**
5. Guarda los resultados en Google Sheets y archivos Markdown locales

## Que extrae

- Resumen ejecutivo del podcast
- Frases destacadas y citas textuales
- Libros y recursos mencionados
- Anecdotas relevantes
- Reflexiones e insights clave
- Consejos accionables
- Datos y estadisticas mencionados
- Informacion de los participantes

## Requisitos

- Python 3.11+
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (se instala con las dependencias)
- API Key de [Gemini](https://aistudio.google.com/apikey)
- API Key de [Anthropic (Claude)](https://console.anthropic.com/settings/keys)
- Service Account de Google Cloud con acceso a Google Sheets API

## Instalacion

```bash
# Clonar el repositorio
git clone https://github.com/tu-usuario/podcast-analyzer.git
cd podcast-analyzer

# Crear entorno virtual
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Instalar dependencias
pip install -r requirements.txt
```

## Configuracion

### 1. Variables de entorno

```bash
cp .env.example .env
```

Edita `.env` con tus credenciales:

```env
GOOGLE_SPREADSHEET_ID=tu_spreadsheet_id
GEMINI_API_KEY=tu_gemini_api_key
ANTHROPIC_API_KEY=tu_anthropic_api_key
```

### 2. Google Service Account

1. Ve a [Google Cloud Console](https://console.cloud.google.com/)
2. Crea un proyecto o selecciona uno existente
3. Habilita la **Google Sheets API**
4. Crea un **Service Account** (IAM & Admin > Service Accounts)
5. Genera una clave JSON y guardala en `credentials/service-account.json`
6. Comparte tu Google Sheet con el email del Service Account (con permisos de editor)

### 3. Google Sheets

Tu spreadsheet debe tener una hoja llamada `videos-analizar` con estas columnas:

| Titulo | Link | Sobre |
|--------|------|-------|
| Nombre del podcast | URL de YouTube | Descripcion breve del tema |

## Uso

```bash
# Procesar todos los videos pendientes (modo interactivo)
python main.py

# Listar videos pendientes
python main.py --list

# Procesar un video especifico por URL
python main.py --video "https://www.youtube.com/watch?v=VIDEO_ID"

# Modo automatico (sin confirmaciones)
python main.py --auto
```

## Estructura del proyecto

```
podcast-analyzer/
├── config/
│   └── settings.py           # Configuracion centralizada
├── src/
│   ├── sheets/client.py      # Lectura/escritura Google Sheets
│   ├── youtube/downloader.py # Descarga audio con yt-dlp
│   ├── ai/
│   │   ├── gemini_client.py  # Analisis de audio con Gemini
│   │   └── claude_client.py  # Generacion de contenido con Claude
│   ├── analysis/extractor.py # Orquestador del pipeline
│   ├── linkedin/formatter.py # Formato de posts para LinkedIn
│   └── output/writer.py      # Escritura de resultados
├── data/
│   ├── audio/                # Audio descargado (local)
│   └── analysis/             # Analisis en Markdown (local)
├── templates/
│   └── linkedin_post.txt     # Template del post
├── main.py                   # Entry point
├── .env.example              # Template de variables de entorno
└── requirements.txt          # Dependencias Python
```

## Pipeline

```
Google Sheets (input)
       |
       v
  yt-dlp (descarga audio)
       |
       v
  Gemini (analisis de audio)
       |
       v
  Claude (generacion LinkedIn)
       |
       v
  Output (Sheets + Markdown)
```

## Costos estimados

| Servicio | Costo por podcast |
|----------|------------------|
| Gemini Pro (audio 1-2 hrs) | ~$0.05-0.15 |
| Claude Sonnet (analisis) | ~$0.02-0.05 |
| **Total** | **~$0.07-0.20** |

## Licencia

MIT
