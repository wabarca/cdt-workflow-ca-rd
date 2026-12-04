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
    story.append(Paragraph("GUÍA DE REFERENCIA Y MATRIZ DE EXPERIMENTOS DE FUSIÓN CLIMÁTICA CON CDT (1991–2020)", title_style))
    story.append(Paragraph("Proyecto: “Escenarios de Cambio Climático de Alta Resolución en Centroamérica y el Caribe” — <b>Fase Centroamérica</b>", subtitle_style))
    story.append(Paragraph("<b>Grupo de Trabajo Regional de Escenarios de Cambio Climático de Centroamérica y el Caribe</b>", org_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=SECONDARY, spaceBefore=0, spaceAfter=4))

    # Caja de advertencia de alcance geográfico
    t_scope = Table([[
        Paragraph(
            "<b>NOTA DE ALCANCE GEOGRÁFICO REGIONAL:</b> Los diseños experimentales, parametrizaciones y protocolos de validación documentados en la presente guía corresponden <b>estrictamente al dominio de Centroamérica</b> (Guatemala, Belice, El Salvador, Honduras, Nicaragua, Costa Rica y Panamá), configurados para su evaluación frente a su red de estaciones meteorológicas de superficie. Las simulaciones análogas para <b>República Dominicana</b> corresponden a la siguiente etapa de ejecución operativa y no forman parte de este conjunto de cómputo.",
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

    story.append(Paragraph("1. Justificación Científica y Alcance de la Matriz Experimental", h1_style))
    story.append(Paragraph(
        "Los conjuntos de datos climáticos satelitales y de reanálisis global presentan discrepancias sistemáticas e importantes con respecto a la realidad observada en superficie en regiones tropicales complejas."
        "<br/><br/>"
        "<b>Objetivo de la Guía:</b> Documentar de forma estructurada la matriz de <b>58 configuraciones experimentales (1991–2020)</b> —compuesta por <b>4 controles de referencia sobre la malla satelital original sin corregir [<code>EXP_R00</code> CHIRPS v2.0, <code>EXP_R00_v3</code> CHIRPS v3.0, <code>EXP_TX00</code> CHIRTS Tmax, <code>EXP_TN00</code> CHIRTS Tmin]</b> más <b>54 experimentos controlados en CDT</b> (15 de Precipitación con CHIRPS v2.0, 15 de Precipitación con CHIRPS v3.0, 12 de Tmax y 12 de Tmin)— para identificar con precisión cada experimento, sus parametrizaciones paso a paso y las métricas empleadas en su evaluación.",
        body_style,
    ))
    story.append(Spacer(1, 3))

    story.append(Paragraph("2. Glosario de Siglas y Acrónimos Técnicos", h1_style))
    th_glo = [Paragraph("Sigla / Acrónimo", th_style), Paragraph("Nombre Completo", th_style), Paragraph("Definición y Rol en los Experimentos", th_style)]
    rows_glo = [
        [Paragraph("<b>CDT</b>", td_bold), Paragraph("Climate Data Tools (IRI Columbia)", td_style), Paragraph("Paquete R para control de calidad, homogeneización, corrección de sesgo, desescalado y fusión espacial.", td_style)],
        [Paragraph("<b>CHIRPS / CHIRTS</b>", td_bold), Paragraph("CHG Infrared Precipitation / Temp. with Stations", td_style), Paragraph("Bases satelitales cuasi-globales a 0.05° (~5.5 km) de precipitación (v2.0 y v3.0) y temperatura diaria (CHIRTS-ERA5).", td_style)],
        [Paragraph("<b>DEM SRTM</b>", td_bold), Paragraph("Shuttle Radar Topography Mission (90 m)", td_style), Paragraph("Modelo Digital de Elevación (0.05° y 0.01°) con pendiente y orientación (<i>Aspect</i>) para gradientes térmicos y orografía.", td_style)],
        [Paragraph("<b>SBA / RK / OKR</b>", td_bold), Paragraph("Simple Bias Adj. / Regression &amp; Ordinary Kriging", td_style), Paragraph("SBA interpola residuos; RK acopla regresión lineal con covariables topográficas; OKR aplica Kriging puntual o por bloques (<code>use_block</code>).", td_style)],
        [Paragraph("<b>BSc / CSc</b>", td_bold), Paragraph("Barnes Scheme / Cressman Scheme", td_style), Paragraph("Análisis objetivo: Barnes aplica decaimiento gaussiano continuo; Cressman usa radios de corte esféricos decrecientes.", td_style)],
        [Paragraph("<b>IDW / Shepard / Spheremap</b>", td_bold), Paragraph("Interpoladores Espaciales Determinísticos", td_style), Paragraph("IDW (inverso de distancia), Shepard Modificado (apantallamiento angular y derivadas de Taylor) y Spheremap (gran círculo esférico).", td_style)],
        [Paragraph("<b>NN-3D / RnoR / GLM</b>", td_bold), Paragraph("Nearest Neighbor 3D / Rain-No-Rain (Logit GLM)", td_style), Paragraph("NN-3D pondera distancia horizontal y cota altimétrica (&Delta;<i>z</i>). RnoR usa un Modelo Lineal Generalizado (GLM) para filtrar lloviznas espurias.", td_style)],
        [Paragraph("<b>mbvar / mbmon</b>", td_bold), Paragraph("Multiplicative Bias (Móvil / Mensual)", td_style), Paragraph("Cálculo de sesgo multiplicativo con ventana móvil (&plusmn;5 d, media o mediana) o mensual climatológico fijo (<code>mbmon</code>).", td_style)],
        [Paragraph("<b>QM / qmdist / qmecdf</b>", td_bold), Paragraph("Quantile Mapping (Paramétrico / Empírico)", td_style), Paragraph("Mapeo de cuantiles paramétrico (<code>qmdist</code>: Bernoulli-Gamma/Weibull, Normal, Skew-Normal, Gumbel) o no paramétrico (<code>qmecdf</code>).", td_style)],
        [Paragraph("<b>CLLJ / ZCIT</b>", td_bold), Paragraph("Caribbean Low-Level Jet / Intertropical Conv. Zone", td_style), Paragraph("Forzamientos sinópticos regionales que modulan el contraste orográfico Pacífico–Caribe y la Canícula.", td_style)],
        [Paragraph("<b>NetCDF / CF-1.8</b>", td_bold), Paragraph("Network Common Data Form (CF Metadata v1.8)", td_style), Paragraph("Formato matricial estandarizado para grillas diarias (10,958 días) bajo convenciones WMO/UDUNITS-2.", td_style)],
        [Paragraph("<b>Métricas de Evaluación</b>", td_bold), Paragraph("Continuas, Distribución y Categóricas", td_style), Paragraph("<b>Extendidas:</b> KGE, r, R², RMSE, MAE, PBIAS, GSS, POD, FAR, FBI, ETS, HSS. <b>Simples:</b> Mean/Var/Std/P10/P90/P95/Wet Days Bias, Spearman &rho;.", td_style)],
    ]
    t_glo = Table([th_glo] + rows_glo, colWidths=[1.05 * inch, 2.25 * inch, 4.20 * inch])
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
    story.append(Paragraph("4. Protocolo de Evaluación: Validación Cruzada Independiente (Holdout), Control EXP_00 y Estadísticos (Simple y Extendido)", h1_style))
    story.append(Paragraph(
        "<b>Mecanismo de Evaluación Ciega (Holdout Validation) y Controles de Malla Sin Corregir (<code>EXP_00</code>):</b> Para garantizar una evaluación estrictamente independiente e insesgada, el orquestador (<code>launcher/station_manager.py</code>) separa la red centroamericana (266 estaciones) en: "
        "<b>(1) Subconjunto de Entrenamiento (237 estaciones, ~89%)</b>, ingresado a CDT; y "
        "<b>(2) Subconjunto de Validación Ciega (29 estaciones retenidas, ~11%)</b>, completamente excluido de CDT. "
        "Adicionalmente, mediante <code>launcher/evaluate_raw_baseline.py</code> se evalúan los <b>4 Experimentos Control <code>EXP_00</code> (<code>EXP_R00_Raw_CHIRPS</code>, <code>EXP_R00_Raw_CHIRPS_v3</code>, <code>EXP_TX00_Raw_CHIRTS</code> y <code>EXP_TN00_Raw_CHIRTS</code>)</b>, que extraen directamente <i>point-to-pixel</i> la serie 1991–2020 (10,958 días) sobre la <b>malla satelital/reanálisis original a 0.05° sin ajuste ni estaciones</b> frente a las mismas 29 estaciones <i>holdout</i>.",
        body_style,
    ))
    story.append(Spacer(1, 1))

    story.append(Paragraph("4.1. Métricas Continuas y de Distribución (Tableros Extendido y Simple)", h2_style))
    th_val_c = [
        Paragraph("Métrica", th_val),
        Paragraph("Ecuación / Definición Matemática", th_val),
        Paragraph("Qué Cuantifica y Rango Óptimo", th_val),
        Paragraph("Interpretación y Uso en Tableros", th_val),
    ]
    rows_val_c = [
        [
            Paragraph("<b>KGE</b><br/><i>Kling-Gupta Efficiency</i><br/>(Extendido)", td_val_bold),
            render_latex_math([r'$KGE = 1 - \sqrt{(r - 1)^2 + (\beta - 1)^2 + (\gamma - 1)^2}$',
                               r'$\beta = \frac{\mu_S}{\mu_O}, \quad \gamma = \frac{\sigma_S/\mu_S}{\sigma_O/\mu_O}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Descompone el error en 3 ejes: dinámica temporal (<i>r</i>), sesgo de volumen (&beta;) y dispersión relativa (&gamma;).<br/><b>Rango:</b> (&minus;&infin;, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Métrica multiobjetivo (Extendido):</b> Equilibra dinámica sinóptica, conservación de masa y dispersión evitando modelos que alisan la varianza.", td_val),
        ],
        [
            Paragraph("<b>r / &rho; / R²</b><br/><i>Pearson, Spearman y Determ.</i><br/>(Extendido y Simple)", td_val_bold),
            render_latex_math([r'$r = \frac{\mathrm{Cov}(S, O)}{\sigma_S \sigma_O}, \quad R^2 = r^2$',
                               r'$\rho = \mathrm{Pearson}(\mathrm{rank}(S), \mathrm{rank}(O))$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Sincronía temporal lineal (<i>r</i>), varianza explicada (<i>R²</i>) y concordancia monótona de rangos (<i>&rho;</i>).<br/><b>Rango:</b> [&minus;1, 1] / [0, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Sincronía de eventos:</b> <i>r</i> y <i>R²</i> (Extendido) miden linealidad; <i>&rho;</i> (Simple) es robusto ante valores atípicos extremos en lluvia.", td_val),
        ],
        [
            Paragraph("<b>RMSE / MAE</b><br/><i>Errores Cuadrático y Absoluto</i><br/>(Extendido y Simple)", td_val_bold),
            render_latex_math([r'$RMSE = \sqrt{\frac{1}{N} \sum_{i=1}^N (S_i - O_i)^2}$',
                               r'$MAE = \frac{1}{N} \sum_{i=1}^N |S_i - O_i|$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Magnitud cuadrática (RMSE) y lineal (MAE) del error en unidades físicas (mm o &deg;C).<br/><b>Rango:</b> [0, &infin;). <b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Precisión diaria:</b> RMSE penaliza errores extremos (tormentas, olas de calor); MAE refleja el error típico diario sin sesgo por <i>outliers</i>.", td_val),
        ],
        [
            Paragraph("<b>PBIAS / Mean Bias</b><br/><i>Sesgo Porcentual y Medio</i><br/>(Extendido y Simple)", td_val_bold),
            render_latex_math([r'$PBIAS = \left[ \frac{\sum (S_i - O_i)}{\sum O_i} \right] \times 100\%$',
                               r'$\mathrm{Mean\ Bias} = \bar{S} - \bar{O}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Desviación porcentual acumulada (PBIAS, Extendido) y diferencia media absoluta en mm o &deg;C (Mean Bias, Simple).<br/><b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Balance hídrico y térmico:</b> Cuantifica déficit (&minus;) o superávit (+) neto en volumen acumulado o temperatura media.", td_val),
        ],
        [
            Paragraph("<b>Var / Std / Percentil Bias</b><br/><i>Dispersión y Colas (P10, P90, P95)</i><br/>(Dashboard Simple)", td_val_bold),
            render_latex_math([r'$\Delta\sigma^2 = \sigma_S^2 - \sigma_O^2, \quad \Delta\sigma = \sigma_S - \sigma_O$',
                               r'$\Delta P_k = Q_k(S) - Q_k(O),\; k \in \{10, 90, 95\}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Diferencia en varianza, desviación estándar y cuantiles extremos (P10 frío/seco; P90 y P95 cálido/lluvioso).<br/><b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Fidelidad distribucional (Simple):</b> Evalúa si el esquema preserva la amplitud climática diaria y los extremos superiores e inferiores.", td_val),
        ],
        [
            Paragraph("<b>Wet Days Bias</b><br/><i>Sesgo Días Húmedos (&ge;1 mm)</i><br/>(Dashboard Simple, Lluvia)", td_val_bold),
            render_latex_math(r'$\Delta D_{\mathrm{wet}} = \sum_{i=1}^N \mathbf{1}(S_i \geq 1) - \sum_{i=1}^N \mathbf{1}(O_i \geq 1)$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Diferencia en el conteo total de días con precipitación &ge; 1.0 mm/día.<br/><b>Rango:</b> (&minus;N, N). <b>Óptimo: 0 días</b>.", td_val),
            Paragraph("<b>Control de frecuencia húmeda (Simple):</b> Detecta exceso de lloviznas espurias (+) o truncamiento seco excesivo (&minus;) en la Canícula.", td_val),
        ],
        [
            Paragraph("<b>GSS</b><br/><i>Global Skill Score</i><br/>(Índice Compuesto)", td_val_bold),
            render_latex_math([r'$\mathrm{GSS}_{\mathrm{rain}} = 0.35\,\mathrm{KGE} + 0.25\,r + 0.20\,\mathrm{ETS} + 0.20\,S_{\mathrm{pbias}}$',
                               r'$\mathrm{GSS}_{\mathrm{temp}} = 0.40\,\mathrm{KGE} + 0.30\,r + 0.15\,S_{\mathrm{nrmse}} + 0.15\,S_{\mathrm{pbias}}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Índice sintético multicriterio ponderado entre dinámica, precisión, sesgo y detección.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Criterio compuesto:</b> Evita la sobreoptimización de una métrica aislada; el tablero Simple añade perfiles configurables por usuario.", td_val),
        ],
    ]
    t_val_c = Table([th_val_c] + rows_val_c, colWidths=[0.95 * inch, 2.35 * inch, 2.05 * inch, 2.15 * inch])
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

    story.append(Paragraph("4.2. Métricas Categóricas y Detección de Lluvia (&ge; 1.0 mm/día — Tablero Extendido)", h2_style))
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
            Paragraph("Fracción de días lluviosos observados que fueron detectados.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Sensibilidad de lluvia:</b> Mide la eficacia del satélite fusionado para captar precipitación real sin omitir eventos significativos.", td_val),
        ],
        [
            Paragraph("<b>FAR</b><br/><i>False Alarm Ratio</i>", td_val_bold),
            render_latex_math(r'$FAR = \frac{b}{a + b}$', max_w_pt=168.0, max_h_pt=18.0),
            Paragraph("Fracción de lluvia simulada que resultó ser día seco en superficie.<br/><b>Rango:</b> [0, 1]. <b>Óptimo: 0.0</b>.", td_val),
            Paragraph("<b>Control de lloviznas espurias:</b> Cuantifica la persistencia del efecto <i>drizzle</i> y falsa lluvia; clave para validar la máscara RnoR.", td_val),
        ],
        [
            Paragraph("<b>FBI</b><br/><i>Frequency Bias Index</i>", td_val_bold),
            render_latex_math(r'$FBI = \frac{a + b}{a + c}$', max_w_pt=168.0, max_h_pt=18.0),
            Paragraph("Razón entre frecuencia de días húmedos simulados y observados.<br/><b>Rango:</b> [0, &infin;). <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Sesgo de ocurrencia:</b> FBI &gt; 1 indica sobreestimación de días con lluvia; FBI &lt; 1 indica subestimación de ocurrencia.", td_val),
        ],
        [
            Paragraph("<b>ETS</b><br/><i>Equitable Threat Score</i><br/>(Gilbert Skill Score)", td_val_bold),
            render_latex_math([r'$ETS = \frac{a - a_r}{a + b + c - a_r}$',
                               r'$a_r = \frac{(a+b)(a+c)}{n}$'], max_w_pt=168.0, max_h_pt=24.0),
            Paragraph("Detección equitativa penalizando falsas alarmas y fallos, descontando aciertos fortuitos.<br/><b>Rango:</b> [&minus;1/3, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Destreza sobre el azar:</b> Excluye aciertos fortuitos por probabilidad climatológica; ETS &gt; 0 certifica habilidad predictiva real.", td_val),
        ],
        [
            Paragraph("<b>HSS</b><br/><i>Heidke Skill Score</i>", td_val_bold),
            render_latex_math(r'$HSS = \frac{2(ad - bc)}{(a+c)(c+d) + (a+b)(b+d)}$', max_w_pt=168.0, max_h_pt=19.0),
            Paragraph("Exactitud de clasificación binaria (lluvia / no-lluvia) relativa al azar.<br/><b>Rango:</b> (&minus;&infin;, 1]. <b>Óptimo: 1.0</b>.", td_val),
            Paragraph("<b>Habilidad categórica global:</b> Evalúa conjuntamente el acierto en días secos (rachas en Corredor Seco) y días húmedos.", td_val),
        ],
    ]
    t_val_k = Table([th_val_k] + rows_val_k, colWidths=[0.95 * inch, 2.35 * inch, 2.05 * inch, 2.15 * inch])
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
            Paragraph("<b>Referencia Base (Malla Original Sin Corregir):</b> Línea cero de referencia de CHIRPS v2.0 crudo sin ajuste de sesgo ni fusión con estaciones (nomenclatura paralela <code>EXP-R00_v3</code> para CHIRPS v3.0).", td_sm),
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
    story.append(Paragraph("5.2. Suite A: Precipitación Diaria — Fase 2 (Optimización Dirigida)", h1_style))
    story.append(Paragraph(
        "La Fase 2 formuló 5 configuraciones de refinamiento dirigidas a evaluar el estimador de sesgo (mediana robusta), el confinamiento radial orográfico, el mapeo de cuantiles empírico no paramétrico y la transición suave de lluvia (las configuraciones <code>EXP-R01</code> a <code>EXP-R15</code> se replican de forma idéntica para <b>CHIRPS v3.0</b> con sufijo <code>_v3</code>):",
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
            Paragraph("<b>EXP-R11</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• <b>mulBiasFunction: 'median' (Mediana robusta)</b><br/>• <b>addCoarseGrid: true (res 1.0°)</b><br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Ajuste con mediana robusta sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (1.5°)<br/>• RnoR: Activada (Logit GLM)<br/>• <b>addCoarseGrid: true (1.0°)</b>", td_sm),
            Paragraph("<b>Mediana Robusta + Malla Gruesa Costera:</b> La mediana atenúa el impacto de tormentas aisladas en los coeficientes de sesgo, mientras Shepard Modificado evita artefactos de 'ojos de buey' y <code>addCoarseGrid</code> estabiliza bordes costeros.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R12</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• mulBiasFunction: 'median'<br/>• <b>Interp: IDW local (radio 0.9° ~100 km, nmin=3, nmax=8)</b>", td_sm),
            Paragraph("• Ajuste con aislamiento transcordillera<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala local</b> (3 pasadas: 1.0°, 0.67°, 0.33°)<br/>• <b>Interp: Shepard local (0.9°, nmin=3, nmax=8)</b><br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Confinamiento Radial Transcordillera:</b> Acota el radio de búsqueda a 0.9° (~100 km) para evitar el trasvase de información entre vertientes Caribe y Pacífico a través de la divisoria continental.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R13</b>", td_sm_bold),
            Paragraph("• Método: <b>Quantile Mapping Empírico (<code>qmecdf</code>)</b><br/>• Ajuste no-paramétrico cuantil a cuantil libre de distribución<br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Mapeo cuantil empírico sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (1.5°)<br/>• RnoR: Activada (Logit GLM)", td_sm),
            Paragraph("<b>Quantile Mapping No-Paramétrico (eCDF):</b> Evita la rigidez de distribuciones teóricas paramétricas (Gamma/Weibull), modelando eventos extremos directamente a partir de la curva acumulada empírica observada.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R14</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• mulBiasFunction: 'median'<br/>• addCoarseGrid: true (1.0°)<br/>• Interp: IDW (1.5°)", td_sm),
            Paragraph("• Ajuste esférico sobre grillas CHIRPS<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Interp: Spheremap (Gran Círculo 1.5°)</b><br/>• RnoR: Activada (Logit GLM)<br/>• addCoarseGrid: true", td_sm),
            Paragraph("<b>Spheremap con Mediana y Malla Gruesa:</b> Acopla la métrica de distancia de gran círculo sobre la curvatura terrestre real con estimador robusto de mediana y contención gruesa en costas del Pacífico y Caribe.", td_sm),
        ],
        [
            Paragraph("<b>EXP-R15</b>", td_sm_bold),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• <b>mulBiasFunction: 'mean'</b><br/>• Interp: IDW (radio 1.2°, nmin=4, nmax=10)", td_sm),
            Paragraph("• Ajuste multiplicativo sobre grillas CHIRPS 1991–2020<br/>• Salida: <code>rr_adj_*.nc</code>", td_sm),
            Paragraph("• Método: <b>SBA multiescala</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• Interp: Shepard Modificado (radio 1.2°)<br/>• <b>RnoR: Activada con RnoRCutOff = 2 (Suave)</b>", td_sm),
            Paragraph("<b>Transición Continua Suave (RnoR CutOff=2):</b> Sustituye el corte binario rígido por una transición suave entre 0.1 y 1.0 mm, preservando lluvias ligeras reales con interpolación de Shepard Modificado.", td_sm),
        ],
    ]
    t_table_r2 = Table([th_r2] + rows_r2, colWidths=[0.65 * inch, 1.65 * inch, 1.20 * inch, 1.80 * inch, 2.20 * inch])
    t_table_r2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SECONDARY),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_r2)
    story.append(Spacer(1, 3))

    story.append(Paragraph("5.3. Criterios de Admisibilidad Física y Limitaciones de Esquemas Baseline / IDW", h2_style))
    story.append(Paragraph(
        "<b>1. La Paradoja de la Validación Cruzada y Artefactos de 'Ojos de Buey' (Bull's-Eyes) en IDW:</b> En redes de estaciones con muestreo irregular y agrupado en valles (<i>clustered networks</i>), las métricas puntuales en estaciones <i>holdout</i> no detectan los artefactos que el interpolador introduce en el espacio inter-estación (Daly, 2006; Hofstra et al., 2008). Los esquemas basados en interpolación <b>IDW isotrópica</b> (<i>w<sub>i</sub> = d<sub>i</sub><sup>-2</sup></i>, como <code>EXP_R01</code> y <code>EXP_R02</code>) imponen derivada nula sobre cada estación (&nabla;<i>Z</i>(<b>x</b><sub>i</sub>) = 0) y carecen de desagrupamiento direccional (<i>declustering</i>), generando <b>anillos concéntricos de 'ojo de buey'</b> alrededor de los pluviómetros (Shepard, 1968; Willmott et al., 1985). Por ello, los esquemas <i>Baseline</i> e <i>IDW</i> puros se mantienen únicamente como referencias metodológicas y no para producción operacional. Al introducir apantallamiento angular <i>s<sub>i</sub> = &Sigma; d<sub>j</sub><sup>-p</sup>(1 - cos &theta;<sub>ij</sub>)</i> y derivadas direccionales de Taylor (<code>Shepard Modificado</code> y <code>Spheremap</code>), se suprimen estos halos radiales.<br/>"
        "<b>2. Consideraciones Físicas sobre Cressman (EXP_R07) y Regression Kriging (EXP_R05, EXP_R10):</b> En el esquema Cressman de la guía CDT (<code>EXP_R07</code>), el radio final reducido de 0.25° puede generar manchas circulares aisladas alrededor de estaciones puntuales. Asimismo, los modelos <code>RK</code> con regresión lineal diaria contra el DEM (<code>EXP_R05</code>, <code>EXP_R10</code>) asumen una relación monótona con la elevación, mientras que en el trópico centroamericano el máximo pluviométrico suele ocurrir a media ladera (800–1,800 msnm) y disminuir hacia las cumbres altas (Hastenrath, 1967).<br/>"
        "<b>3. Suite Paralela CHIRPS v3.0:</b> Todas las configuraciones de precipitación (<code>EXP_R00_v3</code> y <code>EXP_R01_v3</code> a <code>EXP_R15_v3</code>) emplean exactamente las mismas parametrizaciones de las Tablas 5.1 y 5.2 sobre el producto satelital CHIRPS v3.0.",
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
            Paragraph("<b>Referencia Base Diurna (Malla Sin Corregir):</b> Línea cero de referencia del producto CHIRTS-ERA5 Tmax original sin desescalado DEM ni ajuste con estaciones.", td_xs),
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
    story.append(Paragraph("6.2. Suite B: Temperatura Máxima Diurna — Fase 2 (Optimización Dirigida)", h1_style))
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
            Paragraph("<b>EXP-TX11</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmax_down_*.nc</code>", td_xs),
            Paragraph("• Método: <code>mbvar</code> (&plusmn;5 d)<br/>• Interp: IDW (3.5°, nmin=4, nmax=12)", td_xs),
            Paragraph("• Ajuste proporcional sobre grillas desescaladas.<br/>Salida: <code>tmax_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Lat + Lon</b><br/>• <b>Residuos: Barnes Gaussiano Continuo (2.0°)</b>", td_xs),
            Paragraph("<b>Híbrido Determinista-Gaussiano:</b> Descompone el campo diurno en tendencia orográfica con DEM y coordenadas, filtrando los residuos con Barnes para producir isotermas suaves sin saltos.", td_xs),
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
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tx2)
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
            Paragraph("<b>Referencia Base Nocturna (Malla Sin Corregir):</b> Línea cero de referencia del producto CHIRTS-ERA5 Tmin original sin desescalado DEM ni ajuste con estaciones.", td_xs),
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
    story.append(Paragraph("7.2. Suite C: Temperatura Mínima Nocturna — Fase 2 (Optimización Dirigida)", h1_style))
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
            Paragraph("<b>EXP-TN10</b>", td_xs_bold),
            Paragraph("<b>[P1-P2]</b> Bilineal con DEM SRTM.<br/>Salida: <code>tmin_down_*.nc</code>", td_xs),
            Paragraph("• Método: <b>Quantile Mapping Empírico (<code>qmecdf</code>)</b><br/>• Interp: NN-3D (&Delta;<i>z</i>, 3.5°)", td_xs),
            Paragraph("• Mapeo cuantil no paramétrico en cola fría.<br/>Salida: <code>tmin_adj_*.nc</code>", td_xs),
            Paragraph("• Método: <b>RK</b> (3 pasadas: 1.0°, 0.75°, 0.5°)<br/>• <b>Covariables: DEM + Pendiente</b><br/>• Interp: IDW (2.0°)", td_xs),
            Paragraph("<b>QM Empírico con Control Altimétrico y Pendiente:</b> Captura heladas y caídas nocturnas directamente sobre la curva empírica observada celda por celda acoplada a regresión topográfica con DEM y pendiente.", td_xs),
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
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.0),
    ]))
    story.append(t_table_tn2)
    story.append(PageBreak())

    # =========================================================================
    # PÁGINA 9: GRILLAS, HARDWARE Y RENDIMIENTO (92H 24M TOTAL)
    # =========================================================================
    story.append(Paragraph("8. Configuración Espacial, Recursos de Cómputo y Tiempos de Ejecución", h1_style))
    story.append(Paragraph(
        "• <b>Opciones de Grilla en CDT (<code>grid$from</code>):</b> <b><code>from: \"data\"</code></b> (Grilla nativa satelital 0.05° ~5.5 km) garantiza <b>coincidencia geométrica 1:1</b> con CHIRPS crudo en <code>EXP-R01</code> a <code>EXP-R06</code> y <code>EXP-R08</code> a <code>EXP-R10</code>, permitiendo diferencias directas píxel a píxel (&Delta; = Corregido - Original). <b><code>from: \"ncdf\"</code></b> (DEM SRTM 0.01° ~1.1 km) es <b>obligatorio</b> en Desescalado de Temperatura (<code>Downscaling Data</code>) para proyectar el gradiente adiabático (&part;<i>T</i>/&part;<i>z</i> &approx; -6.5 °C/km) a cumbres &gt;3,000 m (Tajumulco, Chirripó) y valles, y en <code>EXP-R07</code> (RK Orográfico).<br/><br/>"
        "• <b>Recorte con Shapefile (<i>Blanking</i>) y Buffer de 15 km (<code>Buffer_15km_todo_AC.shp</code>):</b> Para una celda de 0.05° (diagonal = 7.73 km), el shapefile emplea un <b>buffer de 15 km (~3 celdas)</b> alrededor de la línea de costa, evitando pérdidas en costas oblicuas y asegurando cobertura completa de islas (Roatán, Guanaja, Coiba, Perlas, Ometepe), golfos y cuencas binacionales.",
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

    story.append(Paragraph("8.2. Tiempos de Cómputo Reales Medidos (18 Núcleos en Linux Ubuntu, Total: 116h 49m)", h2_style))
    story.append(Paragraph(
        "Las 4 suites de experimentos en CDT (54 corridas totales) se ejecutaron de manera íntegra sobre la serie climatológica completa 1991–2020 (10,958 días cada una), acumulando un total de <b>116 horas 49 minutos de cómputo ininterrumpido</b> (4.87 días continuos) según los registros de ejecución (<code>manifest.json</code>):",
        body_style,
    ))
    story.append(Spacer(1, 2))

    th_tm = [Paragraph("Suite de Experimentos", th_style), Paragraph("Número de Exp. y Métodos Clave", th_style), Paragraph("Tiempo Real Transcurrido", th_style), Paragraph("Memoria RAM", th_style)]
    rows_tm = [
        [Paragraph("<b>Precipitación (CHIRPS v2.0)</b>", td_bold), Paragraph("<b>15 Experimentos (EXP-R01 a EXP-R15):</b> IDW, OKR Bloques, RK, Barnes, Cressman, Shepard, Spheremap, QM eCDF", td_style), Paragraph("<b>41 horas 04 minutos</b><br/><font size=6.5 color='#64748B'>(2.74 h promedio por exp.)</font>", td_style), Paragraph("~2.5–4.5 GB", td_style)],
        [Paragraph("<b>Precipitación (CHIRPS v3.0)</b>", td_bold), Paragraph("<b>15 Experimentos (EXP-R01_v3 a EXP-R15_v3):</b> Matriz paralela completa sobre CHIRPS v3.0", td_style), Paragraph("<b>42 horas 10 minutos</b><br/><font size=6.5 color='#64748B'>(2.81 h promedio por exp.)</font>", td_style), Paragraph("~2.5–4.5 GB", td_style)],
        [Paragraph("<b>Temperatura Máxima (Tmax)</b>", td_bold), Paragraph("<b>12 Experimentos (EXP-TX01 a EXP-TX12):</b> RK Barnes Híbrido, QM ECDF, NN-3D, IDW, Gumbel, Skew-Normal, Cressman", td_style), Paragraph("<b>17 horas 30 minutos</b><br/><font size=6.5 color='#64748B'>(1.46 h promedio por exp.)</font>", td_style), Paragraph("~3.5–4.6 GB", td_style)],
        [Paragraph("<b>Temperatura Mínima (Tmin)</b>", td_bold), Paragraph("<b>12 Experimentos (EXP-TN01 a EXP-TN12):</b> QM ECDF NN-3D, RK Barnes Híbrido, NN-3D Inversiones, IDW, Gumbel, Cressman", td_style), Paragraph("<b>16 horas 03 minutos</b><br/><font size=6.5 color='#64748B'>(1.34 h promedio por exp.)</font>", td_style), Paragraph("~3.5–4.6 GB", td_style)],
        [Paragraph("<b>TOTAL BATERÍA COMPLETA</b>", td_bold), Paragraph("<b>54 Experimentos CDT (30 Precipitación + 12 Tmax + 12 Tmin) + 4 Controles EXP-*00</b>", td_bold), Paragraph("<b>116 horas 49 minutos</b><br/><font size=6.5 color='#64748B'><b>(4.87 días de cómputo paralelo)</b></font>", td_bold), Paragraph("<b>Máx. 4.6 GB (&lt; 15%)</b>", td_bold)],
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
