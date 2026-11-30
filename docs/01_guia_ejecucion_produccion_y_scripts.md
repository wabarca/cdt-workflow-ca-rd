# 01. Guía de Ejecución desde Terminal (CLI / Headless) y Scripts de Producción

## 1. Ejecución Rápida y Procesamiento en Paralelo Habilitado

Para entornos de producción y servidores de alto rendimiento, el flujo de ejecución no interactivo se gestiona mediante el orquestador en Python (`launcher/experiment_runner.py`), el cual cuenta con **procesamiento en paralelo habilitado** a nivel de procesos e hilos concurrentes.

### Capacidad Multihilo Calibrada (--cores)
El orquestador divide el periodo histórico de 30 años (**1991–2020**, 10,958 días continuos) en lotes diarios distribuidos entre los hilos del procesador. Por defecto, en la estación de trabajo calibrada se utilizan **18 hilos de procesamiento paralelo** (`--cores 18`), optimizando el rendimiento sin sobrecargar la memoria RAM (consumo menor al 15%, ~4.6 GB máx.).

```bash
# 1. Comprobación del entorno y paquetes R espaciales requeridos:
python launcher/experiment_runner.py --check-env

# 2. Ejecutar suites completas con procesamiento en paralelo (18 cores):
python launcher/experiment_runner.py --suite rainfall --cores 18   # 15 Experimentos de Precipitación (~55.3 h)
python launcher/experiment_runner.py --suite tmax     --cores 18   # 12 Experimentos de Tmax (~18.5 h)
python launcher/experiment_runner.py --suite tmin     --cores 18   # 12 Experimentos de Tmin (~18.5 h)

# 3. Ejecutar la batería completa de los 39 experimentos:
python launcher/experiment_runner.py --suite all      --cores 18   # 39 Experimentos en lote continuo (~92.4 h)

# 4. Ejecutar un experimento individual en modo evaluación (con partición holdout):
python launcher/experiment_runner.py --config config/experiments_rainfall/exp_R15_Shepard_RnoR_Smooth.yaml --region ca --cores 18

# 5. Ejecutar en Modo Operativo / Producción (--production, 100% de estaciones sin exclusión holdout):
python launcher/experiment_runner.py --config config/experiments_rainfall/exp_R11_Shepard_Median_Coarse.yaml --region ca --chirps-version v2 --production
python launcher/experiment_runner.py --config config/experiments_rainfall/exp_R08_Shepard_Complex_Relief.yaml --region ca --chirps-version v3 --production
python launcher/experiment_runner.py --config config/experiments_tmax/exp_TX11_RK_Barnes_Hybrid.yaml --region ca --production
python launcher/experiment_runner.py --config config/experiments_tmin/exp_TN10_QM_Empirical_ECDF.yaml --region ca --production

# 6. Generar el dashboard HTML interactivo y el reporte consolidado en PDF:
python launcher/experiment_runner.py --benchmark --region ca
python launcher/generate_pdf.py
```

### 1.1 Modo Operativo / Producción (`--production`: 100% de Estaciones y Rutas de Salida)

Una vez seleccionados los experimentos ganadores en el benchmark, la generación del producto climático definitivo se realiza agregando la bandera **`--production`**:

- **Asimilación del 100% de estaciones:** El orquestador desactiva automáticamente la lista de exclusión *holdout* (`validation_holdout_stations_*.csv`), omite la partición `station_split/` e integra la totalidad de las estaciones meteorológicas de la región en el cálculo de coeficientes de sesgo, desescalado orográfico y fusión espacial.
- **Aislamiento de directorios de salida:** Para no alterar ni sobrescribir los resultados de validación cruzada (`output/experiments_<region>/`), todos los productos operativos se almacenan en directorios dedicados por región:
  - **Centroamérica (`--region ca`):**
    - Productos NetCDF 3D CF-1.8 y archivos `.zip`: `output/production_ca/<ID_EXPERIMENTO>/`
    - Bitácoras de ejecución en R: `logs/production_ca/<ID_EXPERIMENTO>/`
  - **República Dominicana (`--region rd`):**
    - Productos NetCDF 3D CF-1.8 y archivos `.zip`: `output/production_rd/<ID_EXPERIMENTO>/`
    - Bitácoras de ejecución en R: `logs/production_rd/<ID_EXPERIMENTO>/`

---

## 2. Modo No Interactivo en CDT y Funciones Exportadas

Tradicionalmente, **Climate Data Tools (CDT)** se inicia en modo interactivo a través de una interfaz gráfica (GUI) desarrollada sobre `Tcl/Tk` ejecutando en R:

```r
library(CDT)
startCDT()
```

Sin embargo, para entornos de producción, servidores Linux/Windows sin entorno gráfico (servidores *headless*), secuencias de procesamiento operativos diarios y ejecuciones masivas por lotes (*batch jobs*), CDT dispone de una API de comandos no interactivos que operan directamente desde scripts de R y se ejecutan vía terminal con `Rscript`.

---

## 2. Funciones de Línea de Comandos Exportadas en CDT

Las principales funciones programáticas disponibles en el espacio de nombres (`NAMESPACE`) de CDT son:

| Función | Archivo Fuente | Descripción |
| :--- | :--- | :--- |
| `cdtMergingPrecipCMD` | `R/cdtMerging_Precip_Cmd.R` | Fusión de datos de precipitación (Estaciones + Satélite/Reanálisis). |
| `cdtMergingTempCMD` | `R/cdtMerging_Temp_Cmd.R` | Fusión de datos de temperatura (Estaciones + Reanálisis). |
| `cdtMergingClimDataCMD` | `R/cdtMerging_ClimData_Cmd.R` | Fusión genérica (`"rain"`, `"temp"`, `"rh"`, `"pres"`, `"prmsl"`, `"rad"`). |
| `cdtBiasCorrectPrecipCMD` | `R/cdtBias_Correction_Precip_Cmd.R` | Corrección previa de sesgo para precipitación. |
| `cdtBiasCorrectTempCMD` | `R/cdtBias_Correction_ClimData_Cmd.R` | Corrección previa de sesgo para temperatura. |
| `cdtCrossValidationPrecipCMD` | `R/cdtCrossValidation_Precip_Cmd.R` | Validación cruzada (Leave-One-Out o K-Fold) para precipitación. |
| `cdtCrossValidationTempCMD` | `R/cdtCrossValidation_Temp_Cmd.R` | Validación cruzada para temperatura. |

Todas estas funciones tienen un argumento común: **`GUI = FALSE`**. Al configurarlo en `FALSE`, los mensajes y advertencias se redirigen a la salida estándar de la consola y a un archivo de registro en disco (`log_file.txt`), evitando cualquier llamada a las ventanas de diálogo de `Tcl/Tk`.

---

## 3. Configuración de Opciones Globales (`merging.options`) (`merging.options`)

Antes de llamar a las funciones de fusión, es posible parametrizar el comportamiento interno de los algoritmos mediante la función `merging.options()` (`R/cdtMerging_Options_functions.R`):

```r
library(CDT)

merging.options(
  # Cantidad mínima de estaciones con datos válidos para procesar la fecha
  mrgMinNumberSTN = 5,
  
  # Cantidad mínima de estaciones para Regression Kriging (si hay menos, usa SBA)
  rkMinNumberSTN = 8,
  
  # Cantidad mínima de estaciones para calcular variograma empírico (si hay menos, usa IDW)
  vgmMinNumberSTN = 8,
  
  # Usar interpolación local (TRUE) o global (FALSE)
  useLocalInterpolation = TRUE,
  
  # Potencias de ponderación para algoritmos IDW, Shepard y Barnes
  powerWeightIDW = 2.0,
  powerWeightShepard = 0.7,
  powerWeightBarnes = 0.5,
  
  # Inclusión de malla gruesa de fondo con residual cero para estabilidad en los bordes
  addCoarseGrid = FALSE,
  resCoarseGrid = 0.5,
  
  # Guardado de la máscara Rain-No-Rain intermedia en disco (.rds)
  saveRnoR = FALSE,
  dirRnoR = "D:/Salidas/Mascaras_RnoR",
  RnoRModel = "logit",    # "logit" o "additive"
  RnoRCutOff = 3,         # 1, 2 o 3
  RnoRSmoothingPixels = 2
)
```

---

## 4. Estructura de Parámetros de Entrada

Las funciones de comando reciben listas nombradas (`named lists`). A continuación se detallan los bloques principales:

### A. Paso temporal y Rango de Fechas (`time.step`, `dates`)
- `time.step`: `"daily"`, `"pentad"`, `"dekadal"`, `"monthly"`.
- `dates`:
  - Por rango: `list(from = "range", pars = list(start = "20230101", end = "20230131"))`
  - Por archivo de texto: `list(from = "file", pars = list(file = "/ruta/fechas.txt"))`
  - Por vector explícito: `list(from = "dates", pars = list(dates = c("20230101", "20230102")))`

### B. Datos de Estación (`station.data`)
Formato CDT estándar (primeras 3 filas: ID, Longitud, Latitud / opcional Elevación; seguidas de la columna de fecha y los valores de cada estación):
```r
station.data = list(
  file = "/datos/estaciones_precip.csv",
  sep = ",",
  na.strings = "-99"
)
```

### C. Datos Gridded / NetCDF (`netcdf.data`)
Ruta a la carpeta con archivos NetCDF y patrón de nomenclatura usando comodines `%s` para año, mes y día/década:
```r
netcdf.data = list(
  dir = "/datos/satelite_gpm",
  format = "gpm_daily_%s%s%s.nc",  # %s%s%s -> YYYYMMDD
  varid = "precip",                # Nombre de la variable dentro del NetCDF
  ilon = 1,                        # Posición de la dimensión Longitud (1 o 2)
  ilat = 2                         # Posición de la dimensión Latitud (1 o 2)
)
```

### D. Malla de Salida (`grid`)
Permite re-interpolar a una nueva cuadrícula o mantener la misma del NetCDF de entrada:
- Mantener la del proxy: `list(from = "data", pars = NULL)`
- Tomar la de otro archivo NetCDF: `list(from = "ncdf", pars = list(file = "malla.nc", varid = "z", ilon = 1, ilat = 2))`
- Crear una nueva malla regular: `list(from = "new", pars = list(minlon = -90, maxlon = -80, minlat = 10, maxlat = 20, reslon = 0.05, reslat = 0.05))`

### E. Recorte con Shapefile / Blanking (`blank`)
```r
blank = list(
  data = TRUE,
  shapefile = "/datos/gis/cuenca_limites.shp"
)
```

---

## 5. Ejecución en Terminal y Automatización

### Modo Directo con `Rscript`
```bash
Rscript -e "
library(CDT)
cdtMergingPrecipCMD(
  time.step = 'daily',
  dates = list(from = 'range', pars = list(start = '20230501', end = '20230510')),
  station.data = list(file = 'data/stn.csv', sep = ',', na.strings = '-99'),
  netcdf.data = list(dir = 'data/chirps', format = 'chirps_%s%s%s.nc', varid = 'precip', ilon = 1, ilat = 2),
  merge.method = list(method = 'SBA', nrun = 3, pass = c(1, 0.75, 0.5)),
  interp.method = list(method = 'idw', nmin = 6, nmax = 16, maxdist = 1.5, use.block = TRUE, vargrd = FALSE),
  grid = list(from = 'data', pars = NULL),
  RnoR = list(use = TRUE, wet = 1.0, smooth = TRUE),
  output = list(dir = 'output/merged', format = 'rr_mrg_%s%s%s.nc'),
  GUI = FALSE
)
"
```

### Gestión de Tareas Programadas (Cron / Task Scheduler)
Para actualizar datos diariamente al descargar nuevos archivos satelitales:
1. Un script de descarga (p. ej., Python o cURL) obtiene el archivo NetCDF del día.
2. Un script de base de datos actualiza el archivo `.csv` de estaciones en formato CDT.
3. Se invoca el script de CDT: `Rscript /opt/secuencias de procesamiento/run_cdt_merging.R`.
4. El archivo de salida `log_file.txt` se revisa para verificar que la fusión finalizó exitosamente (código de retorno 0).

---

## 6. Orquestación Moderna con el Lanzador de Python

Para ejecutar de manera sistemática y reproducible las matrices de 42 configuraciones (3 controles satelitales EXP_00 + 39 experimentos en CDT: 15 de Precipitación, 12 de $T_{max}$ y 12 de $T_{min}$) con partición automática de estaciones de validación (`data/stations/validation_holdout_stations.csv`) y concatenación 3D CF-1.8:

```bash
# Diagnóstico de dependencias del sistema
python launcher/experiment_runner.py --check-env

# Ejecutar por suites completas
python launcher/experiment_runner.py --suite rainfall --region ca   # Control EXP_R00 + 15 Experimentos CDT
python launcher/experiment_runner.py --suite tmax     --region ca   # Control EXP_TX00 + 12 Experimentos CDT
python launcher/experiment_runner.py --suite tmin     --region ca   # Control EXP_TN00 + 12 Experimentos CDT

# Ejecutar un experimento individual parametrizado en YAML
python launcher/experiment_runner.py --config config/experiments_rainfall/EXP_R01_SBA_IDW_Baseline.yaml
```

---

## 7. Ejecución Desatendida en Segundo Plano (`nohup` en Servidores Linux / WSL)

Cuando se ejecutan suites completas o lotes de larga duración (p. ej. las 42 configuraciones [3 controles EXP_00 + 39 experimentos CDT] para el periodo 1991–2020, con una duración aproximada de ~92 horas), es imperativo desacoplar la ejecución de la sesión interactiva del usuario utilizando `nohup`.

### A. Diagnóstico de Errores Frecuentes en Entornos Headless

1. **Error `connect localhost port 6000: Connection refused`:**
   - **Causa:** En servidores Linux o instancias WSL donde existe una variable de entorno `DISPLAY` predefinida (ej. `DISPLAY=:0` o `localhost:10.0`), las librerías cliente X11 vinculadas a `Tcl/Tk` (usadas por el núcleo de R/CDT) intentan conectarse a un servidor gráfico X11 en el puerto TCP 6000. Al tratarse de una sesión sin entorno gráfico (*headless*), la conexión es rechazada.
   - **Solución:** Anular la variable de entorno `DISPLAY` al momento de lanzar el proceso anteponiendo `DISPLAY=` o `env -u DISPLAY`.

2. **Archivos de registro (`nohup.out` o `.log`) vacíos durante la ejecución:**
   - **Causa:** Por defecto, cuando Python detecta que `sys.stdout` no es una terminal interactiva (modo `isatty() == False`, como ocurre al redirigir con `>`), activa un búfer por bloques (típicamente de 4 a 8 KB). Los mensajes de progreso no se vuelcan al archivo en disco hasta que el búfer se llena o el script termina.
   - **Solución:** Usar la bandera de Python `-u` (*unbuffered binary stdout/stderr*) o establecer la variable de entorno `PYTHONUNBUFFERED=1`.

### B. Comando de Producción Recomendado

Para lanzar la corrida completa de forma desatendida y monitorear el progreso en tiempo real:

```bash
# Lanzar la ejecución desacoplada en segundo plano
DISPLAY= nohup python -u launcher/experiment_runner.py --suite all --cores 18 > corrida_completa.log 2>&1 &

# Inspeccionar el progreso en tiempo real
tail -f corrida_completa.log

# Verificar el estado del proceso en ejecución
ps aux | grep experiment_runner
```

### C. Tolerancia a Fallos y Reanudación Automática

El orquestador en Python cuenta con un mecanismo de inspección de estado previo (*checkpointing* a nivel diario):
- Antes de invocar a CDT para un día determinado, el lanzador verifica si el archivo NetCDF 2D correspondiente (`*_mrg_YYYYMMDD.nc`) ya existe y es válido.
- Si una ejecución se cancela o se corta por reinicio del servidor, basta con relanzar el mismo comando. El sistema saltará automáticamente los días ya procesados y continuará a partir del día interrumpido.
- Si se desea reprocesar deliberadamente toda la serie sobrescribiendo los archivos existentes, se debe añadir la bandera `--force`:

```bash
DISPLAY= nohup python -u launcher/experiment_runner.py --suite all --cores 18 --force > corrida_completa.log 2>&1 &
```


---

# Anexo: Plantillas de Automatización y Tareas Programadas


En este documento se presentan scripts listos para ser adaptados y ejecutados en servidores o tareas automatizadas.

---

## 1. Script de Producción: Fusión de Precipitación Diaria (`secuencia_merging_precip.R`)

```r
#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  library(CDT)
})

# 1. Configuración de Directorios y Rutas
BASE_DIR       <- "D:/ClimateData"
STN_FILE       <- file.path(BASE_DIR, "stations/daily_precip_cdt.csv")
SATELLITE_DIR  <- file.path(BASE_DIR, "satellite/gpm_imerg_v07")
OUTPUT_DIR     <- file.path(BASE_DIR, "merged/daily_precip")
SHAPEFILE_PATH <- file.path(BASE_DIR, "gis/country_boundary.shp")

# 2. Configuración de Fechas a Procesar
# Puede recibir argumentos de línea de comandos si se desea: args <- commandArgs(trailingOnly = TRUE)
START_DATE <- "20230101"
END_DATE   <- "20230131"

cat(sprintf("=== Iniciando Merging de Precipitación: %s a %s ===\n", START_DATE, END_DATE))

# 3. Opciones Globales de Fusión
merging.options(
  mrgMinNumberSTN       = 5,
  rkMinNumberSTN        = 8,
  vgmMinNumberSTN       = 8,
  useLocalInterpolation = TRUE,
  powerWeightIDW        = 2.0,
  RnoRModel             = "logit",
  RnoRCutOff            = 3,
  RnoRSmoothingPixels   = 2
)

# 4. Invocación de la función no-GUI
status <- cdtMergingPrecipCMD(
  time.step = "daily",
  dates = list(
    from = "range", 
    pars = list(start = START_DATE, end = END_DATE)
  ),
  station.data = list(
    file = STN_FILE, 
    sep = ",", 
    na.strings = "-99"
  ),
  netcdf.data = list(
    dir = SATELLITE_DIR, 
    format = "imerg_%s%s%s.nc",
    varid = "precip", 
    ilon = 1, 
    ilat = 2
  ),
  merge.method = list(
    method = "SBA",               # O "RK" con DEM
    nrun = 3, 
    pass = c(1.0, 0.75, 0.5)
  ),
  interp.method = list(
    method = "idw",              # O "okr"
    nmin = 6, 
    nmax = 16, 
    maxdist = 1.5,
    use.block = TRUE, 
    vargrd = FALSE
  ),
  grid = list(from = "data", pars = NULL),
  RnoR = list(use = TRUE, wet = 1.0, smooth = TRUE),
  blank = list(data = TRUE, shapefile = SHAPEFILE_PATH),
  output = list(dir = OUTPUT_DIR, format = "rr_mrg_%s%s%s.nc"),
  precision = list(from.data = TRUE, prec = "short"),
  GUI = FALSE
)

if (!is.null(status) && status == 0) {
  cat("=== Merging completado exitosamente ===\n")
} else {
  cat("=== Ocurrió una advertencia o error durante la ejecución. Revisar log_file.txt ===\n")
}
```

---

## 2. Script de Producción: Fusión de Temperatura Máxima Diaria con DEM (`secuencia_merging_temp.R`)

```r
#!/usr/bin/env Rscript

suppressPackageStartupMessages({
  library(CDT)
})

# 1. Configuración de Directorios y Rutas
BASE_DIR       <- "D:/ClimateData"
STN_FILE       <- file.path(BASE_DIR, "stations/daily_tmax_cdt.csv")
REANALYSIS_DIR <- file.path(BASE_DIR, "reanalysis/era5_land_tmax")
DEM_FILE       <- file.path(BASE_DIR, "topography/srtm_dem_90m.nc")
OUTPUT_DIR     <- file.path(BASE_DIR, "merged/daily_tmax")
SHAPEFILE_PATH <- file.path(BASE_DIR, "gis/country_boundary.shp")

START_DATE <- "20230101"
END_DATE   <- "20230131"

cat(sprintf("=== Iniciando Merging de Temperatura (Tmax): %s a %s ===\n", START_DATE, END_DATE))

# 2. Opciones Globales de Fusión
merging.options(
  mrgMinNumberSTN       = 5,
  rkMinNumberSTN        = 8,
  useLocalInterpolation = TRUE,
  powerWeightIDW        = 2.0
)

# 3. Invocación de Merging con Regression Kriging (RK)
status <- cdtMergingTempCMD(
  time.step = "daily",
  dates = list(
    from = "range", 
    pars = list(start = START_DATE, end = END_DATE)
  ),
  station.data = list(
    file = STN_FILE, 
    sep = ",", 
    na.strings = "-99"
  ),
  netcdf.data = list(
    dir = REANALYSIS_DIR, 
    format = "era5_tmax_%s%s%s.nc",
    varid = "t2m", 
    ilon = 1, 
    ilat = 2
  ),
  merge.method = list(
    method = "RK", 
    nrun = 3, 
    pass = c(1.0, 0.75, 0.5)
  ),
  interp.method = list(
    method = "idw", 
    nmin = 8, 
    nmax = 24, 
    maxdist = 3.5,
    use.block = TRUE, 
    vargrd = FALSE
  ),
  auxvar = list(
    dem = TRUE,
    slope = TRUE,
    aspect = FALSE,
    lon = TRUE,
    lat = TRUE
  ),
  dem.data = list(
    file = DEM_FILE, 
    varid = "elevation", 
    ilon = 1, 
    ilat = 2
  ),
  grid = list(from = "data", pars = NULL),
  blank = list(data = TRUE, shapefile = SHAPEFILE_PATH),
  output = list(dir = OUTPUT_DIR, format = "tmax_mrg_%s%s%s.nc"),
  GUI = FALSE
)

if (!is.null(status) && status == 0) {
  cat("=== Merging de temperatura completado exitosamente ===\n")
} else {
  cat("=== Revisar log_file.txt para detalles del procesamiento ===\n")
}
```

---

## 3. Script de Automatización Bash / Cron

Para ejecutar la secuencia de procesamiento diario de forma desatendida en un servidor Linux:

```bash
#!/bin/bash
# crontab: 0 4 * * * /opt/scripts/run_daily_merging.sh >> /var/log/cdt_merging.log 2>&1

set -e

TODAY=$(date +%Y%m%d)
YESTERDAY=$(date -d "yesterday" +%Y%m%d)

echo "[$(date)] Iniciando procesamiento de CDT para fecha: $YESTERDAY"

# 1. Ejecutar script de R
Rscript /opt/scripts/secuencia_merging_precip.R

# 2. Validar código de salida
if [ $? -eq 0 ]; then
    echo "[$(date)] Proceso de CDT finalizado con éxito."
else
    echo "[$(date)] Error en la ejecución de CDT." >&2
    exit 1
fi
```

---

## 4. Automatización con el Lanzador de Python en Producción

Para entornos donde se requiere control de versiones de experimentos (YAML), partición de estaciones de validación independiente y ensamblado NetCDF 3D estándar CF-1.8:

```bash
# Ejecutar verificación del entorno y herramientas R
python launcher/experiment_runner.py --check-env

# Ejecutar corridas de producción por suite:
python launcher/experiment_runner.py --suite rainfall   # 15 Experimentos de Lluvia (Fase 1 + Fase 2)
python launcher/experiment_runner.py --suite tmax       # 12 Experimentos de Tmax (Fase 1 + Fase 2)
python launcher/experiment_runner.py --suite tmin       # 12 Experimentos de Tmin (Fase 1 + Fase 2)

# Ejecutar corrida batch completa (42 configuraciones: 3 Controles EXP_00 + 39 Experimentos CDT, 1991–2020)
python launcher/experiment_runner.py --suite all --region ca
```

