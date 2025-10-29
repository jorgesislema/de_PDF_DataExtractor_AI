# PDF Data Extractor AI

Sistema modular para extraer informacion estructurada desde multiples archivos PDF y exportarla a Excel, CSV o base de datos.

## Objetivos
- Gestionar el flujo completo desde una interfaz grafica sin usar la terminal.
- Detectar texto y tablas, enriquecer datos con reglas ligeras de IA y clasificar documentos.
- Exportar la informacion normalizada a formatos seleccionables con bajo consumo de memoria.

## Arquitectura
- `main.py`: orquesta la ejecucion, conecta la GUI con los modulos de negocio y controla el programador.
- `gui_manager.py`: construyo la GUI con Tkinter, recolecto configuraciones y muestro progreso en tiempo real.
- `pdf_reader.py`: leyo texto y tablas desde los PDF utilizando pdfplumber o PyPDF2 y Camelot cuando estan disponibles.
- `ai_field_detector.py`: aplico detecciones regex ligeras y reutilizables para campos comunes.
- `classifier.py`: clasifico documentos con reglas basadas en palabras clave para mantener bajo el uso de memoria.
- `data_cleaner.py`: normalizo texto y tablas antes de exportar.
- `exporter.py`: exporto los resultados a Excel, CSV y base de datos soportando SQLite o cualquier DSN valido de SQLAlchemy; genere un archivo por cada PDF procesado.
- `scheduler.py`: programe ejecuciones periodicas usando Schedule o APScheduler cuando estaban instalados.
- `config.json`: almaceno rutas y banderas predeterminadas.

## Preparacion del entorno virtual
1. `python -m venv .venv_PDF_DataExtractor_AI`
2. `.\.venv_PDF_DataExtractor_AI\Scripts\Activate.ps1`
3. `pip install --upgrade pip`
4. `pip install -r requirements.txt`

El entorno `.venv_PDF_DataExtractor_AI` mantiene aisladas las dependencias y facilita limitar el consumo de recursos. Las librerias listadas se seleccionaron para operar por debajo de 8 GB de RAM en escenarios ordinarios.

## Uso basico
1. Active la GUI ejecutando `python main.py` desde la carpeta del proyecto con el entorno virtual activo.
2. Seleccione carpetas de entrada y salida, marque los formatos de exportacion y las opciones avanzadas necesarias.
3. Presione "Iniciar extraccion" para procesar los PDF o "Programar ejecucion" para agendar tareas.
4. Revise `output/`; cada PDF produjo su propio `.xlsx` y/o `.csv`, mientras `logs/` conserva los registros de ejecucion.

## Estructura de carpetas
- `input/`: PDF originales.
- `output/`: archivos Excel, CSV y bases de datos generadas.
- `logs/`: registros diarios y archivo `runtime.log`.
- `temp/`: artefactos temporales como imagenes para OCR.

## Configuracion avanzada
- Ajuste `config.json` para definir rutas predeterminadas, formatos habilitados y parametros de base de datos.
- Cambie la expresion cron o palabras clave al programar ejecuciones para adaptarse a la frecuencia deseada.

## Futuras mejoras sugeridas
- Integrar un servicio REST para lanzar procesos de manera remota.
- Exponer un panel web ligero con Streamlit o Flask.
- Extender el clasificador con modelos entrenados a medida manteniendo el limite de memoria.
