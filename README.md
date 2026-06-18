# Planning · Barandas de Acero Inoxidable

Sistema local para calcular tiempos de entrega y retrasos en la fabricación de barandas.
Procesos: **cortado → armado → soldadura → arenado → pintado**. Por ahora el foco es
**cortado** (tiempo real con cronómetro); los demás se manejan como estimados.

- **Backend:** Python + FastAPI + Postgres (Supabase, sin ORM).
- **Frontend:** HTML/CSS/JS vanilla (interfaz limpia/fría), servido por el propio FastAPI.
- **Uso:** local o desplegado en DigitalOcean App Platform (ver más abajo).

## Ejecutar

```powershell
./run.ps1
```

Esto crea el entorno virtual, instala dependencias, arranca el servidor en
`http://localhost:8000` y abre el navegador.

### Manual (alternativa)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000
```

### Datos de ejemplo (opcional)

```powershell
.\.venv\Scripts\python.exe -m backend.seed
```

Crea dos modelos demo (B-100, B-200) con sus tiempos estimados por proceso.

## Conceptos

- **Modelo (código):** plantilla reutilizable de baranda con minutos estimados por proceso.
- **Orden:** producción de un modelo, con cantidad. Copia los estimados (× cantidad) y
  registra el tiempo real por proceso.
- **Cronómetro:** Iniciar / Pausar / Terminar por proceso. También se pueden ingresar
  los minutos a mano.
- **Retraso (Δ):** tiempo real − estimado de los procesos ya terminados.

## Secciones

1. **Dashboard** — contadores y resumen por proceso + tabla de órdenes.
2. **Cortado** — plan de corte detallado (ver abajo).
3. **Kanban** — las órdenes avanzan por columnas (procesos); en cada tarjeta está el cronómetro.
4. **Gantt** — procesos por baranda en una línea de tiempo (eje en horas). Cada orden es una
   fila con sus 5 procesos encadenados; cortado usa el tiempo real si existe, el resto estimado.
   Color por proceso; las barras pendientes se ven más claras. Respeta el filtro por código.
5. **Base de datos** — administración de modelos y órdenes (SQLite, `data/planning.db`).

## Cortado · Plan de corte

El cortado se trabaja a nivel de **cortes individuales** de tubos de 6 m.

- **Importar Excel**: sube el archivo con hojas `REQUERIMIENTO` (código, longitud, cantidad)
  y `OPTIMIZACION` (tubos con su secuencia de cortes). El sistema crea el plan y todos los cortes.
- **Tiempo por corte fijo** (configurable, def. 1.5 min). Estimado total = nº cortes × min/corte.
- **Seguimiento**: marca cada corte (o un tubo completo) como cortado; el avance se actualiza en vivo.
- **Paradas/ajustes en tiempo real**: registra eventos (tardanza, ausencia, otra tarea,
  mantenimiento, parada) con su duración. **Cada demora empuja la entrega proyectada.**
- **Override manual** del tiempo restante cuando haga falta.
- **Jornada configurable** (horas/día, días laborables ISO 1–7, hora de inicio) → la
  **entrega proyectada** se calcula repartiendo el trabajo sobre el calendario laboral
  (respeta fines de semana). Se muestra Entrega plan vs Entrega proyectada y el retraso en días.

> Fase actual: se **importa** el plan ya optimizado. Calcular la optimización dentro de la app
> queda como fase posterior.

La barra superior muestra la **línea de tiempo** y los **contadores** (Estimado, Real,
Retraso, Órdenes), filtrables por **código de baranda**.

## Despliegue (DigitalOcean App Platform)

La app es **un solo servicio web**: FastAPI sirve la API y el frontend. La base de
datos está en Supabase, así que en producción solo hace falta la variable
`DATABASE_URL`.

1. **Subir a GitHub** (repo `WdanielB/Planning-tool-`).
2. En DigitalOcean: **Apps → Create App → GitHub**, elige el repo y la rama `main`.
   DigitalOcean detecta `requirements.txt` (Python) y el `Procfile` automáticamente.
3. En **Environment Variables** agrega `DATABASE_URL` (márcala como *Encrypted/Secret*)
   con la cadena de conexión de Supabase (Dashboard → Connect → **Session pooler**, IPv4).
4. Deploy. La app queda en una URL `*.ondigitalocean.app`.

Archivos relevantes:

- [`Procfile`](Procfile) — comando de arranque (`uvicorn ... --host 0.0.0.0 --port $PORT`).
- [`.python-version`](.python-version) — versión de Python.
- [`.do/app.yaml`](.do/app.yaml) — spec opcional para crear la app con `doctl apps create --spec .do/app.yaml`.

> El frontend usa rutas relativas (`/api/...`), por eso no necesita CORS ni un
> servicio separado: todo corre en el mismo origen.
