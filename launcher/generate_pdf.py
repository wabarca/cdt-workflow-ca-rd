"""Generador de Documento PDF de Alta Calidad para la Matriz Maestra de Experimentos CDT.

Proyecto: "Escenarios de Cambio Climático de Alta Resolución en Centroamérica y el Caribe"
Grupo Oficial: Grupo de Trabajo Regional de Escenarios de Cambio Climático de Centroamérica y el Caribe
Alcance Actual: Dominio Regional de Centroamérica (Guatemala, Belice, El Salvador, Honduras, Nicaragua, Costa Rica, Panamá)

Genera un documento técnico científico de nivel de publicación en formato VERTICAL (Portrait Letter: 8.5 x 11 pulgadas),
utilizando ReportLab, con tipografía estándar legible, espaciado armónico, cajas contenedoras tipo tarjeta,
paginación dinámica de dos pasadas ("Página X de Y"), encabezados y pies de página formales, tablas completas
de arquitectura de pasos en CDT, matrices exhaustivas para los 39 experimentos (15 Precipitación, 12 Tmax, 12 Tmin),
discusiones de resultados seccionadas por variable orientadas a la física y climatología centroamericana,
análisis prospectivo para República Dominicana, tablas completas de leaderboard de validación independiente (29 estaciones holdout ciegas),
ecuaciones matemáticas renderizadas con alta resolución tipográfica (matplotlib mathtext),
tiempos de ejecución medidos (92h 24m totales) y 21 referencias bibliográficas verificadas.
"""

from __future__ import annotations

import io
from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def render_latex_math(
    latex_lines: list[str] | str,
    max_w_pt: float = 168.0,
    max_h_pt: float = 23.0,
    fontsize: float = 9.5,
    dpi: int = 300,
) -> RLImage:
    """Renderiza ecuaciones LaTeX matemáticas usando matplotlib mathtext en un flowable PNG de alta resolución."""
    fig = plt.figure(figsize=(0.1, 0.1), dpi=dpi)
    text_str = "\n".join(latex_lines) if isinstance(latex_lines, (list, tuple)) else latex_lines
    fig.text(0, 0, text_str, fontsize=fontsize, color="#0F172A")
    fig.patch.set_alpha(0.0)
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.015, transparent=True)
    plt.close(fig)
    buf.seek(0)
    pil_img = PILImage.open(buf)
    w_px, h_px = pil_img.size
    w_pt = (w_px / dpi) * 72.0
    h_pt = (h_px / dpi) * 72.0

    scale = 1.0
    if w_pt > max_w_pt:
        scale = min(scale, max_w_pt / w_pt)
    if h_pt > max_h_pt:
        scale = min(scale, max_h_pt / h_pt)

    final_w = w_pt * scale
    final_h = h_pt * scale
    buf.seek(0)
    return RLImage(buf, width=final_w, height=final_h)


class NumberedCanvas(canvas.Canvas):
    """Canvas de dos pasadas para calcular e imprimir dinámicamente el total de páginas y encabezados/pies de página."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count: int):
        self.saveState()
        self.setFont("Helvetica", 7.8)
        self.setFillColor(colors.HexColor("#64748B"))

        # Encabezado corriente (páginas > 1)
        if self._pageNumber > 1:
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.6)
            self.line(0.50 * inch, 10.45 * inch, 8.00 * inch, 10.45 * inch)
            self.drawString(0.50 * inch, 10.50 * inch, "Escenarios de Cambio Climático de Alta Resolución — Fase Centroamérica")
            self.drawRightString(8.00 * inch, 10.50 * inch, "Grupo de Trabajo Regional")

        # Pie de página corriente (todas las páginas)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(0.50 * inch, 0.42 * inch, 8.00 * inch, 0.42 * inch)
        self.drawString(0.50 * inch, 0.30 * inch, "Climate Data Tools (CDT v8.0) • CHIRPS / CHIRTS • Estándar CF-1.8")
        page_text = f"Página {self._pageNumber} de {page_count}"
        self.drawRightString(8.00 * inch, 0.30 * inch, page_text)
        self.restoreState()


def generate_experiments_pdf(
    output_path: Path | str = "docs-private/reporte_maestro_benchmark_cdt.pdf",
    duplicate_path: Path | str | None = None,
) -> Path:
    output_pdf = Path(output_path).resolve()
    output_pdf.parent.mkdir(parents=True, exist_ok=True)

    # Documento en formato vertical (Portrait Letter: 8.5 x 11 pulgadas)
    doc = SimpleDocTemplate(
        str(output_pdf),
        pagesize=letter,
        leftMargin=0.50 * inch,
        rightMargin=0.50 * inch,
        topMargin=0.60 * inch,
        bottomMargin=0.55 * inch,
    )

    styles = getSampleStyleSheet()

    PRIMARY = colors.HexColor("#1A365D")   # Deep Navy
    SECONDARY = colors.HexColor("#0D9488") # Teal
    DARK_TEXT = colors.HexColor("#0F172A") # Slate Dark
    LIGHT_BG = colors.HexColor("#F8FAFC")  # Table Alt Row
    BORDER_COLOR = colors.HexColor("#CBD5E1")
    WINNER_BG = colors.HexColor("#ECFDF5")
    WINNER_TEXT = colors.HexColor("#065F46")
    ALERT_BG = colors.HexColor("#FFFBEB")  # Amber subtle
    ALERT_BORDER = colors.HexColor("#FDE68A")

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16.0,
        textColor=PRIMARY,
        alignment=1,
        spaceAfter=3,
    )

    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=12.0,
        textColor=SECONDARY,
        alignment=1,
        spaceAfter=3,
    )

    org_style = ParagraphStyle(
        "DocOrg",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.2,
        leading=11.0,
        textColor=DARK_TEXT,
        alignment=1,
        spaceAfter=5,
    )

    h1_style = ParagraphStyle(
        "H1Style",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.2,
        leading=13.0,
        textColor=PRIMARY,
        spaceBefore=4.0,
        spaceAfter=2.0,
    )

    h2_style = ParagraphStyle(
        "H2Style",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=8.8,
        leading=11.4,
        textColor=SECONDARY,
        spaceBefore=3.0,
        spaceAfter=1.8,
    )

    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.0,
        leading=10.8,
        textColor=DARK_TEXT,
        spaceAfter=2.5,
    )

    note_box_style = ParagraphStyle(
        "NoteBoxText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.4,
        leading=10.0,
        textColor=DARK_TEXT,
    )

    ref_style = ParagraphStyle(
        "RefText",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=6.3,
        leading=7.8,
        textColor=DARK_TEXT,
        spaceAfter=0.5,
        leftIndent=10,
        firstLineIndent=-10,
    )

    th_style = ParagraphStyle(
        "TableHeader",
        fontName="Helvetica-Bold",
        fontSize=7.6,
        leading=9.5,
        textColor=colors.white,
        alignment=1,
    )

    td_style = ParagraphStyle(
        "TableCell",
        fontName="Helvetica",
        fontSize=7.2,
        leading=9.0,
        textColor=DARK_TEXT,
    )

    td_bold = ParagraphStyle(
        "TableCellBold",
        fontName="Helvetica-Bold",
        fontSize=7.2,
        leading=9.0,
        textColor=PRIMARY,
        alignment=1,
    )

    th_sm = ParagraphStyle(
        "TableHeaderSm",
        fontName="Helvetica-Bold",
        fontSize=7.0,
        leading=8.8,
        textColor=colors.white,
        alignment=1,
    )

    th_xs = ParagraphStyle(
        "TableHeaderXs",
        fontName="Helvetica-Bold",
        fontSize=6.6,
        leading=8.2,
        textColor=colors.white,
        alignment=1,
    )

    td_sm = ParagraphStyle(
        "TableCellSm",
        fontName="Helvetica",
        fontSize=6.6,
        leading=8.0,
        textColor=DARK_TEXT,
    )

    td_sm_bold = ParagraphStyle(
        "TableCellSmBold",
        fontName="Helvetica-Bold",
        fontSize=6.6,
        leading=8.0,
        textColor=PRIMARY,
        alignment=1,
    )

    td_xs = ParagraphStyle(
        "TableCellXs",
        fontName="Helvetica",
        fontSize=6.2,
        leading=7.6,
        textColor=DARK_TEXT,
    )

    td_xs_bold = ParagraphStyle(
        "TableCellXsBold",
        fontName="Helvetica-Bold",
        fontSize=6.2,
        leading=7.6,
        textColor=PRIMARY,
        alignment=1,
    )

    th_lb = ParagraphStyle(
        "TableHeaderLb",
        fontName="Helvetica-Bold",
        fontSize=5.8,
        leading=7.2,
        textColor=colors.white,
        alignment=1,
    )

    td_lb = ParagraphStyle(
        "TableCellLb",
        fontName="Helvetica",
        fontSize=5.6,
        leading=6.8,
        textColor=DARK_TEXT,
        alignment=1,
    )

    td_lb_bold = ParagraphStyle(
        "TableCellLbBold",
        fontName="Helvetica-Bold",
        fontSize=5.6,
        leading=6.8,
        textColor=PRIMARY,
        alignment=1,
    )

    td_lb_winner = ParagraphStyle(
        "TableCellLbWinner",
        fontName="Helvetica-Bold",
        fontSize=5.6,
        leading=6.8,
        textColor=WINNER_TEXT,
        alignment=1,
    )

    th_val = ParagraphStyle(
        "TableHeaderVal",
        fontName="Helvetica-Bold",
        fontSize=6.2,
        leading=7.8,
        textColor=colors.white,
        alignment=1,
    )

    td_val = ParagraphStyle(
        "TableCellVal",
        fontName="Helvetica",
        fontSize=5.6,
        leading=7.0,
        textColor=DARK_TEXT,
    )

    td_val_bold = ParagraphStyle(
        "TableCellValBold",
        fontName="Helvetica-Bold",
        fontSize=5.6,
        leading=7.0,
        textColor=PRIMARY,
        alignment=1,
    )

    story = []

    # =========================================================================
    # PÁGINA 1: PORTADA, PROBLEMA CIENTÍFICO Y GLOSARIO
    # =========================================================================
    story.append(Paragraph("INFORME MAESTRO DE RESULTADOS Y MATRIZ DE EXPERIMENTOS DE FUSIÓN CLIMÁTICA CON CDT (1991–2020)", title_style))
    story.append(Paragraph("Proyecto: “Escenarios de Cambio Climático de Alta Resolución en Centroamérica y el Caribe” — <b>Fase Centroamérica</b>", subtitle_style))
    story.append(Paragraph("<b>Grupo de Trabajo Regional de Escenarios de Cambio Climático de Centroamérica y el Caribe</b>", org_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=SECONDARY, spaceBefore=0, spaceAfter=4))

    # Caja de advertencia de alcance geográfico
    t_scope = Table([[
        Paragraph(
            "<b>NOTA DE ALCANCE GEOGRÁFICO REGIONAL:</b> Los resultados, tableros de validación independiente y análisis técnicos documentados en el presente informe corresponden <b>estrictamente al dominio de Centroamérica</b> (Guatemala, Belice, El Salvador, Honduras, Nicaragua, Costa Rica y Panamá), evaluados frente a su red de estaciones meteorológicas de superficie. Las simulaciones análogas para <b>República Dominicana</b> corresponden a la siguiente etapa de ejecución operativa y no forman parte de este conjunto de cómputo; al final del informe se presenta un análisis prospectivo sobre su extrapolación.",
            note_box_style,
        )
    ]], colWidths=[7.50 * inch])
    t_scope.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ALERT_BG),
        ("BOX", (0, 0), (-1, -1), 0.8, ALERT_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t_scope)
    story.append(Spacer(1, 3))

    story.append(Paragraph("1. Justificación Científica del Problema y Objetivos de la Fusión", h1_style))
    story.append(Paragraph(
        "Los conjuntos de datos climáticos satelitales y de reanálisis global presentan discrepancias sistemáticas e importantes con respecto a la realidad observada en superficie en regiones tropicales complejas: "
        "<br/><br/>"
        "• <b>Precipitación (CHIRPS v2.0 y CHIRPS v3.0):</b> Sobreestimación de lloviznas espurias (<i>drizzle effect</i>) debida a la reflectividad infrarroja de cirros fríos durante la <i>Canícula</i> en el Corredor Seco Centroamericano (Funk et al., 2015; Maldonado et al., 2016); subestimación de picos ciclónicos (&gt;100 mm/día) por alisado espacial del píxel de 5.5 km (Dinku et al., 2018); y falta de resolución del forzamiento orográfico fino en barlovento/sotavento (Daly et al., 2008). "
        "<br/><br/>"
        "• <b>Temperatura Máxima (CHIRTS Tmax):</b> No modela la radiación solar directa según la orientación de ladera (<i>aspect</i>: calentamiento matutino este vs máximo vespertino oeste) ni captura olas de calor (&gt;38 &deg;C) en depresiones áridas (Golfo de Fonseca, valles tectónicos) (Coles, 2001; Funk et al., 2019). "
        "<br/><br/>"
        "• <b>Temperatura Mínima (CHIRTS Tmin):</b> No modela inversiones térmicas nocturnas ni drenaje catabático en valles intramontanos cerrados (Quetzaltenango, altiplano occidental) con heladas (&lt;0 &deg;C), ni caídas térmicas bruscas asimétricas por frentes fríos invernales (<i>Nortes</i>) (Alfaro et al., 2018). "
        "<br/><br/>"
        "<b>Objetivo:</b> Ejecutar una matriz de <b>58 configuraciones evaluadas</b> (<b>4 controles de referencia sobre la malla satelital original sin corregir [<code>EXP_R00</code> CHIRPS v2.0, <code>EXP_R00_v3</code> CHIRPS v3.0, <code>EXP_TX00</code> CHIRTS Tmax, <code>EXP_TN00</code> CHIRTS Tmin]</b> más <b>54 experimentos controlados en CDT</b>: 15 de Precipitación con CHIRPS v2.0, 15 de Precipitación con CHIRPS v3.0, 12 de Tmax y 12 de Tmin) para determinar las configuraciones óptimas climatológicas y estadísticas que propaguen coherentemente la información de estaciones sin generar artefactos espaciales.",
        body_style,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("2. Glosario de Siglas y Acrónimos Técnicos", h1_style))
    th_glo = [Paragraph("Sigla", th_style), Paragraph("Nombre Completo", th_style), Paragraph("Definición y Rol en el Procesamiento", th_style)]
    rows_glo = [
        [Paragraph("<b>CDT</b>", td_bold), Paragraph("Climate Data Tools (IRI Columbia)", td_style), Paragraph("Paquete R para control de calidad, homogeneización, corrección de sesgo y fusión espacial.", td_style)],
        [Paragraph("<b>CHIRPS / CHIRTS</b>", td_bold), Paragraph("CHG Infrared Precipitation / Temp. with Stations", td_style), Paragraph("Bases de datos satelitales cuasi-globales a 0.05° (~5.5 km) de precipitación y temperatura diaria.", td_style)],
        [Paragraph("<b>DEM SRTM</b>", td_bold), Paragraph("Shuttle Radar Topography Mission (90m)", td_style), Paragraph("Modelo Digital de Elevación para gradiente vertical (&part;<i>T</i>/&part;<i>z</i> &approx; -6.5 &deg;C/km) y sombras orográficas.", td_style)],
        [Paragraph("<b>SBA / RK</b>", td_bold), Paragraph("Spatio-Temporal Bias Adjustment / Regression Kriging", td_style), Paragraph("SBA aplica ajuste residual directo. RK combina regresión lineal multivariada con Kriging de residuos.", td_style)],
        [Paragraph("<b>BSc / CSc</b>", td_bold), Paragraph("Barnes Scheme / Cressman Scheme", td_style), Paragraph("Análisis objetivo: Barnes aplica decaimiento gaussiano continuo; Cressman usa radio esférico finito.", td_style)],
        [Paragraph("<b>NN-3D / RnoR</b>", td_bold), Paragraph("Nearest Neighbor 3D / Rain-No-Rain Mask", td_style), Paragraph("NN-3D pondera distancia y cota altimétrica (&Delta;<i>z</i>). RnoR es un filtro logístico para días secos.", td_style)],
        [Paragraph("<b>QM / KGE</b>", td_bold), Paragraph("Quantile Mapping / Kling-Gupta Efficiency", td_style), Paragraph("QM iguala funciones acumuladas de probabilidad. KGE evalúa correlación, sesgo y variabilidad.", td_style)],
    ]
    t_glo = Table([th_glo] + rows_glo, colWidths=[0.90 * inch, 2.30 * inch, 4.30 * inch])
    t_glo.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.0),
    ]))
    story.append(t_glo)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 2: ARQUITECTURA SECUENCIAL DE PASOS EN CDT
    # =========================================================================
    story.append(Paragraph("3. Arquitectura de Flujo Secuencial por Pasos en CDT", h1_style))
    story.append(Paragraph(
        "La metodología de fusión en CDT se estructura en etapas analíticas secuenciales independientes que permiten aislar y evaluar rigurosamente el impacto de cada técnica en el modelado climático regional:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    story.append(Paragraph("3.1. Secuencia de Procesamiento para Precipitación (3 Etapas en CDT)", h2_style))
    story.append(Paragraph("<font size=7.5 color='#475569'><i>Ruta en CDT GUI: Gridding > Merging Climate Data > Rainfall Data</i></font>", body_style))

    th_arch_r = [
        Paragraph("Paso en CDT", th_sm),
        Paragraph("Acción en CDT", th_sm),
        Paragraph("Opciones y Parámetros que se Varían (Detalle Exhaustivo)", th_sm),
    ]
    rows_arch_r = [
        [
            Paragraph("<b>Paso 1:<br/>Compute Bias Coefficients</b><br/><i>(Cálculo de Coefs. de Sesgo)</i>", td_sm_bold),
            Paragraph("Modela estadísticamente las discrepancias espaciales y distribucionales entre satélite y observaciones de estaciones de superficie.", td_sm),
            Paragraph("• <b>Métodos de Estimación de Sesgo:</b> Multiplicativo móvil (<code>mbvar</code>, ventana temporal móvil de &plusmn;5 días), Mensual climatológico fijo (<code>mbmon</code>), Quantile Mapping paramétrico (<code>qmdist</code> con función analítica teórica), Quantile Mapping empírico no paramétrico (<code>qmecdf</code> directamente sobre la curva observada).<br/>• <b>Distribuciones de Probabilidad:</b> Bernoulli-Gamma, Bernoulli-Weibull, Bernoulli-LogNormal (modelado mixto: probabilidad de ocurrencia binaria <i>wet &ge; 1.0 mm</i> y distribución de intensidad continua).<br/>• <b>Interpolación Espacial de Coeficientes:</b> IDW (<i>p</i>=2.0, radios de búsqueda 0.9° a 1.5°, nmin=3–4, nmax=8–12), Kriging Ordinario (<code>okr</code>), Kriging por Bloques (<code>use_block=TRUE</code> con integración numérica sobre celda de 5.5 km y semivariogramas esférico, exponencial y gaussiano).<br/>• <b>Opciones Avanzadas de CDT:</b> Función de agregación del sesgo (<code>mulBiasFunction: 'mean'</code> aritmética vs <code>'median'</code> robusta para neutralizar tormentas convectivas severas aisladas); contención marina costera mediante malla gruesa (<code>addCoarseGrid: true</code>, <code>resCoarseGrid: 1.0°</code>) que atenúa residuos a cero en el océano.", td_sm),
        ],
        [
            Paragraph("<b>Paso 2:<br/>Apply Bias Correction</b><br/><i>(Aplicación del Ajuste de Sesgo)</i>", td_sm_bold),
            Paragraph("Transforma y calibra las 10,958 grillas diarias crudas de satélite aplicando los coeficientes calculados en el Paso 1.", td_sm),
            Paragraph("• <b>Rango Temporal de Procesamiento:</b> Serie histórica continua 1991–2020 (10,958 días / 30 años climatológicos estándar).<br/>• <b>Archivos de Entrada:</b> Parámetros estructurados en archivo binario <code>.rds</code> generado en el Paso 1 (coeficientes espaciales o funciones acumuladas de cuantiles).<br/>• <b>Grillas Satelitales Objetivo:</b> CHIRPS v2.0 diario en formato NetCDF a resolución nativa de 0.05° (~5.5 km) con patrón <code>chirps-v2.0.%s.%s.%s.nc</code>.<br/>• <b>Optimización Algorítmica y Paralelismo:</b> Despacho multihilo en clúster local (<code>parsL <- doparallel.cond(...)</code>); evaluación cuantil acelerada mediante interpolación vectorial sobre <code>stats::knots()</code> en <code>qmecdf</code> (reducción de latencia de 30 h a 12 min).<br/>• <b>Formato de Salida:</b> Grillas diarias NetCDF ajustadas <code>rr_adj_%s%s%s.nc</code>.", td_sm),
        ],
        [
            Paragraph("<b>Paso 3:<br/>Merging Data</b><br/><i>(Fusión Espacial de Datos)</i>", td_sm_bold),
            Paragraph("Combina las grillas satelitales corregidas (<i>first guess</i>) con las observaciones de estaciones meteorológicas de superficie.", td_sm),
            Paragraph("• <b>Métodos Geoestadísticos de Fusión:</b> Spatio-Temporal Bias Adjustment (<b>SBA</b>), Regression Kriging (<b>RK</b>), Barnes Objective Analysis (<b>BSc</b>), Cressman Scheme (<b>CSc</b>).<br/>• <b>Esquemas Multi-Pasada:</b> 3 o 4 pasadas con radios decrecientes (ej. regional 1.0°, 0.75°, 0.50°; local anti-cruce 1.0°, 0.67°, 0.33°; o Cressman 1.0°, 0.75°, 0.50°, 0.25°).<br/>• <b>Máscara Lluvia/No-Lluvia (RnoR):</b> Clasificación probabilística binomial (<code>logit</code>, <i>wet</i> = 1.0 mm); corte binario rígido (<code>CutOff=3</code> a 0.5 mm) vs <b>transición continua suave</b> (<code>RnoRCutOff = 2</code> entre 0.1 y 1.0 mm); suavizado espacial gaussiano (<code>smooth: true</code>).<br/>• <b>Interpolación de Residuales:</b> Modified Shepard con control de derivadas locales y ponderación direccional; Spheremap en esfera terrestre real (distancia de gran círculo); IDW (<i>p</i>=2.0); OKR por bloques; Vecino 3D (NN-3D) acoplado a elevación.<br/>• <b>Covariables Físicas y Recorte:</b> DEM SRTM, pendiente (<i>slope</i>), orientación (<i>aspect</i>) y lat/lon en RK; recorte cartográfico con shapefile y buffer de 10 km.", td_sm),
        ],
    ]
    t_arch_r = Table([th_arch_r] + rows_arch_r, colWidths=[1.40 * inch, 2.10 * inch, 4.00 * inch])
    t_arch_r.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(t_arch_r)
    story.append(PageBreak())

    story.append(Paragraph("3.2. Secuencia de Procesamiento para Temperatura (5 Etapas en CDT)", h2_style))
    story.append(Paragraph("<font size=7.5 color='#475569'><i>Ruta en CDT GUI: Gridding > Merging Climate Data > Temperatures Data</i></font>", body_style))

    th_arch_t = [
        Paragraph("Paso en CDT", th_xs),
        Paragraph("Acción en CDT", th_xs),
        Paragraph("Opciones y Parámetros que se Varían (Detalle Exhaustivo)", th_xs),
    ]
    rows_arch_t = [
        [
            Paragraph("<b>Paso 1:<br/>Compute Downscaling Coeffs</b><br/><i>(Coefs. Desescalado)</i>", td_xs_bold),
            Paragraph("Modela empíricamente el gradiente térmico vertical ambiental (<i>lapse rate</i>, &part;<i>T</i>/&part;<i>z</i>) entre estaciones y elevación.", td_xs),
            Paragraph("• <b>Paso Temporal:</b> Coeficientes diarios móviles (&plusmn;5 días), mensuales fijos o estacionales.<br/>• <b>Topografía Base:</b> DEM SRTM de 90 m remuestreado a 0.05° o resolución nativa de 0.01° (~1.1 km).<br/>• <b>Modelado Estadístico:</b> Regresión lineal univariada estación–altitud o GLM multivariado con pendiente (<i>slope</i>) y orientación de ladera (<i>aspect</i>).<br/>• <b>Salida:</b> Archivo binario <code>.rds</code> estructurado con la matriz de coeficientes altimétricos por periodo.", td_xs),
        ],
        [
            Paragraph("<b>Paso 2:<br/>Downscaling Data</b><br/><i>(Desescalado Espacial Grillas)</i>", td_xs_bold),
            Paragraph("Proyecta y remuestrea las grillas térmicas satelitales/reanálisis sobre la malla topográfica fina del DEM.", td_xs),
            Paragraph("• <b>Métodos de Interpolación Espacial:</b> Bilineal (<code>blin</code>), IDW local o Kriging Ordinario (<code>okr</code>).<br/>• <b>Resolución y Malla Objetivo:</b> Grilla regular a 0.05° (~5.5 km) o 0.01° (~1.1 km) sincronizada con el DEM regional.<br/>• <b>Rango Temporal:</b> Procesamiento continuo de los 10,958 días (1991–2020).<br/>• <b>Salida Estandarizada:</b> NetCDF desescalados topográficamente <code>tmax_down_%s%s%s.nc</code> / <code>tmin_down_%s%s%s.nc</code>.", td_xs),
        ],
        [
            Paragraph("<b>Paso 3:<br/>Compute Bias Coefficients</b><br/><i>(Cálculo Coefs. Sesgo)</i>", td_xs_bold),
            Paragraph("Calcula las discrepancias espaciales y distribucionales entre las temperaturas desescaladas y las estaciones observadas.", td_xs),
            Paragraph("• <b>Métodos de Sesgo Térmico:</b> Multiplicativo móvil (<code>mbvar</code> &plusmn;5 días), Sesgo mensual fijo (<code>mbmon</code>), Quantile Mapping paramétrico (<code>qmdist</code>), QM empírico no paramétrico (<code>qmecdf</code>).<br/>• <b>Distribuciones Teóricas Continuas:</b> Normal gaussiana (<code>norm</code>), Asimétrica Skew-Normal (<code>snorm</code> para descensos bruscos por frentes fríos <i>Nortes</i> en Tmin u olas de calor en Tmax), Valores extremos Gumbel (<code>gumbel</code> para colas de eventos extremos >P95 en Tmax o heladas <P05 en Tmin), Log-Normal.<br/>• <b>Interpolación Espacial de Coeficientes:</b> IDW (<i>p</i>=2.0, radio sinóptico de 3.5°, nmin=4, nmax=12), OKR con variogramas Sph, Exp, Gau y Pen, Ponderación tridimensional NN-3D considerando diferencia altimétrica &Delta;<i>z</i>.", td_xs),
        ],
        [
            Paragraph("<b>Paso 4:<br/>Apply Bias Correction</b><br/><i>(Aplicación Ajuste Sesgo)</i>", td_xs_bold),
            Paragraph("Aplica las funciones de ajuste calculadas en el Paso 3 a las 10,958 grillas diarias desescaladas.", td_xs),
            Paragraph("• <b>Rango Temporal:</b> Serie 1991–2020 continua.<br/>• <b>Archivo de Entrada:</b> Parámetros estructurados y curvas CDF en archivo <code>.rds</code> del Paso 3.<br/>• <b>Transformación:</b> Corrección multiplicativa proporcional o traslación no lineal cuantil a cuantil celda por celda.<br/>• <b>Salida:</b> Grillas NetCDF calibradas <code>tmax_adj_%s%s%s.nc</code> / <code>tmin_adj_%s%s%s.nc</code>.", td_xs),
        ],
        [
            Paragraph("<b>Paso 5:<br/>Merging Data</b><br/><i>(Fusión Espacial de Residuales)</i>", td_xs_bold),
            Paragraph("Fusión final entre las grillas desescaladas/ajustadas (<i>first guess</i>) y las observaciones puntuales de estaciones.", td_xs),
            Paragraph("• <b>Métodos de Fusión:</b> Regression Kriging (<b>RK</b>) multivariado vs SBA.<br/>• <b>Covariables Físicas Acopladas:</b> DEM (elevación sobre el nivel del mar), pendiente del terreno, orientación de ladera (<i>aspect</i>), coordenadas lat/lon.<br/>• <b>Esquemas Multi-Pasada:</b> 3 pasadas decrecientes (1.0°, 0.75°, 0.50°) o Cressman 4 pasadas (1.0°, 0.75°, 0.50°, 0.25°).<br/>• <b>Interpolación de Residuales Térmicos:</b> IDW (3.5°), OKR por bloques, <b>NN-3D con restricción vertical estricta</b> (&Delta;<i>z</i> con el DEM para resolver inversiones térmicas y drenaje de aire frío nocturno), Barnes (<b>BSc</b>) gaussiano continuo para amortiguamiento marino costero.<br/>• <b>Salida Final:</b> NetCDF diarios fusionados y ensamblados en archivo 3D multitemporal conforme a CF-1.8.", td_xs),
        ],
    ]
    t_arch_t = Table([th_arch_t] + rows_arch_t, colWidths=[1.40 * inch, 2.10 * inch, 4.00 * inch])
    t_arch_t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(t_arch_t)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 10: VALIDACIÓN CRUZADA INDEPENDIENTE Y MÉTRICAS CUANTITATIVAS
    # =========================================================================
    story.append(Paragraph("4. Protocolo de Evaluación: Validación Cruzada Independiente (Holdout), Experimento Control EXP_00 (Malla Sin Corregir) y Estadísticos", h1_style))
    story.append(Paragraph(
        "<b>Mecanismo de Evaluación Ciega (Holdout Validation) y Cálculo de Estadísticos de Referencia con la Malla Sin Corregir (<code>EXP_00</code>):</b> Para garantizar una evaluación estrictamente independiente e insesgada, el orquestador (<code>launcher/station_manager.py</code>) separa la red centroamericana (266 estaciones) en: "
        "<b>(1) Subconjunto de Entrenamiento (237 estaciones, ~89%)</b>, ingresado a CDT; y "
        "<b>(2) Subconjunto de Validación Ciega (29 estaciones retenidas, ~11%)</b>, completamente excluido de CDT. "
        "Adicionalmente, mediante el módulo <code>launcher/evaluate_raw_baseline.py</code> se ejecutan automáticamente los <b>3 Experimentos de Referencia <code>EXP_00</code> (<code>EXP_R00_Raw_CHIRPS</code>, <code>EXP_TX00_Raw_CHIRTS</code> y <code>EXP_TN00_Raw_CHIRTS</code>)</b>, los cuales extraen directamente por vecino más cercano (<i>point-to-pixel</i>) la serie diaria 1991–2020 (10,958 días) sobre la <b>malla satelital/reanálisis original a 0.05° sin ningún desescalado topográfico, corrección de sesgo ni fusión con estaciones</b>, evaluándola contra las mismas 29 estaciones <i>holdout</i>. Esto permite distinguir rigurosamente entre el <b>Control 00 (Malla Satelital Cruda Sin Corregir)</b> y el <b>Experimento 01 (Línea Base de Interpolación 2D en CDT)</b>, cuantificando el aporte neto real (&Delta;KGE, &Delta;RMSE, &Delta;GSS) de cada etapa de CDT:",
        body_style,
    ))
    story.append(Spacer(1, 1))

    story.append(Paragraph("4.1. Métricas Continuas (Magnitud, Dispersión y Balance del Error)", h2_style))
    th_val_c = [
        Paragraph("Métrica", th_val),
        Paragraph("Ecuación Matemática", th_val),
        Paragraph("Qué Cuantifica y Rango Óptimo", th_val),
        Paragraph("Interpretación Física y Climatológica Regional", th_val),
    ]
    rows_val_c = [
        [
            Paragraph("<b>KGE</b><br/><i>Kling-Gupta Efficiency</i><br/>(Gupta et al., 2009)", td_val_bold),
            render_latex_math([r'$KGE = 1 - \sqrt{(r - 1)^2 + (\beta - 1)^2 + (\gamma - 1)^2}$',
                               r'$\beta = \frac{\mu_S}{\mu_O}, \quad \gamma = \frac{\sigma_S/\mu_S}{\sigma_O/\mu_O}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Descompone el error en 3 ejes ortogonales: dinámica temporal (<i>r</i>), sesgo de volumen (&beta;) y dispersión relativa (&gamma;).<br/><b>Rango:</b> (&minus;&infin;, 1]. <b>Óptimo: 1.0</b>.<br/><i>KGE &gt; 0.3 indica habilidad predictiva real sobre la media.</i>", td_val),
            Paragraph("<b>Métrica rectora multiobjetivo:</b> Equilibra dinámica sinóptica, conservación de masa y dispersión. Evita que modelos que alisan la varianza obtengan puntajes artificialmente altos.", td_val),
        ],
        [
            Paragraph("<b>r</b><br/><i>Correlación de Pearson</i>", td_val_bold),
            render_latex_math([r'$r = \frac{\mathrm{Cov}(S, O)}{\sigma_S \cdot \sigma_O}$',
                               r'$\mathrm{Cov}(S,O) = \frac{1}{N}\sum (S_i - \bar{S})(O_i - \bar{O})$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Covarianza lineal y sincronía temporal de fases de la señal.<br/><b>Rango:</b> [&minus;1, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Sincronía de eventos:</b> Mide la fidelidad para captar la llegada y ciclo estacional de ondas tropicales, frentes fríos (<i>Nortes</i>) y giros ciclónicos, independiente del sesgo de escala.", td_val),
        ],
        [
            Paragraph("<b>RMSE</b><br/><i>Root Mean Square Error</i>", td_val_bold),
            render_latex_math(r'$RMSE = \sqrt{\frac{1}{N} \sum_{i=1}^N (S_i - O_i)^2}$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Magnitud cuadrática media del error en unidades físicas (mm o &deg;C).<br/><b>Rango:</b> [0, &infin;). <b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Sensibilidad a extremos:</b> Penaliza desproporcionadamente errores grandes; detecta fallas severas en núcleos convectivos intensos (&gt;100 mm) u olas de calor (&gt;38 &deg;C).", td_val),
        ],
        [
            Paragraph("<b>MAE</b><br/><i>Mean Absolute Error</i>", td_val_bold),
            render_latex_math(r'$MAE = \frac{1}{N} \sum_{i=1}^N |S_i - O_i|$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Magnitud lineal promedio del error absoluto en unidades físicas (mm o &deg;C).<br/><b>Rango:</b> [0, &infin;). <b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Magnitud típica diaria:</b> Discrepancia esperada en un día cualquiera; ofrece una lectura no sesgada por valores atípicos (<i>outliers</i>) aislados.", td_val),
        ],
        [
            Paragraph("<b>PBIAS</b><br/><i>Percent Bias</i>", td_val_bold),
            render_latex_math(r'$PBIAS = \left[ \frac{\sum (S_i - O_i)}{\sum O_i} \right] \times 100\%$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Desviación porcentual neta acumulada de volumen.<br/><b>Rango:</b> (&minus;&infin;, &infin;)%. <b>Óptimo: 0.0%</b>.", td_val),
            Paragraph("<b>Conservación de balance:</b> Cuantifica el déficit (&minus;) o superávit (+) acumulado total; esencial en balances hídricos para no falsear la disponibilidad de agua en cuencas.", td_val),
        ],
        [
            Paragraph("<b>GSS</b><br/><i>Global Skill Score</i><br/>(Índice Multicriterio)", td_val_bold),
            render_latex_math([r'$\mathrm{GSS}_{\mathrm{rain}} = 0.35\,\mathrm{KGE} + 0.25\,r + 0.20\,\mathrm{ETS} + 0.20\,S_{\mathrm{pbias}}$',
                               r'$\mathrm{GSS}_{\mathrm{temp}} = 0.40\,\mathrm{KGE} + 0.30\,r + 0.15\,S_{\mathrm{nrmse}} + 0.15\,S_{\mathrm{pbias}}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Índice sintético multiobjetivo normalizado que pondera dinámica temporal, precisión cuadrática, sesgo y extremos.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Criterio rector de selección:</b> Previene la sobreoptimización de una métrica aislada; garantiza que el modelo ganador equilibre dinámica sinóptica, balance volumétrico y captura de extremos.", td_val),
        ],
    ]
    t_val_c = Table([th_val_c] + rows_val_c, colWidths=[0.85 * inch, 2.40 * inch, 2.10 * inch, 2.15 * inch])
    t_val_c.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("VALIGN", (1, 1), (1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 0.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.8),
    ]))
    story.append(t_val_c)
    story.append(Spacer(1, 2))

    story.append(Paragraph("4.2. Métricas Categóricas y Detección de Lluvia (&ge; 1.0 mm/día)", h2_style))
    th_val_k = [
        Paragraph("Métrica", th_val),
        Paragraph("Ecuación Matemática", th_val),
        Paragraph("Qué Cuantifica y Rango Óptimo", th_val),
        Paragraph("Interpretación Física y Climatológica Regional", th_val),
    ]
    rows_val_k = [
        [
            Paragraph("<b>POD</b><br/><i>Probability of Detection</i>", td_val_bold),
            render_latex_math(r'$POD = \frac{a}{a + c}$', max_w_pt=168.0, max_h_pt=18.0),
            Paragraph("Fracción de días lluviosos observados que fueron detectados por el modelo.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Sensibilidad de lluvia:</b> Mide la eficacia del satélite fusionado para captar precipitación real sin perder eventos agronómicamente significativos.", td_val),
        ],
        [
            Paragraph("<b>FAR</b><br/><i>False Alarm Ratio</i>", td_val_bold),
            render_latex_math(r'$FAR = \frac{b}{a + b}$', max_w_pt=168.0, max_h_pt=18.0),
            Paragraph("Fracción de lluvia simulada que resultó ser día seco en superficie.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Control de lloviznas espurias:</b> Cuantifica la persistencia del efecto <i>drizzle</i> y falsa lluvia por cirros fríos; clave para validar la máscara RnoR en la Canícula.", td_val),
        ],
        [
            Paragraph("<b>ETS</b><br/><i>Equitable Threat Score</i><br/>(Gilbert Skill Score)", td_val_bold),
            render_latex_math([r'$ETS = \frac{a - a_r}{a + b + c - a_r}$',
                               r'$a_r = \frac{(a+b)(a+c)}{n}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Detección equitativa penalizando falsas alarmas y fallos, descontando aciertos fortuitos.<br/><b>Rango:</b> [&minus;1/3, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Destreza sobre el azar:</b> Excluye los aciertos que ocurrirían por mera probabilidad climatológica; ETS &gt; 0 certifica habilidad predictiva real de la fusión.", td_val),
        ],
        [
            Paragraph("<b>HSS</b><br/><i>Heidke Skill Score</i>", td_val_bold),
            render_latex_math(r'$HSS = \frac{2(ad - bc)}{(a+c)(c+d) + (a+b)(b+d)}$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Exactitud de clasificación binaria (lluvia / no-lluvia) relativa al azar.<br/><b>Rango:</b> (&minus;&infin;, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Habilidad categórica global:</b> Evalúa conjuntamente el acierto en días secos (rachas sin lluvia en Corredor Seco) y días húmedos, validando la Canícula.", td_val),
        ],
    ]
    t_val_k = Table([th_val_k] + rows_val_k, colWidths=[0.85 * inch, 2.40 * inch, 2.10 * inch, 2.15 * inch])
    t_val_k.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("VALIGN", (1, 1), (1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 0.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.8),
    ]))
    story.append(t_val_k)
    story.append(PageBreak())


    # =========================================================================
    # PÁGINA 3: SUITE A - PRECIPITACIÓN FASE 1 (EVALUACIÓN PRELIMINAR: R01 A R10)
    # =========================================================================
    story.append(Paragraph("5.1. Suite A: Precipitación Diaria — Control 00 (Malla Sin Corregir) y Fase 1 (EXP-R01 a EXP-R10)", h1_style))
    story.append(Paragraph(
        "Batería experimental estructurada según el Control de Referencia Satelital Crudo (<code>EXP-R00</code>) y los 3 pasos de CDT para aislar efectos de corrección de sesgo, filtro RnoR y métodos de interpolación en el istmo centroamericano:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_r = [
        Paragraph("ID Exp.", th_sm),
        Paragraph("Paso 1: Compute Bias Coeffs", th_sm),
        Paragraph("Paso 2: Apply Bias", th_sm),
        Paragraph("Paso 3: Merging Data (Fusión)", th_sm),
        Paragraph("Hipótesis Física y Climatológica Regional", th_sm),
    ]
    rows_r = [
        [
            Paragraph("<b>EXP-R00</b><br/><font color='#1E40AF' size=5.5><b>[Control 00]</b></font>", td_sm_bold),
            Paragraph("• <b>No aplica</b> (Sin cálculo de coeficientes de sesgo en CDT)", td_sm),
            Paragraph("• <b>No aplica</b> (Malla CHIRPS v2.0 nativa a 0.05° sin corregir, 1991–2020)", td_sm),
            Paragraph("• <b>No aplica</b> (Extracción directa <i>point-to-pixel</i> vía <code>evaluate_raw_baseline.py</code> sin estaciones)", td_sm),
            Paragraph("<b>Estadísticos de Referencia Base (Malla Original Sin Corregir):</b> Cuantifica el desempeño nativo de CHIRPS v2.0 crudo frente a las 29 estaciones ciegas (GSS=0.449, KGE=0.315, RMSE=13.35 mm, FAR=0.362) como línea cero de referencia.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R01</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (móvil &plusmn;5 d)<br/>• Interp: IDW (<i>p</i>=2.0, radio 1.5°, nmin=4, nmax=12)", td_sm),
            Paragraph("• Ajuste multiplicativo sobre grillas CHIRPS 1991–2020<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA monocapa</b> (1 pasada a 1.0°)<br/>• Interp: IDW (1.5°)<br/>• RnoR: <b>Desactivada</b> (<code>use=false</code>)<br/>• Covariables: Ninguna", td_sm),
            Paragraph("<b>Control Nulo Determinista (Línea Base):</b> Mide discrepancia satelital pura sin control de lloviznas espurias (<i>drizzle</i>) ni esquemas multiescala.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R02</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (<i>p</i>=2.0, radio 1.5°)", td_sm),
            Paragraph("• Ajuste multiplicativo sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: IDW (1.5°)<br/>• RnoR: <b>Activada</b> (Logit GLM, wet=1.0 mm, CutOff=3)", td_sm),
            Paragraph("<b>Impacto del Filtro RnoR:</b> Evalúa la restauración de rachas secas reales durante la <b>Canícula</b> en el Corredor Seco Centroamericano.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R03</b>", td_sm_bold),
            Paragraph("• Método: <code>qmdist</code> (Quantile Mapping)<br/>• Distribución: <b>Bernoulli-Gamma</b><br/>• Interp: OKR por Bloques (Sph/Exp/Gau, radio 2.0°)", td_sm),
            Paragraph("• Corrección cuantil a cuantil de la CDF sobre CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: OKR por Bloques (<code>use_block=TRUE</code>)<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Régimen Convectivo Tropical:</b> Gamma modela asimetría convectiva; Kriging por bloques corrige error de soporte espacial (estación puntual vs píxel 5.5 km).", td_sm),
        ],
        [
            Paragraph("<b>EXP-R04</b>", td_sm_bold),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Bernoulli-Weibull</b><br/>• Interp: OKR por Bloques (radio 2.0°)", td_sm),
            Paragraph("• Mapeo no lineal enfocado en cuantiles extremos (&gt;P95)<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: OKR por Bloques<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Extremos Ciclónicos y Tormentas Severas:</b> Weibull captura colas pesadas (&gt;150 mm/día) provocadas por ondas del este, ciclones y giros monzónicos (CAG).", td_sm),
        ],
        [
            Paragraph("<b>EXP-R05</b>", td_sm_bold),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: Bernoulli-Weibull<br/>• Interp: OKR por Bloques (radio 2.0°)", td_sm),
            Paragraph("• Corrección de extremos sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>Regression Kriging (RK)</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pendiente + Lat + Lon</b><br/>• Residuos: OKR por bloques<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Forzamiento Orográfico Vertical:</b> Acopla el relieve en regresión determinística; modela ascenso forzado por Alisios en barlovento y sombras en sotavento.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R06</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>NN-3D con elevación DEM (&Delta;<i>z</i>)</b>", td_sm),
            Paragraph("• Ajuste proporcional tridimensional sobre CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>Barnes Objective Analysis (BSc)</b> (3 pasadas gaussianas decrecientes)<br/>• RnoR: Activada (Logit GLM)<br/>• Covariables: Ninguna", td_sm),
            Paragraph("<b>Gradientes Costeros e Insulares Suaves:</b> Función gaussiana continua de Barnes evita singularidades y ojos de buey en islas y franjas litorales.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R07</b><br/><font color='#1E40AF'><b>[Guía Oficial CDT]</b></font>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (<i>p</i>=2.0, radio 1.5°)", td_sm),
            Paragraph("• Ajuste sobre grillas satelitales<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>Cressman Scheme (CSc)</b> (4 pasadas: 1.0°, 0.75°, 0.5°, 0.25°)<br/>• RnoR: Activada (Logit GLM)<br/>• Covariables: Ninguna", td_sm),
            Paragraph("<b>Celdas Convectivas Aisladas:</b> Radios estrictamente finitos en última pasada (0.25° &approx; 27 km) para ajustar núcleos de tormenta muy localizados en la costa del Pacífico.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R08</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>Shepard Modificado</b>", td_sm),
            Paragraph("• Ajuste de sesgo con polinomios locales<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas)<br/>• Interp: Shepard Modificado con control de derivadas<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Relieve Escarpado y Cañones:</b> Polinomios de Taylor de Shepard evitan sobreoscilaciones numéricas en transiciones topográficas abruptas (cañones y fallas).", td_sm),
        ],
        [
            Paragraph("<b>EXP-R09</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>Spheremap (Gran Círculo)</b>", td_sm),
            Paragraph("• Ajuste sobre CHIRPS en coordenadas esféricas<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas)<br/>• Interp: Spheremap en esfera terrestre real<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Geometría Esférica:</b> Corrige la distorsión métrica longitudinal en distancias amplias a lo largo del istmo.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R10</b>", td_sm_bold),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: Bernoulli-Weibull<br/>• Interp: OKR por Bloques", td_sm),
            Paragraph("• Corrección distribucional de extremos ciclónicos<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>Regression Kriging (RK)</b> multiescala<br/>• <b>Covariables: DEM + Pendiente + Aspect + Lat + Lon</b><br/>• Residuos: OKR por bloques<br/>• RnoR: Activada", td_sm),
            Paragraph("<b>Máxima Complejidad Física Acoplada:</b> Incorpora orientación de ladera (<i>aspect</i>) para capturar la intercepción directa de humedad del Chorro del Caribe (CLLJ).", td_sm),
        ],
    ]
    t_table_r = Table([th_r] + rows_r, colWidths=[0.65 * inch, 1.65 * inch, 1.20 * inch, 1.80 * inch, 2.20 * inch])
    t_table_r.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_r)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 4: SUITE A - FASE 2, LEADERBOARD Y DISCUSIÓN DE PRECIPITACIÓN
    # =========================================================================
    story.append(Paragraph("5.2. Suite A: Precipitación Diaria — Fase 2 (Optimización Dirigida) y Leaderboard", h1_style))
    story.append(Paragraph(
        "A partir de los resultados de la Fase 1 en Centroamérica, donde <b>Shepard Modificado (EXP_R08)</b> y <b>Spheremap (EXP_R09)</b> demostraron superioridad concluyente sobre métodos geoestadísticos rígidos y regresiones globales, la Fase 2 formuló 5 experimentos de refinamiento dirigidos a optimizar el estimador de sesgo (mediana), el confinamiento orográfico y la transición suave de lluvia:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_r2 = [
        Paragraph("ID Exp.", th_sm),
        Paragraph("Paso 1: Compute Bias Coeffs", th_sm),
        Paragraph("Paso 2: Apply Bias", th_sm),
        Paragraph("Paso 3: Merging Data (Fusión)", th_sm),
        Paragraph("Hipótesis Física y Climatológica Regional (Fase 2)", th_sm),
    ]
    rows_r2 = [
        [
            Paragraph("<b>EXP-R11</b><br/><font color='#065F46' size=6><b>TOP 1 FÍSICO</b></font>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• <b>mulBiasFunction: 'median' (Mediana robusta)</b><br/>• <b>addCoarseGrid: true (res 1.0°)</b><br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Ajuste con mediana robusta sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (1.5°)<br/>• RnoR: Activada (Logit GLM)<br/>• <b>addCoarseGrid: true (1.0°)</b>", td_sm),
            Paragraph("<b>TOP 1 FÍSICO (Ronda 2, GSS=0.547, KGE=0.447, ETS=0.361):</b> La mediana neutraliza tormentas aisladas y Shepard Modificado evita artefactos de 'ojos de buey' logrando la máxima destreza categórica.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R12</b><br/><font color='#065F46' size=6><b>TOP 3 FÍSICO</b></font>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• mulBiasFunction: 'median'<br/>• <b>Interp: IDW local (radio 0.9° ~100 km, nmin=3, nmax=8)</b>", td_sm),
            Paragraph("• Ajuste con aislamiento transcordillera<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala local</b> (3 pasadas: 1.0°, 0.67°, 0.33°)<br/>• <b>Interp: Shepard local (0.9°, nmin=3, nmax=8)</b><br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>TOP 3 FÍSICO (GSS=0.538, PBIAS=+0.22%, FAR=0.298):</b> En Centroamérica, acotar el radio a 0.9° evita cruzar la divisoria continental y logra el mejor balance volumétrico y menor FAR de la suite.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R13</b>", td_sm_bold),
            Paragraph("• Método: <b>Quantile Mapping Empírico (<code>qmecdf</code>)</b><br/>• Ajuste no-paramétrico cuantil a cuantil libre de distribución<br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Mapeo cuantil empírico sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (1.5°)<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Quantile Mapping No-Paramétrico (eCDF):</b> Supera la rigidez de las distribuciones teóricas (Gamma/Weibull) que colapsaron en Fase 1, modelando eventos ciclónicos extremos directamente a partir de la curva acumulada empírica observada.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R14</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• mulBiasFunction: 'median'<br/>• addCoarseGrid: true (1.0°)<br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Ajuste esférico sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Interp: Spheremap (Gran Círculo 1.5°)</b><br/>• RnoR: Activada (Logit GLM)<br/>• addCoarseGrid: true", td_sm),
            Paragraph("<b>Spheremap con Mediana y Malla Gruesa:</b> Acopla la métrica de distancia de gran círculo sobre la curvatura terrestre real con estimador robusto de mediana y contención gruesa en costas del Pacífico y Caribe.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R15</b><br/><font color='#065F46' size=6><b>TOP 2 FÍSICO</b></font>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• <b>mulBiasFunction: 'mean'</b><br/>• Interp: IDW (radio 1.2°, nmin=4, nmax=10)", td_sm),
            Paragraph("• Ajuste multiplicativo sobre grillas CHIRPS 1991–2020<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (radio 1.2°)<br/>• <b>RnoR: Activada con RnoRCutOff = 2 (Suave)</b>", td_sm),
            Paragraph("<b>TOP 2 FÍSICO — Transición Continua Suave (GSS=0.544, KGE=0.431, PBIAS=+1.02%):</b> Sustituye el corte binario rígido por transición suave (CutOff=2), logrando balance hídrico casi perfecto sin ojos de buey.", td_sm),
        ],
    ]
    t_table_r2 = Table([th_r2] + rows_r2, colWidths=[0.65 * inch, 1.65 * inch, 1.20 * inch, 1.80 * inch, 2.20 * inch])
    t_table_r2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("BACKGROUND", (0, 1), (-1, 1), WINNER_BG),
        ("BACKGROUND", (0, 5), (-1, 5), WINNER_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_r2)
    story.append(Spacer(1, 2))

    # Leaderboard Lluvia CHIRPS v2.0
    story.append(Paragraph("<b>Ranking Consolidado de Precipitación (CHIRPS v2.0) — Ronda 2 (15 Exp. CDT + Control EXP_R00 en Centroamérica)</b>", h2_style))
    th_lb_row = [
        Paragraph("#", th_lb),
        Paragraph("Experimento ID", th_lb),
        Paragraph("Método Merging y Configuración", th_lb),
        Paragraph("KGE", th_lb),
        Paragraph("r", th_lb),
        Paragraph("RMSE", th_lb),
        Paragraph("PBIAS", th_lb),
        Paragraph("POD", th_lb),
        Paragraph("FAR", th_lb),
        Paragraph("ETS", th_lb),
        Paragraph("HSS", th_lb),
        Paragraph("Skill", th_lb),
        Paragraph("Decisión Climatológica", th_lb),
    ]
    rows_lb_data = [
        ("1*", "EXP_R02_SBA_IDW_RnoR", "SBA IDW 3 pasadas + RnoR dura", "0.451", "0.520", "12.14", "-0.81%", "0.771", "0.328", "0.343", "0.500", "0.553", "DESCARTADO (Ojos de buey IDW)", False),
        ("2", "EXP_R11_Shepard_Median_Coarse", "Shepard Mediana + CoarseGrid (1.5°)", "0.447", "0.513", "12.53", "+2.52%", "0.756", "0.305", "0.361", "0.517", "0.547", "TOP 1 CLIMATOLÓGICO (Máx ETS/HSS, sin dianas)", True),
        ("3", "EXP_R15_Shepard_RnoR_Smooth", "Shepard Suave (RnoRCutOff=2, 1.2°)", "0.431", "0.504", "12.65", "+1.02%", "0.746", "0.306", "0.354", "0.510", "0.544", "TOP 2 CLIMATOLÓGICO (Balance hídrico)", True),
        ("4", "EXP_R12_Shepard_Local_Orn", "Shepard Confinado Local (rad 0.9°)", "0.421", "0.489", "13.00", "+0.22%", "0.716", "0.298", "0.346", "0.502", "0.538", "TOP 3 CLIMATOLÓGICO (Mín PBIAS y FAR)", True),
        ("5", "EXP_R08_Shepard_Complex_Relief", "Shepard Relieve Complejo (rad 1.5°)", "0.439", "0.502", "12.89", "+3.75%", "0.727", "0.309", "0.343", "0.498", "0.533", "Admisible (#4 Climatológico)", False),
        ("6", "EXP_R14_Spheremap_Median", "Spheremap Gran Círculo + Mediana", "0.426", "0.486", "13.36", "+3.96%", "0.721", "0.298", "0.349", "0.506", "0.525", "Admisible (#5 Climatológico)", False),
        ("7", "EXP_R09_Spheremap_Trans_Caribe", "Spheremap Gran Círculo Estándar", "0.421", "0.482", "13.56", "+4.89%", "0.701", "0.304", "0.334", "0.489", "0.515", "Admisible (#6 Climatológico)", False),
        ("8", "EXP_R04_SBA_OKR_BernoulliWeib", "QM Paramétrico Weibull + OKR Bloques", "0.396", "0.506", "12.04", "+4.90%", "0.783", "0.360", "0.298", "0.438", "0.505", "Alisado OKR / FAR alto", False),
        ("9*", "EXP_R01_SBA_IDW_Baseline", "IDW Plano Monocapa (Sin RnoR)", "0.415", "0.518", "12.22", "+9.01%", "0.797", "0.371", "0.304", "0.457", "0.499", "Control Línea Base 2D (Ojos de buey)", False),
        ("10", "EXP_R06_Barnes_Gauss_Coastal", "Barnes BSc Gaussiano Costero (NN-3D)", "0.391", "0.475", "13.94", "+9.76%", "0.702", "0.312", "0.325", "0.480", "0.482", "Admisible en costas (Alisado)", False),
        ("11", "EXP_R13_QM_Empirical_ECDF", "QM Empírico (qmecdf) + Shepard", "0.399", "0.493", "13.05", "+11.57%", "0.740", "0.334", "0.320", "0.472", "0.481", "Sesgo húmedo (>11%)", False),
        ("12", "EXP_R05_RK_Topography_BW", "Regression Kriging DEM+Slope (Weibull)", "0.389", "0.512", "12.00", "+10.81%", "0.782", "0.371", "0.292", "0.436", "0.479", "Descartado (Regresión DEM lineal)", False),
        ("13", "EXP_R10_RK_FullTopography_Asp", "RK Máxima Complejidad DEM+Aspect", "0.388", "0.511", "12.01", "+10.65%", "0.778", "0.374", "0.286", "0.430", "0.478", "Descartado (Regresión DEM lineal)", False),
        ("14", "EXP_R07_Cressman_Spherical", "Cressman 4 pasadas (1.0° a 0.25°)", "0.394", "0.468", "14.28", "+10.98%", "0.680", "0.308", "0.318", "0.472", "0.474", "Guía Oficial CDT (CSc)", False),
        ("15", "EXP_R03_SBA_OKR_BernoulliGamma", "QM Paramétrico Gamma + OKR Bloques", "0.353", "0.501", "12.24", "+12.68%", "0.786", "0.365", "0.292", "0.431", "0.456", "Descartado (Inflación Gamma)", False),
        ("Control", "EXP_R00_Raw_CHIRPS", "Control 0: Malla CHIRPS v2.0 Sin Corregir", "0.315", "0.382", "13.35", "-2.27%", "0.660", "0.362", "0.263", "0.407", "0.449", "Referencia Malla Original v2.0 (0.05°)", False),
    ]

    table_lb_rows = [th_lb_row]
    winner_row_indices = []
    for idx, (rk, eid, met, kge, r_val, rmse, pb, pod, far, ets, hss, sk, st, is_win) in enumerate(rows_lb_data, start=1):
        st_style = td_lb_winner if is_win else td_lb
        table_lb_rows.append([
            Paragraph(f"<b>{rk}</b>", td_lb_winner if is_win else td_lb_bold),
            Paragraph(eid, td_lb_winner if is_win else td_lb),
            Paragraph(met, td_lb),
            Paragraph(kge, td_lb_winner if is_win else td_lb),
            Paragraph(r_val, td_lb),
            Paragraph(rmse, td_lb),
            Paragraph(pb, td_lb),
            Paragraph(pod, td_lb),
            Paragraph(far, td_lb),
            Paragraph(ets, td_lb),
            Paragraph(hss, td_lb),
            Paragraph(sk, td_lb_winner if is_win else td_lb_bold),
            Paragraph(st, st_style),
        ])
        if is_win:
            winner_row_indices.append(idx)

    t_table_lb = Table(table_lb_rows, colWidths=[0.24 * inch, 1.36 * inch, 1.40 * inch, 0.38 * inch, 0.35 * inch, 0.40 * inch, 0.44 * inch, 0.36 * inch, 0.36 * inch, 0.36 * inch, 0.36 * inch, 0.39 * inch, 1.10 * inch])
    style_lb_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]
    for w_idx in winner_row_indices:
        style_lb_cmds.append(("BACKGROUND", (0, w_idx), (-1, w_idx), colors.HexColor("#D1FAE5")))
    t_table_lb.setStyle(TableStyle(style_lb_cmds))
    story.append(t_table_lb)
    story.append(Spacer(1, 2))

    # DISCUSIÓN DE RESULTADOS DE PRECIPITACIÓN CHIRPS v2.0
    story.append(Paragraph("5.3. Discusión Climatológica y Estadística de Precipitación con CHIRPS v2.0", h2_style))
    story.append(Paragraph(
        "<b>1. La Paradoja de la Validación Cruzada y el Descarte de EXP_R02 por 'Ojos de Buey' (Bull's-Eyes):</b> En redes de estaciones con muestreo irregular y agrupado en valles (<i>clustered networks</i>), las métricas puntuales en estaciones <i>holdout</i> no detectan los artefactos que el interpolador introduce en el espacio inter-estación (Daly, 2006; Hofstra et al., 2008). Aunque <code>EXP_R02_SBA_IDW_RnoR</code> encabeza marginalmente el GSS bruto en la Ronda 2 (0.553 vs 0.547 de R11 y 0.544 de R15, con una diferencia en KGE de apenas +0.003, estadísticamente indistinguible), su interpolación <b>IDW isotrópica</b> (<i>w<sub>i</sub> = d<sub>i</sub><sup>-2</sup></i>) impone derivada nula sobre cada estación (&nabla;<i>Z</i>(<b>x</b><sub>i</sub>) = 0) y carece de desagrupamiento direccional (<i>declustering</i>), generando <b>anillos concéntricos de 'ojo de buey'</b> alrededor de los pluviómetros (Shepard, 1968; Willmott et al., 1985). Estadísticamente, estos halos radiales de lluvia se reflejan en un +2.3% más de Falsas Alarmas (<b>FAR = 0.328</b>) y menor habilidad categórica (ETS = 0.343).<br/>"
        "<b>2. Selección del Top 3 en CHIRPS v2.0 con Shepard Modificado (EXP_R11, EXP_R15, EXP_R12):</b> Al introducir el término de apantallamiento angular <i>s<sub>i</sub> = &Sigma; d<sub>j</sub><sup>-p</sup>(1 - cos &theta;<sub>ij</sub>)</i> y derivadas direccionales de Taylor, la familia Shepard suprime los ojos de buey y domina tanto en consistencia climatológica como en desempeño estadístico frente a la malla sin corregir <code>EXP_R00</code> (KGE=0.315): "
        "<b>(a) Top 1 (EXP_R11, GSS=0.547, KGE=0.447 [+41.9% vs R00]):</b> La mediana robusta y la malla gruesa costera logran la <b>máxima destreza de detección categórica de toda la suite v2.0 (ETS = 0.361, HSS = 0.517, FAR = 0.305)</b>; "
        "<b>(b) Top 2 (EXP_R15, GSS=0.544, KGE=0.431):</b> La transición continua suave (<code>RnoRCutOff=2</code> entre 0.1 y 1.0 mm) preserva lluvias ligeras reales con un balance volumétrico casi perfecto (<b>PBIAS = +1.02%</b>, ETS = 0.354); "
        "<b>(c) Top 3 (EXP_R12, GSS=0.538, KGE=0.421):</b> El confinamiento radial a 0.9° (~100 km) evita el trasvase de humedad Caribe &harr; Pacífico a través de la divisoria continental, logrando el <b>menor sesgo volumétrico (PBIAS = +0.22%) y menor tasa de falsas alarmas (FAR = 0.298)</b>.<br/>"
        "<b>3. Comparación frente a la Guía Oficial CDT (EXP_R07) y Regression Kriging (EXP_R05, EXP_R10):</b> El esquema Cressman de la guía CDT (<code>EXP_R07</code>) cae al puesto #14 (GSS=0.474, RMSE=14.28 mm, PBIAS=+10.98%) porque su radio final de 0.25° genera manchas circulares aisladas. Asimismo, los modelos <code>RK</code> con regresión lineal diaria contra el DEM (<code>EXP_R05</code>, <code>EXP_R10</code>) fracasan (PBIAS &gt; +10.6%, FAR &gt; 37%) porque en el trópico el máximo pluviométrico ocurre a media ladera (800–1,800 msnm) y disminuye hacia las cumbres altas (Hastenrath, 1967).",
        body_style,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 5: SUITE A-v3 - PRECIPITACIÓN CON CHIRPS v3.0 Y COMPARATIVA v2 vs v3
    # =========================================================================
    story.append(Paragraph("5.4. Suite A-v3: Evaluación de Precipitación con CHIRPS v3.0 y Comparativa Directa CHIRPS v2.0 vs. v3.0", h1_style))
    story.append(Paragraph(
        "Con el propósito de cuantificar el impacto de la nueva generación satelital <b>CHIRPS v3.0</b> frente a <b>CHIRPS v2.0</b> bajo condiciones experimentales idénticas (mismas 237 estaciones de entrenamiento y 29 estaciones <i>holdout</i> ciegas en Centroamérica, 1991–2020), se ejecutó la batería completa de 16 configuraciones sobre CHIRPS v3.0 (<code>EXP_R00_Raw_CHIRPS_v3</code> y <code>EXP_R01_v3</code> a <code>EXP_R15_v3</code>):",
        body_style,
    ))
    story.append(Spacer(1, 2))

    story.append(Paragraph("<b>Ranking Consolidado de Precipitación (CHIRPS v3.0) — 15 Exp. CDT + Control EXP_R00_v3 en Centroamérica</b>", h2_style))
    rows_lb_v3_data = [
        ("1", "EXP_R08_Shepard_Complex_Relief_v3", "Shepard Relieve Complejo (rad 1.5°)", "0.497", "0.538", "11.83", "-0.28%", "0.779", "0.307", "0.368", "0.527", "0.581", "TOP 1 CLIMATOLÓGICO Y #1 GSS (Balance -0.28%)", True),
        ("2*", "EXP_R02_SBA_IDW_RnoR_v3", "SBA IDW 3 pasadas + RnoR dura", "0.508", "0.573", "10.87", "-4.53%", "0.826", "0.325", "0.371", "0.531", "0.577", "DESCARTADO (Ojos de buey IDW + Sesgo -4.5%)", False),
        ("3", "EXP_R11_Shepard_Median_Coarse_v3", "Shepard Mediana + CoarseGrid (1.5°)", "0.473", "0.534", "11.89", "-0.18%", "0.786", "0.301", "0.378", "0.537", "0.574", "TOP 2 CLIMATOLÓGICO (#1 ETS=0.378, PBIAS=-0.18%)", True),
        ("4", "EXP_R09_Spheremap_Trans_Caribe_v3", "Spheremap Gran Círculo Estándar", "0.476", "0.514", "12.66", "+1.82%", "0.748", "0.302", "0.357", "0.516", "0.559", "TOP 3 CLIMATOLÓGICO (Geodésica esférica sin dianas)", True),
        ("5*", "EXP_R01_SBA_IDW_Baseline_v3", "IDW Plano Monocapa (Sin RnoR)", "0.475", "0.572", "10.87", "+3.95%", "0.874", "0.379", "0.319", "0.475", "0.557", "Control Línea Base 2D (Ojos de buey + FAR=0.379)", False),
        ("6", "EXP_R06_Barnes_Gauss_Coastal_v3", "Barnes BSc Gaussiano Costero (NN-3D)", "0.473", "0.513", "12.51", "+1.97%", "0.745", "0.309", "0.348", "0.507", "0.556", "Admisible (#4 Climatológico, +0.082 KGE vs v2)", False),
        ("7", "EXP_R14_Spheremap_Median_v3", "Spheremap Gran Círculo + Mediana", "0.449", "0.501", "12.80", "+0.85%", "0.747", "0.292", "0.367", "0.526", "0.552", "Admisible (#5 Climatológico, FAR=0.292)", False),
        ("8", "EXP_R13_QM_Empirical_ECDF_v3", "QM Empírico (qmecdf) + Shepard", "0.446", "0.529", "12.24", "+6.18%", "0.773", "0.320", "0.347", "0.504", "0.533", "Admisible con sesgo húmedo moderado (+6.2%)", False),
        ("9", "EXP_R04_SBA_OKR_BernoulliWeib_v3", "QM Paramétrico Weibull + OKR Bloques", "0.434", "0.524", "11.86", "+3.26%", "0.765", "0.360", "0.300", "0.442", "0.530", "Alisado OKR / FAR alto (0.360)", False),
        ("10", "EXP_R15_Shepard_RnoR_Smooth_v3", "Shepard Suave (RnoRCutOff=2, 1.2°)", "0.436", "0.522", "12.01", "-7.00%", "0.762", "0.294", "0.369", "0.526", "0.529", "Truncamiento seco en v3 (PBIAS=-7.00%)", False),
        ("11", "EXP_R07_Cressman_Spherical_v3", "Cressman 4 pasadas (1.0° a 0.25°)", "0.447", "0.491", "13.50", "+7.40%", "0.725", "0.311", "0.334", "0.492", "0.516", "Guía Oficial CDT (CSc, radios circulares)", False),
        ("12", "EXP_R12_Shepard_Local_Orn_v3", "Shepard Confinado Local (rad 0.9°)", "0.417", "0.507", "12.42", "-7.55%", "0.733", "0.284", "0.363", "0.519", "0.515", "Truncamiento seco en v3 (PBIAS=-7.55%)", False),
        ("13", "EXP_R05_RK_Topography_BW_v3", "Regression Kriging DEM+Slope (Weibull)", "0.437", "0.527", "11.73", "+8.03%", "0.774", "0.370", "0.294", "0.439", "0.511", "Descartado (Regresión DEM lineal + FAR 0.370)", False),
        ("14", "EXP_R10_RK_FullTopography_Asp_v3", "RK Máxima Complejidad DEM+Aspect", "0.436", "0.528", "11.71", "+8.15%", "0.771", "0.373", "0.289", "0.434", "0.510", "Descartado (Regresión DEM lineal + FAR 0.373)", False),
        ("15", "EXP_R03_SBA_OKR_BernoulliGamma_v3", "QM Paramétrico Gamma + OKR Bloques", "0.405", "0.529", "11.75", "+11.53%", "0.771", "0.367", "0.291", "0.431", "0.486", "Descartado (Inflación Gamma +11.5%)", False),
        ("Control", "EXP_R00_Raw_CHIRPS_v3", "Control 0: Malla CHIRPS v3.0 Sin Corregir", "0.349", "0.465", "11.82", "+3.94%", "0.910", "0.428", "0.261", "0.407", "0.475", "Referencia Malla Original v3.0 (0.05°)", False),
    ]

    table_lb_v3_rows = [th_lb_row]
    win_v3_indices = []
    for idx, (rk, eid, met, kge, r_val, rmse, pb, pod, far, ets, hss, sk, st, is_win) in enumerate(rows_lb_v3_data, start=1):
        st_style = td_lb_winner if is_win else td_lb
        table_lb_v3_rows.append([
            Paragraph(f"<b>{rk}</b>", td_lb_winner if is_win else td_lb_bold),
            Paragraph(eid, td_lb_winner if is_win else td_lb),
            Paragraph(met, td_lb),
            Paragraph(kge, td_lb_winner if is_win else td_lb),
            Paragraph(r_val, td_lb),
            Paragraph(rmse, td_lb),
            Paragraph(pb, td_lb),
            Paragraph(pod, td_lb),
            Paragraph(far, td_lb),
            Paragraph(ets, td_lb),
            Paragraph(hss, td_lb),
            Paragraph(sk, td_lb_winner if is_win else td_lb_bold),
            Paragraph(st, st_style),
        ])
        if is_win:
            win_v3_indices.append(idx)

    t_table_lb_v3 = Table(table_lb_v3_rows, colWidths=[0.24 * inch, 1.36 * inch, 1.40 * inch, 0.38 * inch, 0.35 * inch, 0.40 * inch, 0.44 * inch, 0.36 * inch, 0.36 * inch, 0.36 * inch, 0.36 * inch, 0.39 * inch, 1.10 * inch])
    style_lb_v3_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]
    for w_idx in win_v3_indices:
        style_lb_v3_cmds.append(("BACKGROUND", (0, w_idx), (-1, w_idx), colors.HexColor("#D1FAE5")))
    t_table_lb_v3.setStyle(TableStyle(style_lb_v3_cmds))
    story.append(t_table_lb_v3)
    story.append(Spacer(1, 3))

    story.append(Paragraph("<b>Comparativa Pareada Directa CHIRPS v2.0 vs. CHIRPS v3.0 (Resumen de Controles y Familias Principales)</b>", h2_style))
    th_v2v3 = [
        Paragraph("Configuración Base", th_lb),
        Paragraph("GSS v2.0", th_lb),
        Paragraph("GSS v3.0", th_lb),
        Paragraph("&Delta;GSS", th_lb),
        Paragraph("KGE v2.0", th_lb),
        Paragraph("KGE v3.0", th_lb),
        Paragraph("&Delta;KGE", th_lb),
        Paragraph("RMSE v2", th_lb),
        Paragraph("RMSE v3", th_lb),
        Paragraph("&Delta;RMSE", th_lb),
        Paragraph("PBIAS v2", th_lb),
        Paragraph("PBIAS v3", th_lb),
        Paragraph("ETS v2 / v3", th_lb),
        Paragraph("Versión Superior", th_lb),
    ]
    rows_v2v3_data = [
        ("EXP_R00_Raw_CHIRPS (Crudo)", "0.449", "0.475", "+0.026", "0.315", "0.349", "+0.034", "13.35", "11.82", "-1.53", "-2.27%", "+3.94%", "0.263 / 0.261", "CHIRPS v3.0 (+10.8% KGE)"),
        ("EXP_R08_Shepard_Complex_Relief", "0.533", "0.581", "+0.048", "0.439", "0.497", "+0.058", "12.89", "11.83", "-1.06", "+3.75%", "-0.28%", "0.343 / 0.368", "CHIRPS v3.0 (Top 1 v3)"),
        ("EXP_R11_Shepard_Median_Coarse", "0.547", "0.574", "+0.027", "0.447", "0.473", "+0.026", "12.53", "11.89", "-0.63", "+2.52%", "-0.18%", "0.361 / 0.378", "CHIRPS v3.0 (#1 ETS=0.378)"),
        ("EXP_R09_Spheremap_Trans_Caribe", "0.515", "0.559", "+0.044", "0.421", "0.476", "+0.055", "13.56", "12.66", "-0.90", "+4.89%", "+1.82%", "0.334 / 0.357", "CHIRPS v3.0 (Top 3 v3)"),
        ("EXP_R06_Barnes_Gauss_Coastal", "0.482", "0.556", "+0.074", "0.391", "0.473", "+0.082", "13.94", "12.51", "-1.43", "+9.76%", "+1.97%", "0.325 / 0.348", "CHIRPS v3.0 (Máx salto +0.082)"),
        ("EXP_R14_Spheremap_Median", "0.525", "0.552", "+0.028", "0.426", "0.449", "+0.023", "13.36", "12.80", "-0.55", "+3.96%", "+0.85%", "0.349 / 0.367", "CHIRPS v3.0"),
        ("EXP_R15_Shepard_RnoR_Smooth", "0.544", "0.529", "-0.015", "0.431", "0.436", "+0.004", "12.65", "12.01", "-0.64", "+1.02%", "-7.00%", "0.354 / 0.369", "v3 en KGE/ETS; v2 en PBIAS"),
        ("EXP_R12_Shepard_Local_Orn", "0.538", "0.515", "-0.023", "0.421", "0.417", "-0.004", "13.00", "12.42", "-0.59", "+0.22%", "-7.55%", "0.346 / 0.363", "CHIRPS v2.0 (Sin sesgo seco)"),
    ]
    t_v2v3_rows = [th_v2v3]
    for r_item in rows_v2v3_data:
        t_v2v3_rows.append([Paragraph(f"<b>{r_item[0]}</b>", td_lb_bold)] + [Paragraph(c, td_lb) for c in r_item[1:-1]] + [Paragraph(f"<b>{r_item[-1]}</b>", td_lb_winner)])
    t_v2v3 = Table(t_v2v3_rows, colWidths=[1.48 * inch, 0.40 * inch, 0.40 * inch, 0.40 * inch, 0.40 * inch, 0.40 * inch, 0.40 * inch, 0.42 * inch, 0.42 * inch, 0.42 * inch, 0.44 * inch, 0.44 * inch, 0.56 * inch, 0.92 * inch])
    t_v2v3.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    story.append(t_v2v3)
    story.append(Spacer(1, 2))

    story.append(Paragraph("5.5. Discusión Climatológica: Por Qué CHIRPS v3.0 Supera a v2.0 y Selección del Top 3 en CHIRPS v3.0", h2_style))
    story.append(Paragraph(
        "<b>1. Estructura de la Señal Nativa en CHIRPS v3.0 (Mayor Sincronía Temporal + Efecto Llovizna Corregible):</b> La evaluación del producto crudo <code>EXP_R00_Raw_CHIRPS_v3</code> revela que CHIRPS v3.0 posee una correlación temporal diaria sustancialmente más alta que v2.0 (<b>r = 0.465 vs 0.382 [+21.7%]</b>) y un error cuadrático diario mucho menor (<b>RMSE = 11.82 vs 13.35 mm/día [&minus;1.53 mm]</b>), elevando su KGE base de 0.315 a <b>0.349</b>. No obstante, el producto crudo v3.0 detecta el 91.0% de los días lluviosos (POD = 0.910) a expensas de una mayor frecuencia de llovizna satelital en días secos (<b>FAR = 0.428 vs 0.362 en v2.0</b>). Al aplicar la máscara logística <code>RnoR</code> de CDT acoplada a interpoladores direccionales libres de ojos de buey, CDT depura esa llovizna espuria (reduciendo el FAR de 0.428 a <b>0.301–0.307</b>) y libera toda la ganancia de correlación y amplitud de CHIRPS v3.0, haciendo que <b>15 de los 16 experimentos superen a su contraparte v2.0</b>.<br/>"
        "<b>2. Convergencia Estadística y Climatológica en el Top 3 de CHIRPS v3.0 (EXP_R08_v3, EXP_R11_v3, EXP_R09_v3):</b> Una vez descartados <code>EXP_R02_v3</code> y <code>EXP_R01_v3</code> por los artefactos concéntricos de ojo de buey del interpolador IDW (además del sesgo seco de &minus;4.53% en R02_v3), el podio de CHIRPS v3.0 muestra una convergencia notable: "
        "<b>(a) Top 1 (EXP_R08_Shepard_Complex_Relief_v3, GSS=0.581 [#1 absoluto], KGE=0.497, KGE Med.=0.518):</b> Supera incluso al IDW en puntuación global GSS (0.581 vs 0.577), reduce el RMSE a <b>11.83 mm/día</b>, cierra el balance hídrico con error casi nulo (<b>PBIAS = &minus;0.28%</b>) y elimina los ojos de buey mediante apantallamiento angular de Shepard; "
        "<b>(b) Top 2 (EXP_R11_Shepard_Median_Coarse_v3, GSS=0.574, KGE=0.473):</b> Alcanza la <b>máxima habilidad categórica de las 32 corridas de precipitación (ETS = 0.378, HSS = 0.537, FAR = 0.301)</b> y el mejor cierre volumétrico (<b>PBIAS = &minus;0.18%</b>), confirmando la robustez transversal de <code>EXP_R11</code> (Top 1 en v2.0 y Top 2 en v3.0); "
        "<b>(c) Top 3 (EXP_R09_Spheremap_Trans_Caribe_v3, GSS=0.559, KGE=0.476, KGE Med.=0.493, PBIAS=+1.82%, ETS=0.357):</b> Extiende el apantallamiento direccional de Shepard sobre trigonometría esférica de gran círculo libre de ojos de buey (seguido muy de cerca por el filtro gaussiano continuo de Barnes <code>EXP_R06_v3</code> con GSS=0.556 y KGE=0.473).<br/>"
        "<b>3. Por qué EXP_R15_v3 y EXP_R12_v3 salen del Top 3 en CHIRPS v3.0:</b> Las parametrizaciones de Fase 2 con corte agresivo de llovizna (<code>RnoRCutOff=2</code> en R15) o radio confinado a 0.9° (R12) fueron calibradas para el sesgo húmedo de CHIRPS v2.0; al aplicarse sobre la distribución más repartida de CHIRPS v3.0, sobre-recortan lluvia real e inducen un déficit volumétrico seco de <b>PBIAS = &minus;7.00% y &minus;7.55%</b>, mientras que los esquemas con radio sinóptico de 1.5° y umbral estándar (<code>R08_v3</code>, <code>R11_v3</code>, <code>R09_v3</code>) conservan el volumen dentro de &plusmn;1.8%.",
        body_style,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 5: SUITE B - TEMPERATURA MÁXIMA FASE 1 (EXP-TX00 A TX08)
    # =========================================================================
    story.append(Paragraph("6.1. Suite B: Temperatura Máxima Diurna — Control 00 (Malla Sin Corregir) y Fase 1 (EXP-TX01 a EXP-TX08)", h1_style))
    story.append(Paragraph(
        "Batería experimental estructurada según el Control de Referencia Satelital Crudo (<code>EXP-TX00</code>) y los 5 pasos de CDT: desescalado topográfico, ajuste de sesgo diurno y fusión con radiación solar e insolación en Centroamérica:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_tx = [
        Paragraph("ID Exp.", th_xs),
        Paragraph("Pasos 1-2: Desescalado", th_xs),
        Paragraph("Paso 3: Compute Bias", th_xs),
        Paragraph("Paso 4: Apply Bias", th_xs),
        Paragraph("Paso 5: Merging Data", th_xs),
        Paragraph("Hipótesis Física Diurna (Tmax)", th_xs),
    ]
    rows_tx = [
        [
            Paragraph("<b>EXP-TX00</b><br/><font color='#1E40AF' size=5.5><b>[Control 00]</b></font>", td_xs_bold),
            Paragraph("<b>No aplica</b> (Sin desescalado topográfico con DEM).", td_xs),
            Paragraph("• <b>No aplica</b> (Sin cálculo de sesgo en CDT)", td_xs),
            Paragraph("• <b>No aplica</b> (Malla CHIRTS-ERA5 Tmax nativa a 0.05° sin corregir)", td_xs),
            Paragraph("• <b>No aplica</b> (Extracción directa <i>point-to-pixel</i> vía <code>evaluate_raw_baseline.py</code>)", td_xs),
            Paragraph("<b>Estadísticos de Referencia Base Diurna (Malla Sin Corregir):</b> Evalúa el producto CHIRTS-ERA5 Tmax original sin DEM ni estaciones sobre las 29 estaciones <i>holdout</i> (GSS=0.619, KGE=0.559, RMSE=2.18 °C, PBIAS=+1.67%).", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX01</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Coefs neutros.<br/><b>[P2]</b> Bilineal a 0.05° sin DEM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°, nmin=4, nmax=12)", td_xs),
            Paragraph("• Ajuste multiplicativo sobre grillas desescaladas.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA monocapa</b> (1 pasada a 1.0°)<br/>• Interp: IDW (3.5°)<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Control Nulo Térmico Diurno (Línea Base):</b> Cuantifica el error sistemático al ignorar el relieve y la insolación solar diurna.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX02</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión estación–DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM 90m (0.05°).", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Normal (norm)</b><br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Mapeo cuantil gaussiano.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariable: DEM</b><br/>• Residuos: OKR", td_xs),
            Paragraph("<b>Gradiente Adiabático Diurno:</b> Modela enfriamiento por ascenso adiabático (&part;<i>T</i>/&part;<i>z</i> &approx; -6.5 °C/km) en la Sierra Madre y Talamanca.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX03</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión DEM + Pendiente.<br/><b>[P2]</b> IDW local sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Skew-Normal (snorm)</b><br/>• Interp: OKR por bloques (3.5°)", td_xs),
            Paragraph("• Mapeo cuantil asimétrico.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pend + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Asimetría por Laderas y Frentes Fríos:</b> Captura asimetría térmica por inclinación del terreno y descensos térmicos transitorios por <i>Nortes</i>.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX04</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Desescalado orográfico 3D.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>NN-3D con DEM (&Delta;<i>z</i>)</b>", td_xs),
            Paragraph("• Ajuste con control altimétrico vertical.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pend + Aspect</b><br/>• Residuos: OKR", td_xs),
            Paragraph("<b>Insolación Diferencial según Orientación:</b> Laderas este reciben calentamiento matutino; laderas oeste acumulan el máximo vespertino.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX05</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión mensual altimétrica.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Gumbel Máximos</b><br/>• Interp: OKR por bloques", td_xs),
            Paragraph("• Mapeo cuantil para extremos (&gt;P95).<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Olas de Calor en Depresiones Áridas:</b> Ajusta picos extremos (&gt;38 °C a 40 °C) en el Golfo de Fonseca, Valle de Motagua y planicies secas.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX06</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión regional con DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Ajuste proporcional estándar.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Barnes (BSc)</b> (3 pasadas)<br/>• Residuos: Filtro gaussiano continuo<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Llanuras y Brisas Costeras Diurnas:</b> Transición espacial continua sin saltos abruptos a lo largo de llanuras litorales del Pacífico y Caribe.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX07</b><br/><font color='#1E40AF'><b>[Guía Oficial CDT]</b></font>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión altimétrica con DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbmon</code> (sesgo mensual fijo)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Ajuste por mes climatológico.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Cressman (CSc)</b> (4 pasadas: 1.0°, 0.75°, 0.5°, 0.25°)<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Valles Intermontanos Confinados:</b> Radios decrecientes para evitar que estaciones cálidas de valles profundos contaminen laderas altas vecinas.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX08</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Multivariado DEM + Slope + Aspect.<br/><b>[P2]</b> Proyección topográfica completa.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: Skew-Normal<br/>• Interp: OKR por bloques", td_xs),
            Paragraph("• Corrección distribucional asimétrica.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Slope + Aspect + Coords</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Máxima Complejidad Diurna:</b> Acoplamiento determinístico completo de topografía, insolación solar y modelación asimétrica de residuales.", td_xs),
        ],
    ]
    t_table_tx = Table([th_tx] + rows_tx, colWidths=[0.60 * inch, 1.35 * inch, 1.30 * inch, 1.05 * inch, 1.35 * inch, 1.85 * inch])
    t_table_tx.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tx)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 6: SUITE B - TMAX FASE 2, LEADERBOARD Y DISCUSIÓN
    # =========================================================================
    story.append(Paragraph("6.2. Suite B: Tmax — Fase 2 (Optimización Dirigida) y Leaderboard Consolidado (12 Experimentos)", h1_style))
    story.append(Paragraph(
        "La Fase 2 de Temperatura Máxima en Centroamérica formuló 4 configuraciones avanzadas para acoplar la proyección orográfica real del DEM con el amortiguamiento espectral continuo de Barnes y la evaluación no paramétrica de cuantiles:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    rows_tx2 = [
        [
            Paragraph("<b>EXP-TX09</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>NN-3D con DEM (&Delta;<i>z</i>)</b> (3.5°)", td_xs),
            Paragraph("• Ajuste con control altimétrico vertical.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.67°, 0.33°)<br/>• Interp: Shepard Modificado", td_xs),
            Paragraph("<b>Shepard Térmico con Aislamiento NN-3D:</b> Análogo de EXP-R15 en temperatura, aplicando derivadas locales direccionales en residuales térmicos.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX10</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Quantile Mapping Empírico (<code>qmecdf</code>)</b><br/>• Interp: NN-3D (&Delta;<i>z</i>, 3.5°)", td_xs),
            Paragraph("• Mapeo cuantil no paramétrico celda a celda.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Pendiente</b><br/>• Interp: IDW (2.0°)", td_xs),
            Paragraph("<b>QM Empírico Celda a Celda:</b> Modela olas de calor directamente sobre la curva acumulada empírica observada sin imponer distribuciones teóricas rígidas.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX11</b><br/><font color='#065F46' size=6><b>GANADOR</b></font>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°, nmin=4, nmax=12)", td_xs),
            Paragraph("• Ajuste proporcional sobre grillas desescaladas.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Lat + Lon</b><br/>• <b>Residuos: Barnes Gaussiano Continuo (2.0°)</b>", td_xs),
            Paragraph("<b>MODELO GANADOR — Híbrido Determinista-Gaussiano:</b> Descompone el campo diurno en tendencia orográfica con DEM y coordenadas, filtrando los residuos con Barnes para producir isotermas suaves sin saltos.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TX12</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• NN-3D (&Delta;z, 3.5°)", td_xs),
            Paragraph("• Ajuste proporcional con control altimétrico.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA multiescala local</b> (1.0°, 0.50°, 0.25°)<br/>• Interp: IDW local (1.5°)", td_xs),
            Paragraph("<b>SBA IDW Local con Control Altimétrico:</b> Refina la línea base reduciendo radios de búsqueda e introduciendo control vertical NN-3D.", td_xs),
        ],
    ]
    t_table_tx2 = Table([th_tx] + rows_tx2, colWidths=[0.60 * inch, 1.35 * inch, 1.30 * inch, 1.05 * inch, 1.35 * inch, 1.85 * inch])
    t_table_tx2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("BACKGROUND", (0, 3), (-1, 3), WINNER_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tx2)
    story.append(Spacer(1, 2))

    story.append(Paragraph("<b>Ranking Consolidado de Temperatura Máxima — Ronda 2 (12 Exp. CDT + Control EXP_TX00 en Centroamérica)</b>", h2_style))
    th_lb_t_row = [
        Paragraph("#", th_lb),
        Paragraph("Experimento ID", th_lb),
        Paragraph("Método Merging y Configuración", th_lb),
        Paragraph("GSS", th_lb),
        Paragraph("KGE", th_lb),
        Paragraph("r", th_lb),
        Paragraph("RMSE (°C)", th_lb),
        Paragraph("MAE (°C)", th_lb),
        Paragraph("PBIAS", th_lb),
        Paragraph("Estado / Justificación Operativa", th_lb),
    ]
    rows_lb_tx_data = [
        ("1*", "EXP_TX01_SBA_IDW_Baseline", "SBA IDW Plano sin DEM", "0.712", "0.682", "0.788", "1.90", "1.58", "+1.32%", "DESCARTADO (Viola gradiente vertical ∂T/∂z en montañas)", False),
        ("2", "EXP_TX11_RK_Barnes_Hybrid", "RK (DEM+Coords) + Barnes Residuos", "0.693", "0.690", "0.743", "2.09", "1.72", "+1.35%", "TOP 1 FÍSICO (Máx KGE=0.690, Relieve real + filtro Barnes)", True),
        ("3", "EXP_TX10_QM_Empirical_ECDF", "QM Empírico (ECDF) + RK DEM/Slope", "0.682", "0.665", "0.742", "2.07", "1.71", "+1.67%", "TOP 2 FÍSICO (Menor RMSE físico=2.07°C, olas de calor)", True),
        ("4", "EXP_TX06_Barnes_Gauss_Coastal", "Barnes BSc Gaussiano Continuo", "0.682", "0.677", "0.737", "2.18", "1.81", "+0.95%", "Admisible en costas (Sin RK en Paso 5)", False),
        ("5", "EXP_TX04_RK_FullTopography_NN3D", "RK DEM + Pendiente + Aspect + NN-3D", "0.675", "0.651", "0.740", "2.08", "1.72", "+1.97%", "TOP 3 FÍSICO (Insolación diferencial de ladera)", True),
        ("6", "EXP_TX07_Cressman_Intermontane", "Cressman 4 pasadas (Guía Oficial CDT)", "0.655", "0.643", "0.714", "2.33", "1.93", "+0.72%", "Admisible (Guía Oficial CDT)", False),
        ("Control", "EXP_TX00_Raw_CHIRTS", "Control 0: Malla CHIRTS Tmax Sin Corregir", "0.619", "0.559", "0.692", "2.18", "1.79", "+1.67%", "Referencia Malla Original (0.05° Sin DEM)", False),
        ("8", "EXP_TX09_SBA_Shepard_NN3D", "SBA Shepard Modificado + NN-3D", "0.614", "0.626", "0.715", "2.91", "2.51", "+2.78%", "SBA sin tendencia RK (RMSE=2.91°C)", False),
        ("9", "EXP_TX12_SBA_IDW_Local_Relief", "SBA IDW Local Multiescala + NN-3D", "0.588", "0.588", "0.682", "2.97", "2.55", "+2.01%", "SBA + IDW sin RK (RMSE=2.97°C)", False),
        ("10", "EXP_TX02_RK_DEM_Normal", "RK Solo DEM + QM Normal Gaussiano", "0.521", "0.424", "0.685", "3.02", "2.58", "-1.96%", "Inestable (Rigidez gaussiana + OKR diario)", False),
        ("11", "EXP_TX05_RK_Gumbel_Heatwaves", "RK DEM + QM Gumbel Extremos", "0.508", "0.394", "0.676", "3.02", "2.51", "-1.58%", "Inestable (Colapso por colas Gumbel + OKR)", False),
        ("12", "EXP_TX03_RK_Topography_SkewNormal", "RK DEM + Pendiente + Skew-Normal", "0.498", "0.378", "0.672", "3.06", "2.55", "-1.63%", "Inestable (Distribución Skew-Normal + OKR)", False),
        ("13", "EXP_TX08_RK_FullTopography_Aspect", "RK Acoplamiento Total + Skew-Normal", "0.497", "0.377", "0.672", "3.06", "2.55", "-1.69%", "Inestable (Sobreparametrización en residuales)", False),
    ]

    table_lb_tx = [th_lb_t_row]
    win_tx_idx = None
    for idx, (rk, eid, met, gss, kge, r_val, rmse, mae, pb, st, is_win) in enumerate(rows_lb_tx_data, start=1):
        st_style = td_lb_winner if is_win else td_lb
        table_lb_tx.append([
            Paragraph(f"<b>{rk}</b>", td_lb_winner if is_win else td_lb_bold),
            Paragraph(eid, td_lb_winner if is_win else td_lb),
            Paragraph(met, td_lb),
            Paragraph(gss, td_lb_winner if is_win else td_lb),
            Paragraph(kge, td_lb_winner if is_win else td_lb),
            Paragraph(r_val, td_lb),
            Paragraph(rmse, td_lb),
            Paragraph(mae, td_lb),
            Paragraph(pb, td_lb),
            Paragraph(st, st_style),
        ])
        if is_win:
            win_tx_idx = idx

    t_lb_tx = Table(table_lb_tx, colWidths=[0.24 * inch, 1.40 * inch, 1.50 * inch, 0.40 * inch, 0.40 * inch, 0.38 * inch, 0.46 * inch, 0.46 * inch, 0.42 * inch, 1.84 * inch])
    style_lb_tx_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]
    if win_tx_idx:
        style_lb_tx_cmds.append(("BACKGROUND", (0, win_tx_idx), (-1, win_tx_idx), colors.HexColor("#D1FAE5")))
    t_lb_tx.setStyle(TableStyle(style_lb_tx_cmds))
    story.append(t_lb_tx)
    story.append(Spacer(1, 2))

    # DISCUSIÓN DE RESULTADOS DE TEMPERATURA MÁXIMA
    story.append(Paragraph("6.3. Discusión Climatológica y Estadística de Temperatura Máxima en Centroamérica", h2_style))
    story.append(Paragraph(
        "<b>1. Convección Diurna y Rechazo Climatológico de la Línea Base 2D sin DEM (EXP_TX01):</b> Durante las horas de máxima insolación solar, la mezcla turbulenta en la capa límite planetaria acopla estrechamente la temperatura máxima con la altitud según el gradiente adiabático (&Gamma; = &minus;&part;<i>T</i>/&part;<i>z</i> &approx; &minus;6.5 °C/km; Daly et al., 2008). En <code>EXP_TX01_SBA_IDW_Baseline</code>, el Paso 5 interpola los residuales en un plano 2D sin DEM (<code>use.dem=FALSE</code>) mediante IDW. Debido al sesgo hipso-espacial de la red (más del 85% de las estaciones se ubican en valles agrícolas y costas &lt;1,500 msnm), <code>EXP_TX01</code> obtiene un RMSE bajo en los valles (1.90 °C), pero propaga horizontalmente el calor de los valles (28–32 °C) hacia las cumbres montañosas desprovistas de estaciones (Cordillera de Talamanca a 3,820 m, Cuchumatanes &gt;3,500 m), destruyendo el gradiente vertical y formando ojos de buey térmicos.<br/>"
        "<b>2. Selección del Top 3 de Temperatura Máxima (EXP_TX11, EXP_TX10, EXP_TX04):</b> Al exigir el forzamiento del DEM en <i>Regression Kriging</i>, el podio seleccionado une coherencia termodinámica y excelencia estadística frente al control sin corregir <code>EXP_TX00</code> (KGE=0.559): "
        "<b>(a) Top 1 (EXP_TX11_RK_Barnes_Hybrid, GSS=0.693):</b> Alcanza el <b>máximo KGE medio (0.690 [+23.4% vs TX00]) y mediano (0.707) de todo el estudio</b> (superando incluso al baseline <code>EXP_TX01</code> [0.682]), proyectando el enfriamiento adiabático real en montañas y suavizando las brisas costeras con el filtro gaussiano de Barnes libre de ojos de buey; "
        "<b>(b) Top 2 (EXP_TX10_QM_Empirical_ECDF, GSS=0.682, KGE=0.665):</b> Logra el <b>menor error cuadrático y absoluto entre los modelos con relieve (RMSE = 2.07 °C, MAE = 1.71 °C)</b>, capturando olas de calor mediante curvas empíricas <code>qmecdf</code> y vecindad vertical <code>NN-3D</code>; "
        "<b>(c) Top 3 (EXP_TX04_RK_FullTopography_NN3D, GSS=0.675, KGE=0.651):</b> Con <b>RMSE = 2.08 °C</b>, incorpora explícitamente la insolación diferencial matutina/vespertina por orientación de ladera (<code>DEM + Slope + Aspect + NN-3D</code>).",
        body_style,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 7: SUITE C - TEMPERATURA MÍNIMA FASE 1 (EXP-TN00 A TN08)
    # =========================================================================
    story.append(Paragraph("7.1. Suite C: Temperatura Mínima Nocturna — Control 00 (Malla Sin Corregir) y Fase 1 (EXP-TN01 a EXP-TN08)", h1_style))
    story.append(Paragraph(
        "Batería experimental estructurada según el Control de Referencia Satelital Crudo (<code>EXP-TN00</code>) y los 5 pasos de CDT: desescalado altimétrico, enfriamiento radiativo, inversiones nocturnas y frentes fríos en Centroamérica:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_tn = [
        Paragraph("ID Exp.", th_xs),
        Paragraph("Pasos 1-2: Desescalado", th_xs),
        Paragraph("Paso 3: Compute Bias", th_xs),
        Paragraph("Paso 4: Apply Bias", th_xs),
        Paragraph("Paso 5: Merging Data", th_xs),
        Paragraph("Hipótesis Física Nocturna (Tmin)", th_xs),
    ]
    rows_tn = [
        [
            Paragraph("<b>EXP-TN00</b><br/><font color='#1E40AF' size=5.5><b>[Control 00]</b></font>", td_xs_bold),
            Paragraph("<b>No aplica</b> (Sin desescalado topográfico con DEM).", td_xs),
            Paragraph("• <b>No aplica</b> (Sin cálculo de sesgo en CDT)", td_xs),
            Paragraph("• <b>No aplica</b> (Malla CHIRTS-ERA5 Tmin nativa a 0.05° sin corregir)", td_xs),
            Paragraph("• <b>No aplica</b> (Extracción directa <i>point-to-pixel</i> vía <code>evaluate_raw_baseline.py</code>)", td_xs),
            Paragraph("<b>Estadísticos de Referencia Base Nocturna (Malla Sin Corregir):</b> Cuantifica el sesgo cálido nativo de CHIRTS-ERA5 Tmin sin DEM ni estaciones (GSS=0.448, KGE=0.436, RMSE=3.25 °C, PBIAS=+15.85%).", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN01</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Coefs neutros.<br/><b>[P2]</b> Bilineal a 0.05° sin DEM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Ajuste sobre grillas desescaladas 1991–2020.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA monocapa</b> (1 pasada a 1.0°)<br/>• Interp: IDW (3.5°)<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Control Nulo Nocturno (Línea Base):</b> Mide el sesgo nocturno base al ignorar el enfriamiento radiativo y el drenaje de aire frío.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN02</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión estación–DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM 90m (0.05°).", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Normal (norm)</b><br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Mapeo cuantil gaussiano.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK Solo DEM</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariable: DEM</b><br/>• Residuos: OKR", td_xs),
            Paragraph("<b>Gradiente Térmico Nocturno Ambiental:</b> Modela la tasa vertical nocturna estándar en zonas abiertas sin inversión térmica marcada.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN03</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión DEM + Pendiente.<br/><b>[P2]</b> IDW local sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Skew-Normal (snorm)</b><br/>• Interp: OKR por bloques (3.5°)", td_xs),
            Paragraph("• Mapeo cuantil en cola fría.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pend + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Invasiones de Frentes Fríos ('Nortes'):</b> Captura las caídas abruptas y asimétricas de temperatura en la vertiente Atlántica durante el invierno boreal.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN04</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Desescalado orográfico 3D.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>NN-3D con DEM (&Delta;<i>z</i>)</b>", td_xs),
            Paragraph("• Ajuste con aislamiento vertical estricto.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pend + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Inversiones Térmicas Nocturnas (Cold-Air Pooling):</b> Evita contaminación térmica entre cimas cálidas y valles fríos (Quetzaltenango, altiplano).", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN05</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión altimétrica con DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: <b>Gumbel Mínimos</b><br/>• Interp: OKR por bloques", td_xs),
            Paragraph("• Mapeo cuantil para colas frías (&lt;P05).<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Heladas Agronómicas y Extremos Bajo Cero:</b> Modela eventos de temperaturas mínimas extremas (&lt;0 °C) en altiplanos y cumbres montañosas elevadas.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN06</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión regional con DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Ajuste proporcional estándar.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Barnes (BSc)</b> (3 pasadas gaussianas)<br/>• Residuos: Ponderación gaussiana<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Amortiguamiento Marino y Llanuras Homogéneas:</b> Representa el efecto regulador térmico del océano en costas caribeñas y valles aluviales amplios.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN07</b><br/><font color='#1E40AF'><b>[Guía Oficial CDT]</b></font>", td_xs_bold),
            Paragraph("<b>[P1]</b> Regresión altimétrica con DEM.<br/><b>[P2]</b> Bilineal sobre DEM SRTM.", td_xs),
            Paragraph("• Método: <code>mbmon</code> (sesgo mensual fijo)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Corrección mensual estacional.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Cressman (CSc)</b> (4 pasadas: 1.0°, 0.75°, 0.5°, 0.25°)<br/>• Covariables: Ninguna", td_xs),
            Paragraph("<b>Pozas de Aire Frío Confinadas:</b> Radios decrecientes para evitar disipar el aire frío estancado en depresiones hacia cordilleras adyacentes.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN08</b>", td_xs_bold),
            Paragraph("<b>[P1]</b> Multivariado DEM + Slope + Aspect.<br/><b>[P2]</b> Proyección topográfica completa.", td_xs),
            Paragraph("• Método: <code>qmdist</code><br/>• Distribución: Skew-Normal<br/>• Interp: <b>NN-3D con DEM (&Delta;<i>z</i>)</b>", td_xs),
            Paragraph("• Corrección con restricción vertical &Delta;<i>z</i>.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas)<br/>• <b>Covariables: DEM + Pendiente + Aspect + Lat + Lon</b><br/>• Residuos: OKR por bloques", td_xs),
            Paragraph("<b>Máxima Complejidad Nocturna:</b> Acoplamiento total de drenaje catabático gravitacional en laderas inclinadas y formación de pozas frías en valles cerrados.", td_xs),
        ],
    ]
    t_table_tn = Table([th_tn] + rows_tn, colWidths=[0.60 * inch, 1.35 * inch, 1.30 * inch, 1.05 * inch, 1.35 * inch, 1.85 * inch])
    t_table_tn.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tn)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 8: SUITE C - TMIN FASE 2, LEADERBOARD Y DISCUSIÓN
    # =========================================================================
    story.append(Paragraph("7.2. Suite C: Tmin — Fase 2 (Optimización Dirigida) y Leaderboard Consolidado (12 Experimentos)", h1_style))
    story.append(Paragraph(
        "La Fase 2 de Temperatura Mínima en Centroamérica formuló 4 configuraciones avanzadas orientadas a resolver el desacople vertical nocturno, la formación de pozas de aire frío y la calibración no lineal de heladas:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    rows_tn2 = [
        [
            Paragraph("<b>EXP-TN09</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: <b>NN-3D con DEM (&Delta;<i>z</i>)</b> (3.5°)", td_xs),
            Paragraph("• Ajuste con aislamiento vertical estricto.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.67°, 0.33°)<br/>• Interp: Shepard Modificado", td_xs),
            Paragraph("<b>Shepard Térmico Nocturno NN-3D:</b> Derivadas locales direccionales en residuales nocturnos para evitar distorsiones en topografía accidentada.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN10</b><br/><font color='#065F46' size=6><b>GANADOR</b></font>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Quantile Mapping Empírico (<code>qmecdf</code>)</b><br/>• Interp: NN-3D (&Delta;<i>z</i>, 3.5°)", td_xs),
            Paragraph("• Mapeo cuantil no paramétrico en cola fría.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Pendiente</b><br/>• Interp: IDW (2.0°)", td_xs),
            Paragraph("<b>MODELO GANADOR ABSOLUTO TMIN:</b> Captura heladas y caídas nocturnas directamente sobre la curva empírica observada celda por celda acoplada a regresión topográfica con DEM y pendiente.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN11</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°)", td_xs),
            Paragraph("• Ajuste proporcional sobre grillas desescaladas.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Lat + Lon</b><br/>• <b>Residuos: Barnes Gaussiano Continuo (2.0°)</b>", td_xs),
            Paragraph("<b>Híbrido Determinista-Gaussiano Nocturno:</b> Regresión orográfica con DEM combinada con suavizado gaussiano continuo de Barnes en valles amplios.", td_xs),
        ],
        [
            Paragraph("<b>EXP-TN12</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: NN-3D (&Delta;<i>z</i>, 3.5°)", td_xs),
            Paragraph("• Ajuste proporcional con control altimétrico.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>SBA multiescala local</b> (1.0°, 0.50°, 0.25°)<br/>• Interp: IDW local (1.5°)", td_xs),
            Paragraph("<b>SBA IDW Local Nocturno:</b> Confinamiento de radios de búsqueda e integración vertical de cota altimétrica.", td_xs),
        ],
    ]
    t_table_tn2 = Table([th_tn] + rows_tn2, colWidths=[0.60 * inch, 1.35 * inch, 1.30 * inch, 1.05 * inch, 1.35 * inch, 1.85 * inch])
    t_table_tn2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("BACKGROUND", (0, 2), (-1, 2), WINNER_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tn2)
    story.append(Spacer(1, 2))

    story.append(Paragraph("<b>Ranking Consolidado de Temperatura Mínima — Ronda 2 (12 Exp. CDT + Control EXP_TN00 en Centroamérica)</b>", h2_style))
    th_lb_tn_row = [
        Paragraph("#", th_lb),
        Paragraph("Experimento ID", th_lb),
        Paragraph("Método Merging y Configuración", th_lb),
        Paragraph("GSS", th_lb),
        Paragraph("KGE", th_lb),
        Paragraph("r", th_lb),
        Paragraph("RMSE (°C)", th_lb),
        Paragraph("MAE (°C)", th_lb),
        Paragraph("PBIAS", th_lb),
        Paragraph("Estado / Posición", th_lb),
    ]
    rows_lb_tn_data = [
        ("1", "EXP_TN10_QM_Empirical_ECDF", "QM Empírico (ECDF) + RK DEM/Slope", "0.613", "0.544", "0.654", "1.88", "1.53", "+4.46%", "TOP 1 FÍSICO Y ESTADÍSTICO (Mín RMSE=1.88°C, MAE=1.53°C)", True),
        ("2*", "EXP_TN01_SBA_IDW_Baseline", "SBA IDW Plano sin DEM", "0.609", "0.550", "0.671", "2.20", "1.90", "+3.33%", "DESCARTADO (Destruye heladas en cumbres e inv. en valles)", False),
        ("3", "EXP_TN04_RK_FullTopography_NN3D", "RK DEM + Pend + Coords + NN-3D", "0.593", "0.533", "0.633", "2.01", "1.64", "+5.74%", "TOP 2 FÍSICO (Aislamiento vertical estricto anti-inversión)", True),
        ("4", "EXP_TN08_RK_FullTopography_Aspect", "RK Drenaje Catabático DEM+Slope+Asp", "0.587", "0.527", "0.626", "2.04", "1.66", "+5.89%", "TOP 3A FÍSICO (Drenaje catabático en laderas)", True),
        ("5", "EXP_TN11_RK_Barnes_Hybrid", "RK (DEM+Coords) + Barnes Residuos", "0.572", "0.482", "0.612", "2.01", "1.61", "+3.99%", "TOP 3B FÍSICO (2do menor RMSE=2.01°C y MAE=1.61°C)", False),
        ("6", "EXP_TN06_Barnes_Gauss_Coastal", "Barnes BSc Gaussiano Continuo", "0.529", "0.420", "0.599", "2.35", "1.94", "+3.37%", "Admisible en costas (Sin RK en Paso 5)", False),
        ("7", "EXP_TN05_RK_Gumbel_Frost_Extremes", "RK DEM + QM Gumbel Heladas", "0.512", "0.367", "0.605", "2.39", "1.94", "+2.23%", "Distribución rígida (Gumbel + OKR)", False),
        ("8", "EXP_TN02_RK_DEM_Normal", "RK Solo DEM + QM Normal Gaussiano", "0.511", "0.363", "0.610", "2.42", "2.00", "+1.74%", "Distribución rígida (Normal + OKR)", False),
        ("9", "EXP_TN03_RK_Topography_SkewNormal", "RK DEM + Pendiente + Skew-Normal", "0.505", "0.356", "0.608", "2.46", "2.03", "+2.06%", "Distribución rígida (Skew-Normal + OKR)", False),
        ("10", "EXP_TN07_Cressman_ColdAirPooling", "Cressman 4 pasadas (Guía Oficial CDT)", "0.462", "0.340", "0.555", "2.71", "2.27", "+5.12%", "Guía Oficial CDT (CSc)", False),
        ("11", "EXP_TN09_SBA_Shepard_NN3D", "SBA Shepard Modificado + NN-3D", "0.456", "0.390", "0.569", "3.10", "2.71", "+8.97%", "SBA sin tendencia RK (RMSE=3.10°C)", False),
        ("Control", "EXP_TN00_Raw_CHIRTS", "Control 0: Malla CHIRTS Tmin Sin Corregir", "0.448", "0.436", "0.571", "3.25", "2.93", "+15.85%", "Referencia Malla Original (0.05° Sin DEM)", False),
        ("13", "EXP_TN12_SBA_IDW_Local_Relief", "SBA IDW Local Multiescala + NN-3D", "0.415", "0.311", "0.537", "3.21", "2.79", "+7.39%", "SBA + IDW sin RK (RMSE=3.21°C)", False),
    ]

    table_lb_tn = [th_lb_tn_row]
    win_tn_idx = None
    for idx, (rk, eid, met, gss, kge, r_val, rmse, mae, pb, st, is_win) in enumerate(rows_lb_tn_data, start=1):
        st_style = td_lb_winner if is_win else td_lb
        table_lb_tn.append([
            Paragraph(f"<b>{rk}</b>", td_lb_winner if is_win else td_lb_bold),
            Paragraph(eid, td_lb_winner if is_win else td_lb),
            Paragraph(met, td_lb),
            Paragraph(gss, td_lb_winner if is_win else td_lb),
            Paragraph(kge, td_lb_winner if is_win else td_lb),
            Paragraph(r_val, td_lb),
            Paragraph(rmse, td_lb),
            Paragraph(mae, td_lb),
            Paragraph(pb, td_lb),
            Paragraph(st, st_style),
        ])
        if is_win:
            win_tn_idx = idx

    t_lb_tn = Table(table_lb_tn, colWidths=[0.24 * inch, 1.40 * inch, 1.50 * inch, 0.40 * inch, 0.40 * inch, 0.38 * inch, 0.46 * inch, 0.46 * inch, 0.42 * inch, 1.84 * inch])
    style_lb_tn_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]
    if win_tn_idx:
        style_lb_tn_cmds.append(("BACKGROUND", (0, win_tn_idx), (-1, win_tn_idx), colors.HexColor("#D1FAE5")))
    t_lb_tn.setStyle(TableStyle(style_lb_tn_cmds))
    story.append(t_lb_tn)
    story.append(Spacer(1, 2))

    # DISCUSIÓN DE RESULTADOS DE TEMPERATURA MÍNIMA
    story.append(Paragraph("7.3. Discusión Climatológica y Estadística de Temperatura Mínima en Centroamérica", h2_style))
    story.append(Paragraph(
        "<b>1. Enfriamiento Radiativo Nocturno, Flujo Catabático y Descarte de EXP_TN01:</b> Durante la noche, la pérdida radiativa de onda larga desacopla la capa límite superficial; el aire frío y denso drena gravitacionalmente por las laderas (<i>vientos catabáticos</i>) y se estanca en valles intramontanos y depresiones cerradas (<i>cold-air pooling</i>; Whiteman, 2000; Daly et al., 2008), generando inversiones térmicas (&part;<i>T</i>/&part;<i>z</i> &gt; 0) y heladas locales en altiplanos (Quetzaltenango, Intibucá). La Línea Base 2D sin DEM (<code>EXP_TN01</code>) se descarta por omitir el relieve y propagar temperaturas de valle hacia las cumbres, mientras que las distribuciones paramétricas rígidas con OKR 2D (<code>Normal</code>, <code>Gumbel</code>, <code>Skew-Normal</code>) colapsan (KGE &lt; 0.37) al mezclar estaciones de fondo de valle frío con estaciones de ladera cálida.<br/>"
        "<b>2. Convergencia Climatológica y Estadística en el Top 3 Nocturno (EXP_TN10, EXP_TN04, EXP_TN08 / EXP_TN11):</b> En <i>T<sub>mín</sub></i>, la inclusión de la vecindad tridimensional <code>NN-3D</code> (&Delta;<i>z</i>) y la pendiente topográfica (<code>Slope</code>) logra que el modelo más completo sea simultáneamente el #1 absoluto del ranking estadístico: "
        "<b>(a) Top 1 Absoluto (EXP_TN10_QM_Empirical_ECDF, GSS=0.613, KGE=0.544, KGE Med.=0.600):</b> Alcanza el <b>menor error cuadrático (RMSE = 1.88 °C) y absoluto (MAE = 1.53 °C) de toda la batería</b>, reduciendo en <b>&minus;1.37 °C (&minus;42.2%)</b> el error de la malla sin corregir <code>EXP_TN00</code> (3.25 °C) y superando en &minus;0.32 °C al propio baseline 2D <code>EXP_TN01</code> (2.20 °C); "
        "<b>(b) Top 2 (EXP_TN04_RK_FullTopography_NN3D, GSS=0.593, KGE=0.533, RMSE=2.01 °C):</b> El aislamiento vertical <code>NN-3D</code> con <code>DEM + Slope</code> evita la contaminación térmica cima-valle; "
        "<b>(c) Top 3 (EXP_TN08 [GSS=0.587, KGE Med.=0.603, RMSE=2.04 °C] y EXP_TN11 [GSS=0.572, RMSE=2.01 °C, MAE=1.61 °C]):</b> <code>EXP_TN08</code> resuelve el drenaje catabático completo en topografía encajonada y <code>EXP_TN11</code> ofrece el campo de isotermas más suave mediante el filtro gaussiano de Barnes.",
        body_style,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 9: GRILLAS, HARDWARE Y RENDIMIENTO (92H 24M TOTAL)
    # =========================================================================
    story.append(Paragraph("8. Configuración Espacial, Recursos de Cómputo y Tiempos de Ejecución", h1_style))
    story.append(Paragraph(
        "• <b>Opciones de Grilla en CDT (<code>grid$from</code>):</b> <b><code>from: \"data\"</code></b> (Grilla nativa satelital 0.05° ~5.5 km) garantiza <b>coincidencia geométrica 1:1</b> con CHIRPS crudo en <code>EXP-R01</code> a <code>EXP-R06</code> y <code>EXP-R08</code> a <code>EXP-R10</code>, permitiendo diferencias directas píxel a píxel (&Delta; = Corregido - Original). <b><code>from: \"ncdf\"</code></b> (DEM SRTM 0.01° ~1.1 km) es <b>obligatorio</b> en Desescalado de Temperatura (<code>Downscaling Data</code>) para proyectar el gradiente adiabático (&part;<i>T</i>/&part;<i>z</i> &approx; -6.5 °C/km) a cumbres &gt;3,000 m (Tajumulco, Chirripó) y valles, y en <code>EXP-R07</code> (RK Orográfico).<br/><br/>"
        "• <b>Recorte con Shapefile (<i>Blanking</i>) y Buffer Óptimo de 10 km:</b> Para una celda de 0.05° (diagonal = 7.73 km), un <b>buffer de 10 km (~2 celdas)</b> supera la diagonal, evita pérdidas en costas oblicuas (45°) y asegura la cobertura completa de islas (Roatán, Guanaja, Coiba, Perlas, Ometepe), golfos y cuencas binacionales.",
        body_style,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("8.1. Plataforma de Cómputo Calibrada: Intel Core i9-10850K @ 3.60GHz, 32 GB RAM, NVMe 400 GB (Ubuntu 24.04.5 LTS)", h2_style))
    th_hw = [Paragraph("Componente", th_style), Paragraph("Especificación de la Plataforma", th_style), Paragraph("Evaluación de Desempeño en CDT", th_style)]
    rows_hw = [
        [Paragraph("<b>CPU</b>", td_bold), Paragraph("<b>Intel(R) Core(TM) i9-10850K CPU @ 3.60GHz</b><br/>10 Núcleos / 20 Hilos (Base 3.6 GHz, Turbo 5.2 GHz)<br/>Caché L3 Intel Smart Cache: 20 MB", td_style), Paragraph("<b>Excelente Rendimiento Multihilo:</b> 10 núcleos Comet Lake de alta frecuencia. Permite despachar <b>hasta 18 workers paralelos</b> continuos manteniendo 2 hilos reservados para el sistema operativo sin sobrecalentamiento ni contención.", td_style)],
        [Paragraph("<b>RAM</b>", td_bold), Paragraph("<b>32 GB DDR4 @ 3200 MT/s</b><br/>Dual-Channel (~51.2 GB/s)", td_style), Paragraph("<b>Capacidad Óptima (Sin Paginación / Cero OOM):</b> En mallas 0.05° consume ~2.5–4.5 GB con 18 workers (<b>&lt;15% de la RAM</b>). En mallas 0.01° consume ~8–12 GB (<b>&lt;38% de la RAM</b>). Cero swapping a disco.", td_style)],
        [Paragraph("<b>Disco</b>", td_bold), Paragraph("<b>SSD NVMe M.2 PCIe 400 GB</b><br/>Lectura/Escritura &gt; 3000 MB/s", td_style), Paragraph("<b>Elimina Cuello de Botella I/O:</b> La lectura y escritura masiva de los <b>10,958 archivos NetCDF diarios</b> por experimento (30 años) se ejecuta a máxima velocidad de bus PCIe sin latencia de cabezal.", td_style)],
        [Paragraph("<b>Sistema Operativo</b>", td_bold), Paragraph("<b>Linux Ubuntu 24.04.5 LTS (x86_64)</b><br/>Kernel Linux con POSIX Forking", td_style), Paragraph("<b>Arquitectura de Ejecución Nativa:</b> Clústeres de procesos `doParallel` / `foreach` mediante `makeCluster(type='FORK')` o sockets locales en Linux, con gestión eficiente de descriptores de archivos.", td_style)],
    ]
    t_table_hw = Table([th_hw] + rows_hw, colWidths=[0.90 * inch, 2.30 * inch, 4.30 * inch])
    t_table_hw.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.0),
    ]))
    story.append(t_table_hw)
    story.append(Spacer(1, 3))

    story.append(Paragraph("8.2. Tiempos de Cómputo Reales Medidos (18 Núcleos en Linux Ubuntu, Total: 92h 24m)", h2_style))
    story.append(Paragraph(
        "Las 3 suites de experimentos se ejecutaron de manera íntegra sobre la serie climatológica completa 1991–2020 (10,958 días cada uno), acumulando un total de <b>92 horas 24 minutos de cómputo ininterrumpido</b> (3.85 días continuos):",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_tm = [Paragraph("Suite de Experimentos", th_style), Paragraph("Número de Exp. y Métodos Clave", th_style), Paragraph("Tiempo Real Transcurrido", th_style), Paragraph("Memoria RAM", th_style)]
    rows_tm = [
        [Paragraph("<b>Precipitación (CHIRPS)</b>", td_bold), Paragraph("<b>15 Experimentos (Fase 1 y 2):</b> RnoR Suave, Shepard Local/Mediana, Spheremap, QM eCDF, Barnes, CSc, OKR Bloques y RK", td_style), Paragraph("<b>55 horas 18 minutos</b><br/><font size=6.5 color='#64748B'>(3.68 h promedio por exp.)</font>", td_style), Paragraph("~2.5–4.5 GB", td_style)],
        [Paragraph("<b>Temperatura Máxima (Tmax)</b>", td_bold), Paragraph("<b>12 Experimentos (Fase 1 y 2):</b> RK Barnes Híbrido, QM ECDF, NN-3D Aspecto, IDW Local, Gumbel, Skew-Normal, Cressman", td_style), Paragraph("<b>18 horas 33 minutos</b><br/><font size=6.5 color='#64748B'>(1.55 h promedio por exp.)</font>", td_style), Paragraph("~3.5–4.6 GB", td_style)],
        [Paragraph("<b>Temperatura Mínima (Tmin)</b>", td_bold), Paragraph("<b>12 Experimentos (Fase 1 y 2):</b> QM ECDF NN-3D, RK Barnes Híbrido, NN-3D Inversiones, IDW Local, Gumbel, Cressman", td_style), Paragraph("<b>18 horas 33 minutos</b><br/><font size=6.5 color='#64748B'>(1.55 h promedio por exp.)</font>", td_style), Paragraph("~3.5–4.6 GB", td_style)],
        [Paragraph("<b>TOTAL BATERÍA COMPLETA</b>", td_bold), Paragraph("<b>39 Experimentos Completos (15 Precipitación + 12 Tmax + 12 Tmin / 1991–2020)</b>", td_bold), Paragraph("<b>92 horas 24 minutos</b><br/><font size=6.5 color='#64748B'><b>(3.85 días de cómputo paralelo)</b></font>", td_bold), Paragraph("<b>Máx. 4.6 GB (&lt; 15%)</b>", td_bold)],
    ]
    t_table_tm = Table([th_tm] + rows_tm, colWidths=[1.50 * inch, 3.10 * inch, 1.45 * inch, 1.45 * inch])
    t_table_tm.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(t_table_tm)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 11: CUADRO DE HONOR, CONSOLIDADO DEL TOP 3 POR VARIABLE Y CONCLUSIONES
    # =========================================================================
    story.append(Paragraph("9. Cuadro de Honor Oficial, Consolidado del Top 3 por Variable (incluyendo CHIRPS v2.0 y v3.0) y Conclusiones", h1_style))
    story.append(Paragraph(
        "La elección de los modelos óptimos para la generación de productos climáticos operacionales no puede descansar exclusivamente en el ordenamiento ciego de una métrica puntual sobre estaciones de valle (<i>Paradoja de la Validación Cruzada</i>; Daly, 2006; Hofstra et al., 2008), sino en un <b>protocolo jerárquico en dos etapas</b>: "
        "<b>(1) Filtro de Admisibilidad Climatológica</b>, que descarta de entrada los esquemas isotrópicos puros de Inverso de la Distancia (<code>EXP_R01</code>, <code>EXP_R02</code>, <code>EXP_R01_v3</code>, <code>EXP_R02_v3</code>, <code>EXP_TX12</code>, <code>EXP_TN12</code>) por generar artefactos concéntricos de 'ojo de buey' (&nabla;<i>Z</i>(<b>x</b><sub>i</sub>) = 0 y halos de falsa lluvia), así como las Líneas Base 2D sin DEM en la fusión térmica (<code>EXP_TX01</code>, <code>EXP_TN01</code>) por violar el gradiente adiabático vertical (&Gamma; = &minus;&part;<i>T</i>/&part;<i>z</i> &approx; &minus;6.5 °C/km) en cumbres desprovistas de estaciones, y los modelos con desequilibrio volumétrico severo (|PBIAS| &gt; 6.5%); "
        "y <b>(2) Ranking Multicriterio Ortogonal</b> sobre las <b>58 configuraciones evaluadas (1991–2020)</b>, formalizando el <b>Top 3 oficial por variable y versión de satélite</b>:",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_fin = [
        Paragraph("Variable / Satélite", th_style),
        Paragraph("Top 3 Climatológico Oficial y Controles Excluidos", th_style),
        Paragraph("Familia Metodológica", th_style),
        Paragraph("Métricas Clave (29 Estaciones Holdout)", th_style),
        Paragraph("Justificación Climatológica y Estadística Regional", th_style),
    ]
    rows_fin = [
        [
            Paragraph("<b>Precipitación Diaria<br/>(CHIRPS v2.0)</b>", td_bold),
            Paragraph("<b>Top 1: EXP_R11_Shepard_Median_Coarse<br/>Top 2: EXP_R15_Shepard_RnoR_Smooth<br/>Top 3: EXP_R12_Shepard_Local_Orn</b><br/><font size=5.4 color='#991B1B'><i>Excluidos: R02 y R01 (Ojos de buey IDW)</i></font>", td_lb_winner),
            Paragraph("SBA Multiescala + Shepard Modificado (Apantallamiento angular 1&minus;cos&theta; libre de ojos de buey)", td_style),
            Paragraph("• <b>R11 (Top 1):</b> GSS 0.547, KGE <b>0.447</b>, ETS <b>0.361</b>, HSS <b>0.517</b>, FAR 0.305<br/>• <b>R15 (Top 2):</b> GSS 0.544, KGE 0.431, PBIAS <b>+1.02%</b>, ETS 0.354<br/>• <b>R12 (Top 3):</b> GSS 0.538, PBIAS <b>+0.22%</b>, FAR <b>0.298</b><br/>• <b>Ref. EXP_R00 (Crudo v2):</b> GSS 0.449, KGE 0.315, RMSE 13.35", td_style),
            Paragraph("Supera en <b>+41.9% el KGE</b> de la malla sin corregir (<code>EXP_R00</code>) y elimina los artefactos concéntricos ('ojos de buey') del IDW isotrópico (<code>EXP_R02</code>, FAR=0.328), logrando la máxima destreza categórica (ETS=0.361) y cierre de balance hídrico (+0.22% a +2.52%).", td_style),
        ],
        [
            Paragraph("<b>Precipitación Diaria<br/>(CHIRPS v3.0)</b>", td_bold),
            Paragraph("<b>Top 1: EXP_R08_Shepard_Complex_Relief_v3<br/>Top 2: EXP_R11_Shepard_Median_Coarse_v3<br/>Top 3: EXP_R09_Spheremap_Trans_Caribe_v3</b><br/><font size=5.4 color='#991B1B'><i>Excluidos: R02_v3/R01_v3 (IDW); R15_v3/R12_v3 (PBIAS &lt; &minus;7%)</i></font>", td_lb_winner),
            Paragraph("SBA Multiescala + Shepard Modificado / Spheremap Esférico (Radio sinóptico 1.5° + RnoR estándar)", td_style),
            Paragraph("• <b>R08_v3 (Top 1):</b> GSS <b>0.581 (#1)</b>, KGE <b>0.497</b> (Med. <b>0.518</b>), RMSE <b>11.83</b>, PBIAS <b>&minus;0.28%</b><br/>• <b>R11_v3 (Top 2):</b> GSS 0.574, ETS <b>0.378 (#1)</b>, HSS <b>0.537 (#1)</b>, PBIAS <b>&minus;0.18%</b><br/>• <b>R09_v3 (Top 3):</b> GSS 0.559, KGE 0.476 (Med. 0.493), FAR 0.302<br/>• <b>Ref. EXP_R00_v3 (Crudo v3):</b> GSS 0.475, KGE 0.349, FAR 0.428", td_style),
            Paragraph("<b>CHIRPS v3.0 supera a v2.0 en 15 de 16 configuraciones.</b> La máscara <code>RnoR</code> depura la llovizna nativa de v3.0 (FAR cae de 0.428 a 0.301), mientras <code>EXP_R08_v3</code> y <code>EXP_R11_v3</code> aprovechan su alta correlación ($r=0.538$) cerrando el balance hídrico en &minus;0.18% a &minus;0.28% sin ojos de buey.", td_style),
        ],
        [
            Paragraph("<b>Temperatura Máxima<br/>(CHIRTS Tmax)</b>", td_bold),
            Paragraph("<b>Top 1: EXP_TX11_RK_Barnes_Hybrid<br/>Top 2: EXP_TX10_QM_Empirical_ECDF<br/>Top 3: EXP_TX04_RK_FullTopography_NN3D</b><br/><font size=5.4 color='#991B1B'><i>Excluidos: TX01 (Sin DEM en Paso 5 + IDW) y TX12 (IDW)</i></font>", td_lb_winner),
            Paragraph("Regression Kriging (DEM + Pendiente/Aspect) + Filtro Gaussiano de Barnes / QM Empírico ECDF con NN-3D", td_style),
            Paragraph("• <b>TX11 (Top 1):</b> GSS 0.693, KGE <b>0.690 (#1)</b> (Med. <b>0.707</b>), RMSE 2.09 °C, PBIAS +1.35%<br/>• <b>TX10 (Top 2):</b> GSS 0.682, RMSE <b>2.07 °C (#1 RK)</b>, MAE <b>1.71 °C</b>, KGE 0.665<br/>• <b>TX04 (Top 3):</b> GSS 0.675, RMSE 2.08 °C, MAE 1.72 °C, KGE 0.651<br/>• <b>Ref. EXP_TX00 (Crudo):</b> GSS 0.619, KGE 0.559, RMSE 2.18 °C", td_style),
            Paragraph("Incrementa en <b>+23.4% el KGE</b> sobre la malla sin corregir (<code>EXP_TX00</code>), conserva el gradiente adiabático (&part;<i>T</i>/&part;<i>z</i> &approx; &minus;6.5 °C/km) en cumbres sin estaciones (violado por <code>EXP_TX01</code>) y suaviza anomalías costeras con Barnes sin ojos de buey.", td_style),
        ],
        [
            Paragraph("<b>Temperatura Mínima<br/>(CHIRTS Tmin)</b>", td_bold),
            Paragraph("<b>Top 1: EXP_TN10_QM_Empirical_ECDF<br/>Top 2: EXP_TN04_RK_FullTopography_NN3D<br/>Top 3: EXP_TN08 / EXP_TN11</b><br/><font size=5.4 color='#991B1B'><i>Excluidos: TN01 (Sin DEM en Paso 5 + IDW) y TN12 (IDW)</i></font>", td_lb_winner),
            Paragraph("RK (DEM + Pendiente + Aspect) + Quantile Mapping Empírico (NN-3D) / Barnes", td_style),
            Paragraph("• <b>TN10 (Top 1):</b> GSS <b>0.613 (#1)</b>, RMSE <b>1.88 °C (#1)</b>, MAE <b>1.53 °C (#1)</b>, KGE 0.544<br/>• <b>TN04 (Top 2):</b> GSS 0.593, KGE 0.533, RMSE 2.01 °C, MAE 1.64 °C<br/>• <b>TN08/11 (Top 3):</b> GSS 0.587/0.572, KGE Med. <b>0.603</b>, RMSE <b>2.01 °C</b><br/>• <b>Ref. EXP_TN00 (Crudo):</b> GSS 0.448, RMSE 3.25 °C, PBIAS +15.85%", td_style),
            Paragraph("Ganador simultáneo estadístico y climatológico: reduce en <b>&minus;1.37 °C (&minus;42.2%) el RMSE</b> respecto a la malla sin corregir (<code>EXP_TN00</code>) y supera directamente a la Línea Base 2D (<code>EXP_TN01</code>, 2.20 °C), resolviendo inversiones térmicas y pozas frías (<i>cold-air pooling</i>).", td_style),
        ],
    ]
    t_fin = Table([th_fin] + rows_fin, colWidths=[1.05 * inch, 1.65 * inch, 1.40 * inch, 1.45 * inch, 1.95 * inch])
    t_fin.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WINNER_BG, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_fin)
    story.append(Spacer(1, 3))

    # TABLA CONSOLIDADA DE MÉTRICAS NUMÉRICAS DEL TOP 3 DE CADA SUITE (12 MODELOS SELECCIONADOS + 4 CONTROLES CRUDOS)
    story.append(Paragraph("9.1. Tabla Maestra Consolidada de Resultados: Top 3 Climatológico y Control 00 por Variable (Dominio Centroamérica)", h2_style))
    th_top3_all = [
        Paragraph("Suite / Satélite", th_lb),
        Paragraph("Posición", th_lb),
        Paragraph("ID Experimento", th_lb),
        Paragraph("GSS", th_lb),
        Paragraph("KGE Media", th_lb),
        Paragraph("KGE Med.", th_lb),
        Paragraph("Pearson r", th_lb),
        Paragraph("RMSE", th_lb),
        Paragraph("MAE", th_lb),
        Paragraph("PBIAS", th_lb),
        Paragraph("FAR", th_lb),
        Paragraph("ETS", th_lb),
        Paragraph("HSS", th_lb),
    ]
    rows_top3_all_data = [
        ("Lluvia CHIRPS v2.0", "Top 1", "EXP_R11_Shepard_Median_Coarse", "0.547", "0.447", "0.429", "0.513", "12.53 mm", "5.74 mm", "+2.52%", "0.305", "0.361", "0.517", True),
        ("Lluvia CHIRPS v2.0", "Top 2", "EXP_R15_Shepard_RnoR_Smooth", "0.544", "0.431", "0.396", "0.504", "12.65 mm", "5.79 mm", "+1.02%", "0.306", "0.354", "0.510", False),
        ("Lluvia CHIRPS v2.0", "Top 3", "EXP_R12_Shepard_Local_Orn", "0.538", "0.421", "0.399", "0.489", "13.00 mm", "5.90 mm", "+0.22%", "0.298", "0.346", "0.502", False),
        ("Lluvia CHIRPS v2.0", "Control 00", "EXP_R00_Raw_CHIRPS (Sin corregir)", "0.449", "0.315", "0.312", "0.382", "13.35 mm", "6.46 mm", "-2.27%", "0.362", "0.263", "0.407", False),
        ("Lluvia CHIRPS v3.0", "Top 1", "EXP_R08_Shepard_Complex_Relief_v3", "0.581", "0.497", "0.518", "0.538", "11.83 mm", "5.51 mm", "-0.28%", "0.307", "0.368", "0.527", True),
        ("Lluvia CHIRPS v3.0", "Top 2", "EXP_R11_Shepard_Median_Coarse_v3", "0.574", "0.473", "0.466", "0.534", "11.89 mm", "5.49 mm", "-0.18%", "0.301", "0.378", "0.537", False),
        ("Lluvia CHIRPS v3.0", "Top 3", "EXP_R09_Spheremap_Trans_Caribe_v3", "0.559", "0.476", "0.493", "0.514", "12.66 mm", "5.80 mm", "+1.82%", "0.302", "0.357", "0.516", False),
        ("Lluvia CHIRPS v3.0", "Control 00", "EXP_R00_Raw_CHIRPS_v3 (Sin corregir)", "0.475", "0.349", "0.352", "0.465", "11.82 mm", "6.02 mm", "+3.94%", "0.428", "0.261", "0.407", False),
        ("Tmax CHIRTS-ERA5", "Top 1", "EXP_TX11_RK_Barnes_Hybrid", "0.693", "0.690", "0.707", "0.743", "2.09 °C", "1.72 °C", "+1.35%", "—", "—", "—", True),
        ("Tmax CHIRTS-ERA5", "Top 2", "EXP_TX10_QM_Empirical_ECDF", "0.682", "0.665", "0.673", "0.742", "2.07 °C", "1.71 °C", "+1.67%", "—", "—", "—", False),
        ("Tmax CHIRTS-ERA5", "Top 3", "EXP_TX04_RK_FullTopography_NN3D", "0.675", "0.651", "0.651", "0.740", "2.08 °C", "1.72 °C", "+1.97%", "—", "—", "—", False),
        ("Tmax CHIRTS-ERA5", "Control 00", "EXP_TX00_Raw_CHIRTS (Sin corregir)", "0.619", "0.559", "0.580", "0.692", "2.18 °C", "1.79 °C", "+1.67%", "—", "—", "—", False),
        ("Tmin CHIRTS-ERA5", "Top 1", "EXP_TN10_QM_Empirical_ECDF", "0.613", "0.544", "0.600", "0.654", "1.88 °C", "1.53 °C", "+4.46%", "—", "—", "—", True),
        ("Tmin CHIRTS-ERA5", "Top 2", "EXP_TN04_RK_FullTopography_NN3D", "0.593", "0.533", "0.569", "0.633", "2.01 °C", "1.64 °C", "+5.74%", "—", "—", "—", False),
        ("Tmin CHIRTS-ERA5", "Top 3A / 3B", "EXP_TN08_Aspect / EXP_TN11_Barnes", "0.587", "0.527", "0.603", "0.626", "2.01 °C", "1.61 °C", "+3.99%", "—", "—", "—", False),
        ("Tmin CHIRTS-ERA5", "Control 00", "EXP_TN00_Raw_CHIRTS (Sin corregir)", "0.448", "0.436", "0.494", "0.571", "3.25 °C", "2.93 °C", "+15.85%", "—", "—", "—", False),
    ]
    t_top3_rows = [th_top3_all]
    top1_row_idxs = []
    for idx, r_t in enumerate(rows_top3_all_data, start=1):
        is_t1 = r_t[-1]
        c_style = td_lb_winner if is_t1 else td_lb
        t_top3_rows.append([
            Paragraph(f"<b>{r_t[0]}</b>", c_style if is_t1 else td_lb_bold),
            Paragraph(f"<b>{r_t[1]}</b>", c_style if is_t1 else td_lb_bold),
            Paragraph(r_t[2], c_style),
            Paragraph(r_t[3], c_style),
            Paragraph(r_t[4], c_style),
            Paragraph(r_t[5], td_lb),
            Paragraph(r_t[6], td_lb),
            Paragraph(r_t[7], c_style),
            Paragraph(r_t[8], td_lb),
            Paragraph(r_t[9], td_lb),
            Paragraph(r_t[10], td_lb),
            Paragraph(r_t[11], c_style),
            Paragraph(r_t[12], td_lb),
        ])
        if is_t1:
            top1_row_idxs.append(idx)

    t_top3_table = Table(t_top3_rows, colWidths=[0.88 * inch, 0.48 * inch, 1.48 * inch, 0.38 * inch, 0.44 * inch, 0.42 * inch, 0.42 * inch, 0.50 * inch, 0.48 * inch, 0.46 * inch, 0.36 * inch, 0.36 * inch, 0.36 * inch])
    t_top3_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5),
    ]
    for r_i in top1_row_idxs:
        t_top3_cmds.append(("BACKGROUND", (0, r_i), (-1, r_i), colors.HexColor("#D1FAE5")))
    t_top3_table.setStyle(TableStyle(t_top3_cmds))
    story.append(t_top3_table)
    story.append(Spacer(1, 3))

    # SUBSECCIÓN 9.2: SENSIBILIDAD AL RECORTE DEL DOMINIO ESPACIAL (RONDA 1 VS RONDA 2)
    story.append(Paragraph("9.2. Conclusión Metodológica: Impacto del Recorte del Dominio Espacial (Macro-Dominio vs. Dominio Centroamérica)", h2_style))
    story.append(Paragraph(
        "La comparación entre la <b>Ronda 1 (malla macro-regional completa CA+Caribe)</b> y la <b>Ronda 2 (malla recortada exclusivamente al istmo centroamericano)</b> constituye una prueba empírica directa del principio de <b>estacionariedad regional en geoestadística climática</b> (Cressie, 1993; Goovaerts, 2000; Daly et al., 2008):<br/>"
        "• <b>1. Eliminación de la inflación de variogramas y deriva sinóptica:</b> Al recortar los sectores oceánicos y del Caribe oriental, la longitud de la diagonal de la malla (<code>maxdist</code> en <code>automap::autofitVariogram</code>) y las regresiones espaciales se ajustan exclusivamente sobre la fisiografía centroamericana. En precipitación, esto elevó el KGE del Top 3 de Shepard de <b>0.372–0.379 (Ronda 1) a 0.421–0.447 (Ronda 2 CHIRPS v2.0, +18%)</b> y hasta <b>0.473–0.497 con CHIRPS v3.0</b>, mejoró el ETS a <b>0.361–0.378</b> y redujo el sesgo volumétrico a <b>&minus;0.18%/+1.02%</b>.<br/>"
        "• <b>2. Estabilización de distribuciones y pendientes térmicas en T<sub>mín</sub>:</b> En el dominio acotado a Centroamérica, los modelos de <i>Regression Kriging</i> nocturnos con pendiente y orientación mejoraron sustancialmente su precisión: <code>EXP_TN10</code> redujo su RMSE de 1.92 °C a <b>1.88 °C</b> y <code>EXP_TN04</code> / <code>EXP_TN08</code> redujeron su RMSE de 2.19–2.30 °C a <b>2.01–2.04 °C</b>.<br/>"
        "• <b>3. Invarianza y robustez del Top 3 seleccionado:</b> En todas las configuraciones de dominio y versión satelital, las familias ganadoras permanecen invariantes (<b>Shepard Modificado / Spheremap [<code>R08</code>, <code>R11</code>, <code>R15</code>, <code>R12</code>, <code>R09</code>]</b> en lluvia; <b>RK + Barnes [<code>TX11</code>] y QM Empírico [<code>TX10</code>]</b> en <i>T<sub>máx</sub></i>; y <b>QM Empírico + NN-3D [<code>TN10</code>] junto con RK + NN-3D [<code>TN04</code>]</b> en <i>T<sub>mín</sub></i>), demostrando que la selección responde a mecanismos climatológicos reales del istmo y no a artefactos del borde de la malla. En consecuencia, <b>toda corrida de producción debe ejecutarse sobre dominios recortados a cada unidad fisiográfica homogénea (<code>--region ca</code> y <code>--region rd</code> por separado)</b>.",
        body_style,
    ))
    story.append(Spacer(1, 2))

    # SUBSECCIÓN 9.3: ANÁLISIS PROSPECTIVO PARA REPÚBLICA DOMINICANA
    story.append(Paragraph("9.3. Análisis Prospectivo: ¿Esperaríamos los Mismos Resultados en República Dominicana?", h2_style))
    story.append(Paragraph(
        "Dado que las simulaciones para <b>República Dominicana</b> están programadas para la siguiente fase operativa y no han sido ejecutadas aún, cabe realizar una extrapolación científica basada en los principios termodinámicos identificados:<br/><br/>"
        "• <b>Precipitación Diaria:</b> Sí se anticipa una superioridad conceptual de Shepard Modificado y la máscara RnoR suave (EXP_R15). Al igual que en Centroamérica, República Dominicana posee un marcado contraste barlovento/sotavento (vertiente norte húmeda por alisios vs sombra de lluvia severa en el Valle de Azua y San Juan). Sin embargo, al tratarse de un dominio insular marítimo cerrado, los métodos de distancia esférica sobre el mar (<b>Spheremap, EXP_R14</b>) y la contención de malla gruesa oceánica (<code>addCoarseGrid</code>) podrían mostrar un peso relativo aún más elevado para evitar fugas del gradiente hacia el mar.<br/><br/>"
        "• <b>Temperatura Máxima (T<sub>máx</sub>):</b> El rechazo de la Línea Base sin DEM será todavía más crítico en República Dominicana: la brecha hipsométrica entre la cota submarina en tierra de la Hoya de Enriquillo (-40 msnm, con máximas &gt;38–40 °C) y el Pico Duarte (3,087 msnm) se produce en una distancia horizontal reducida (~80 km). Sin el forzamiento determinístico del DEM en la regresión (<b>EXP_TX11</b>), las cumbres dominicanas se sobrecalentarían artificialmente con temperaturas de valle.<br/><br/>"
        "• <b>Temperatura Mínima (T<sub>mín</sub>):</b> Se anticipa una confirmación categórica de <b>EXP_TN10 (QM Empírico con NN-3D)</b>. Los valles intramontanos de Constanza (1,200 msnm) y Valle Nuevo (2,200 msnm) en la Cordillera Central dominicana son el arquetipo clásico de pozas de aire frío nocturno (<i>cold-air pooling</i>) y heladas bajo cero (&lt;0 °C). Las leyes gaussianas simétricas colapsarán allí con la misma intensidad que en Centroamérica, resultando imprescindible el modelado empírico no paramétrico acoplado a la cota vertical.",
        body_style,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("10. Referencias Bibliográficas Científicas Verificadas (21 Publicaciones Indexadas)", h2_style))
    references_data = [
        ("Amador, J. A., Alfaro, E. J., Lizano, O. G., & Magaña, V. O. (2006).",
         "<i>Atmospheric forcing of the eastern tropical Pacific: A review.</i> Prog. Oceanogr., 69(2–4), 101–142. DOI: 10.1016/j.pocean.2006.03.007",
         "Modela la interacción del forzamiento atmosférico y orografía en Centroamérica para Regression Kriging."),
        ("Barnes, S. L. (1964).",
         "<i>A technique for maximizing details in numerical weather map analysis.</i> J. Appl. Meteorol., 3(4), 396–409. DOI: 10.1175/1520-0450(1964)003<0396:ATFMDI>2.0.CO;2",
         "Fundamenta el Esquema de Barnes (BSc) para análisis objetivo continuo gaussiano en zonas costeras e insulares."),
        ("Coles, S. (2001).",
         "<i>An Introduction to Statistical Modeling of Extreme Values.</i> Springer-Verlag, London. DOI: 10.1007/978-1-4471-3675-0",
         "Sustenta la aplicación de valores extremos Gumbel para olas de calor en valles áridos del istmo."),
        ("Cressman, G. P. (1959).",
         "<i>An operational objective analysis system.</i> Mon. Weather Rev., 87(10), 367–374. DOI: 10.1175/1520-0493(1959)087<0367:AOOAS>2.0.CO;2",
         "Base teórica del método de correcciones sucesivas con radios de corte decrecientes en la guía CDT."),
        ("Daly, C., Halbleib, M., Smith, J. I., et al. (2008).",
         "<i>Physiographically sensitive mapping of temperature and precipitation.</i> Int. J. Climatol., 28(15), 2031–2064. DOI: 10.1002/joc.1688",
         "Sustenta la incorporación de pendiente, orientación (aspect) y DEM para gradientes térmicos y sombras orográficas."),
        ("Dinku, T., Thomson, M. C., Cousin, R., et al. (2018).",
         "<i>Enhancing National Climate Services (ENACTS) for development in Africa.</i> Clim. Dev., 10(7), 664–672. DOI: 10.1080/17565529.2017.1405784",
         "Documento metodológico del marco ENACTS y Climate Data Tools (CDT) para generación de mallas climáticas."),
        ("Funk, C., Peterson, P., Landsfeld, M., et al. (2015).",
         "<i>The climate hazards group infrared precipitation with stations.</i> Sci. Data, 2(1), 150066. DOI: 10.1038/sdata.2015.66",
         "Describe CHIRPS v2.0 y documenta la sobreestimación de lloviznas espurias (drizzle) que motiva la máscara RnoR."),
        ("Verdin, A., Funk, C., Peterson, P., et al. (2020).",
         "<i>Development and validation of the CHIRTS-daily temperature data set.</i> Sci. Data, 7(1), 303. DOI: 10.1038/s41597-020-00643-7",
         "Presenta el producto CHIRTS-daily y justifica el desescalado topográfico y ajuste de sesgo con estaciones."),
        ("Gudmundsson, L., Bremnes, J. B., Haugen, J. E., et al. (2012).",
         "<i>Downscaling RCM precipitation using statistical transformations.</i> Hydrol. Earth Syst. Sci., 16(9), 3383–3390. DOI: 10.5194/hess-16-3383-2012",
         "Proporciona la base matemática del Mapeo de Cuantiles paramétrico y empírico para corrección no lineal."),
        ("Gupta, H. V., Kling, H., Yilmaz, K. K., & Martinez, G. F. (2009).",
         "<i>Decomposition of the mean squared error and NSE performance measures.</i> J. Hydrol., 377(1-2), 80–91. DOI: 10.1016/j.jhydrol.2009.08.003",
         "Descomposición teórica del Kling-Gupta Efficiency (KGE) evaluando correlación, sesgo y dispersión."),
        ("Hastenrath, S. (1967).",
         "<i>Rainfall distribution and regime in Central America.</i> Arch. Meteorol. Geophys. Bioklimatol. Ser. B, 15(3), 201–241. DOI: 10.1007/BF02243853",
         "Estudio pionero sobre el contraste orográfico Pacífico-Caribe y la estructura estacional de la Canícula en Centroamérica."),
        ("Hastenrath, S. (1991).",
         "<i>Climate Dynamics of the Tropics.</i> Atmospheric Sciences Library, Vol. 8. Springer, Dordrecht. DOI: 10.1007/978-94-011-3156-8",
         "Tratado seminal sobre circulación general tropical, ZCIT, Alisios y forzamiento macroclimático en Centroamérica."),
        ("Hengl, T., Heuvelink, G. B., & Rossiter, D. G. (2007).",
         "<i>About regression-kriging: From equations to case studies.</i> Comput. Geosci., 33(10), 1301–1315. DOI: 10.1016/j.cageo.2007.05.001",
         "Formaliza el marco teórico de Regression Kriging (RK) híbrido para fusionar fondos satelitales con covariables."),
        ("Hidalgo, H. G., Alfaro, E. J., & Quesada-Montano, B. (2017).",
         "<i>Observed (1970–1999) climate variability in Central America.</i> Clim. Change, 141(1), 13–28. DOI: 10.1007/s10584-016-1786-y",
         "Caracteriza la variabilidad pluviométrica y térmica en Centroamérica y valida bases observadas de alta resolución."),
        ("Kedem, B., Chiu, L. S., & North, G. R. (1990).",
         "<i>Estimation of mean rain rate: Application to satellite observations.</i> J. Geophys. Res., 95(D2), 1965–1972. DOI: 10.1029/JD095iD02p01965",
         "Fundamenta la distribución Bernoulli-Lognormal en precipitación convectiva generada por procesos multiplicativos."),
        ("Maldonado, T., Rutgersson, A., Amador, J. A., et al. (2016).",
         "<i>Variability of the Caribbean low-level jet during boreal winter.</i> Int. J. Climatol., 36(4), 1978–1999. DOI: 10.1002/joc.4472",
         "Analiza la dinámica del CLLJ invernal y su interacción con patrones de precipitación y humedad regional."),
        ("Schultz, D. M., Bracken, W. E., & Bosart, L. F. (1998).",
         "<i>Planetary- and synoptic-scale signatures associated with Central American cold surges.</i> Mon. Weather Rev., 126(1), 5–27. DOI: 10.1175/1520-0493(1998)126<0005:PASSSA>2.0.CO;2",
         "Justifica la distribución Skew-Normal en temperatura mínima para capturar descensos asimétricos por Nortes."),
        ("Shepard, D. (1968).",
         "<i>A two-dimensional interpolation function for irregularly-spaced data.</i> Proc. 23rd ACM Nat. Conf., 517–524. DOI: 10.1145/800186.810616",
         "Fundamenta la interpolación local con polinomios de Taylor en terrenos escarpados de red irregular."),
        ("Themeßl, M. J., Gobiet, A., & Leuprecht, A. (2011).",
         "<i>Empirical-statistical downscaling and error correction of daily precipitation.</i> Int. J. Climatol., 31(10), 1530–1544. DOI: 10.1002/joc.2168",
         "Marco matemático del Mapeo de Cuantiles Empírico (ECDF) no paramétrico para regímenes pluviométricos complejos."),
        ("Willmott, C. J., Rowe, C. M., & Philpot, W. D. (1985).",
         "<i>Small-scale climate maps: A sensitivity analysis of some common assumptions.</i> Am. Cartogr., 12(1), 5–16. DOI: 10.1559/152304085783914686",
         "Fundamenta Spheremap para interpolación con distancias de círculo máximo sobre coordenadas esféricas."),
        ("WMO / CF Metadata Conventions Committee (2020).",
         "<i>NetCDF Climate and Forecast (CF) Metadata Conventions Version 1.8.</i> World Meteorological Organization.",
         "Define los estándares para nombres estándar (standard_name), unidades UDUNITS-2 y ejes en NetCDFs."),
    ]

    for auth, cit, annot in references_data:
        p_ref = Paragraph(f"• <b>{auth}</b> {cit} — <i>{annot}</i>", ref_style)
        story.append(p_ref)

    # Construir usando NumberedCanvas para dos pasadas de numeración y encabezados
    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"[OK] Documento PDF Vertical generado exitosamente en: {output_pdf}")

    if duplicate_path:
        dup_pdf = Path(duplicate_path).resolve()
        dup_pdf.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy2(output_pdf, dup_pdf)
        print(f"[OK] Copia sincronizada generada en: {dup_pdf}")

    return output_pdf


if __name__ == "__main__":
    generate_experiments_pdf()
