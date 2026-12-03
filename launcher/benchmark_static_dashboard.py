"""
CDT 8.0 - Static Benchmark Dashboard Generator
Generates a clean, ultra-reliable static HTML dashboard with Light Theme,
Data-First sortable tables, and high-resolution (300 DPI) embedded scientific figures for Central America.
"""

from pathlib import Path
from typing import Dict, List, Optional, Any
import datetime
import json
import re
import pandas as pd
import markdown
from jinja2 import Template


def load_and_render_methodology_doc() -> str:
    """Loads docs/12_metodologia_evaluacion_metricas_y_validacion.md and converts it to HTML with protected LaTeX math."""
    md_path = Path("docs/12_metodologia_evaluacion_metricas_y_validacion.md")
    if not md_path.exists():
        return "<p class='text-slate-500 italic'>Documento 12 no encontrado en la ruta esperada.</p>"

    md_text = md_path.read_text(encoding="utf-8")

    math_blocks = {}
    def repl_display(m):
        k = f"MATHBLOCKDISPLAY{len(math_blocks)}X"
        math_blocks[k] = m.group(0)
        return k

    def repl_inline(m):
        k = f"MATHBLOCKINLINE{len(math_blocks)}X"
        math_blocks[k] = m.group(0)
        return k

    # Protect $$ ... $$ display math
    text_stash = re.sub(r"\$\$[\s\S]*?\$\$", repl_display, md_text)
    # Protect $ ... $ inline math
    text_stash = re.sub(r"(?<!\$)\$(?!\$)((?:\\.|[^$\\])+?)\$(?!\$)", repl_inline, text_stash)

    # Protect mermaid flowchart blocks
    mermaid_blocks = {}
    def repl_mermaid(m):
        k = f"MERMAIDBLOCK{len(mermaid_blocks)}X"
        mermaid_blocks[k] = f'<div class="mermaid flex justify-center my-4 bg-slate-50 p-4 rounded-xl border border-slate-200 shadow-sm">{m.group(1)}</div>'
        return k

    text_stash = re.sub(r'```mermaid\s*([\s\S]*?)```', repl_mermaid, text_stash)

    # Convert markdown to html
    html = markdown.markdown(text_stash, extensions=["tables", "fenced_code"])

    # Restore math and mermaid blocks
    for k, orig in math_blocks.items():
        html = html.replace(k, orig)

    for k, orig in mermaid_blocks.items():
        html = html.replace(k, orig)

    return html


def generate_static_html_dashboard(
    df_ranked: pd.DataFrame,
    figures_map: Dict[str, Dict[str, str]],
    comparison_figures: Dict[str, str],
    output_html_path: Path | str,
    df_stations: Optional[pd.DataFrame] = None
) -> str:
    """Renders the self-contained static HTML dashboard with Light Theme."""
    out_p = Path(output_html_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    # Filter by variable
    df_rain = df_ranked[df_ranked["variable"] == "rainfall"].sort_values("rank", ascending=True) if not df_ranked.empty else pd.DataFrame()
    df_rain_v3 = df_ranked[df_ranked["variable"] == "rainfall_v3"].sort_values("rank", ascending=True) if not df_ranked.empty and "rainfall_v3" in df_ranked["variable"].values else pd.DataFrame()
    df_tmax = df_ranked[df_ranked["variable"] == "tmax"].sort_values("rank", ascending=True) if not df_ranked.empty else pd.DataFrame()
    df_tmin = df_ranked[df_ranked["variable"] == "tmin"].sort_values("rank", ascending=True) if not df_ranked.empty else pd.DataFrame()

    win_rain = df_rain[df_rain["is_winner"]].iloc[0].to_dict() if not df_rain.empty and not df_rain[df_rain["is_winner"]].empty else (df_rain.iloc[0].to_dict() if not df_rain.empty else {})
    win_rain_v3 = df_rain_v3[df_rain_v3["is_winner"]].iloc[0].to_dict() if not df_rain_v3.empty and not df_rain_v3[df_rain_v3["is_winner"]].empty else (df_rain_v3.iloc[0].to_dict() if not df_rain_v3.empty else {})
    win_tmax = df_tmax[df_tmax["is_winner"]].iloc[0].to_dict() if not df_tmax.empty and not df_tmax[df_tmax["is_winner"]].empty else (df_tmax.iloc[0].to_dict() if not df_tmax.empty else {})
    win_tmin = df_tmin[df_tmin["is_winner"]].iloc[0].to_dict() if not df_tmin.empty and not df_tmin[df_tmin["is_winner"]].empty else (df_tmin.iloc[0].to_dict() if not df_tmin.empty else {})

    # Calculate delta KGE vs raw control for all rows
    def enrich_deltas(df_sub):
        if df_sub.empty:
            return []
        ctrl_rows = df_sub[df_sub["experiment_id"].str.contains(r"00|Raw", regex=True)]
        raw_kge = ctrl_rows["kge"].values[0] if not ctrl_rows.empty else df_sub["kge"].min()
        raw_rmse = ctrl_rows["rmse"].values[0] if not ctrl_rows.empty else df_sub["rmse"].max()

        records = []
        for r in df_sub.to_dict(orient="records"):
            delta_k = r.get("kge", 0.0) - raw_kge
            pct_gain = (delta_k / abs(raw_kge) * 100.0) if abs(raw_kge) > 1e-6 else 0.0
            r["delta_kge_raw"] = delta_k
            r["pct_kge_gain"] = pct_gain
            r["raw_rmse_diff"] = r.get("rmse", 0.0) - raw_rmse
            r["is_control"] = bool("00" in r["experiment_id"] or "Raw" in r["experiment_id"])
            records.append(r)
        return records

    list_rain = enrich_deltas(df_rain)
    list_rain_v3 = enrich_deltas(df_rain_v3)
    list_tmax = enrich_deltas(df_tmax)
    list_tmin = enrich_deltas(df_tmin)
    list_all = list_rain + list_rain_v3 + list_tmax + list_tmin

    # Build paired CHIRPS v2 vs v3 list when both are available
    list_v2_vs_v3 = []
    if not df_rain.empty and not df_rain_v3.empty:
        v2_by_base = {}
        for r in list_rain:
            base_id = re.sub(r"_v[23]$", "", str(r["experiment_id"]))
            v2_by_base[base_id] = r
        v3_by_base = {}
        for r in list_rain_v3:
            base_id = re.sub(r"_v[23]$", "", str(r["experiment_id"]))
            v3_by_base[base_id] = r
        for base_id in sorted(set(v2_by_base.keys()).intersection(set(v3_by_base.keys()))):
            r2 = v2_by_base[base_id]
            r3 = v3_by_base[base_id]
            dkge = float(r3.get("kge", 0.0)) - float(r2.get("kge", 0.0))
            drmse = float(r3.get("rmse", 0.0)) - float(r2.get("rmse", 0.0))
            dgss = float(r3.get("global_skill_score", 0.0)) - float(r2.get("global_skill_score", 0.0))
            list_v2_vs_v3.append({
                "base_id": base_id,
                "is_control": bool("00" in base_id or "Raw" in base_id),
                "rank_v2": r2.get("rank", 99),
                "rank_v3": r3.get("rank", 99),
                "gss_v2": float(r2.get("global_skill_score", 0.0)),
                "gss_v3": float(r3.get("global_skill_score", 0.0)),
                "delta_gss": dgss,
                "kge_v2": float(r2.get("kge", 0.0)),
                "kge_v3": float(r3.get("kge", 0.0)),
                "delta_kge": dkge,
                "rmse_v2": float(r2.get("rmse", 0.0)),
                "rmse_v3": float(r3.get("rmse", 0.0)),
                "delta_rmse": drmse,
                "ets_v2": float(r2.get("ets", 0.0)) if r2.get("ets") is not None else 0.0,
                "ets_v3": float(r3.get("ets", 0.0)) if r3.get("ets") is not None else 0.0,
                "better_version": "CHIRPS v3.0" if dkge > 0.001 else ("CHIRPS v2.0" if dkge < -0.001 else "Empate"),
            })

    # Build Top 3 suggested admissible candidates & per-row JSON for live priority profiles
    def _is_adm_row(d):
        eid = str(d.get("experiment_id", ""))
        return not bool(re.search(r"_Baseline|_Raw_|00_Raw|_IDW_|^01_", eid))

    top3_by_var = {}
    ext_rows_by_var = {}
    for vkey, vlist in (("rainfall", list_rain), ("rainfall_v3", list_rain_v3), ("tmax", list_tmax), ("tmin", list_tmin)):
        top3_by_var[vkey] = [d for d in vlist if _is_adm_row(d)][:3]
        ext_rows_by_var[vkey] = [
            {
                "experiment_id": d.get("experiment_id"),
                "is_admissible": _is_adm_row(d),
                "is_control": bool(d.get("is_control", False)),
                "is_baseline": bool("Baseline" in str(d.get("experiment_id", ""))),
                "is_idw": bool("_IDW_" in str(d.get("experiment_id", "")) and "Baseline" not in str(d.get("experiment_id", ""))),
                "gss": float(d.get("global_skill_score", 0.0)),
                "kge": float(d.get("kge", 0.0)),
                "r": float(d.get("r", 0.0)),
                "rmse": float(d.get("rmse", 0.0)),
                "mae": float(d.get("mae", 0.0)),
                "pbias": float(d.get("pbias", 0.0)),
                "ets": float(d.get("ets", 0.0)) if d.get("ets") is not None else 0.0,
                "pod": float(d.get("pod", 0.0)) if d.get("pod") is not None else 0.0,
                "far": float(d.get("far", 0.0)) if d.get("far") is not None else 0.0,
                "fbi": float(d.get("fbi", 1.0)) if d.get("fbi") is not None else 1.0,
            }
            for d in vlist
        ]

    methodology_html = load_and_render_methodology_doc()

    # Build interactive Plotly boxplot payloads for each variable suite
    plotly_boxplots: Dict[str, List[Dict[str, Any]]] = {}
    if df_stations is not None and not df_stations.empty:
        from launcher.benchmark_metrics_dashboard import (
            PRIMARY_RAIN_METRICS,
            PRIMARY_TEMP_METRICS,
            _build_plotly_boxplot_payload,
        )
        df_st_box = df_stations.copy()
        if "variable" not in df_st_box.columns:
            def _map_var_st(eid: str) -> str:
                if eid.startswith("EXP_TX"):
                    return "tmax"
                if eid.startswith("EXP_TN"):
                    return "tmin"
                if eid.endswith("_v3"):
                    return "rainfall_v3"
                return "rainfall"
            df_st_box["variable"] = df_st_box["experiment_id"].astype(str).map(_map_var_st)
        for vkey, mspec in (
            ("rainfall", PRIMARY_RAIN_METRICS),
            ("rainfall_v3", PRIMARY_RAIN_METRICS),
            ("tmax", PRIMARY_TEMP_METRICS),
            ("tmin", PRIMARY_TEMP_METRICS),
        ):
            plotly_boxplots[vkey] = _build_plotly_boxplot_payload(df_st_box, df_ranked, vkey, mspec)

    html_template = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Evaluación Comparativa de Métricas Estadísticas y de Distribución — extendido | Centroamérica (1991–2020)</title>
    
    <!-- Tailwind CSS (CDN) -->
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
    
    <!-- KaTeX for Scientific Mathematics Typography -->
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
    <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"></script>

    <!-- Mermaid.js for Diagram Rendering -->
    <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>

    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap');
        body { font-family: 'Inter', sans-serif; background-color: #f8fafc; color: #0f172a; }
        .font-mono { font-family: 'JetBrains Mono', monospace; }
        
        /* Light Theme Tabs */
        .tab-btn {
            color: #64748b;
            border-bottom: 2px solid transparent;
            font-weight: 600;
        }
        .tab-btn:hover {
            color: #0284c7;
        }
        .tab-btn.active {
            color: #0284c7;
            border-bottom: 2px solid #0284c7;
            background-color: #f0f9ff;
        }

        /* Sortable Table Styling */
        .sortable-th {
            cursor: pointer;
            user-select: none;
            position: relative;
            padding-right: 1.4rem !important;
            transition: background-color 0.15s;
        }
        .sortable-th:hover {
            background-color: #e2e8f0 !important;
        }
        .sort-icon {
            position: absolute;
            right: 0.35rem;
            top: 50%;
            transform: translateY(-50%);
            font-size: 0.65rem;
            color: #64748b;
        }

        .data-table th {
            background-color: #f1f5f9;
            color: #1e293b;
            font-weight: 700;
            padding: 9px 10px;
            text-align: center;
            border-bottom: 2px solid #cbd5e1;
            white-space: nowrap;
        }
        .data-table td {
            padding: 7px 10px;
            border-bottom: 1px solid #e2e8f0;
            text-align: center;
            white-space: nowrap;
        }
        .data-table tr:hover {
            background-color: #f8fafc;
        }

        /* Diagnostic Figure Cards */
        .fig-card {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 0.75rem;
            padding: 1.25rem;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.06);
            transition: border-color 0.2s, box-shadow 0.2s;
        }
        .fig-card:hover {
            border-color: #0284c7;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        }

        /* Modal Lightbox */
        #imgModal {
            display: none;
            position: fixed;
            z-index: 100;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            overflow: auto;
            background-color: rgba(15, 23, 42, 0.85);
            backdrop-filter: blur(4px);
        }

        /* Markdown Prose Styling for Tab 5 */
        .prose-doc h1 { font-size: 1.5rem; font-weight: 800; color: #0f172a; margin-top: 1.5rem; margin-bottom: 0.75rem; border-bottom: 2px solid #e2e8f0; padding-bottom: 0.5rem; }
        .prose-doc h2 { font-size: 1.25rem; font-weight: 700; color: #0f172a; margin-top: 2rem; margin-bottom: 0.75rem; border-bottom: 1px solid #e2e8f0; padding-bottom: 0.35rem; }
        .prose-doc h3 { font-size: 1.05rem; font-weight: 700; color: #1e293b; margin-top: 1.5rem; margin-bottom: 0.5rem; }
        .prose-doc h4 { font-size: 0.95rem; font-weight: 600; color: #334155; margin-top: 1rem; margin-bottom: 0.25rem; }
        .prose-doc p { font-size: 0.85rem; color: #334155; line-height: 1.65; margin-bottom: 0.85rem; }
        .prose-doc ul { list-style-type: disc; margin-left: 1.5rem; margin-bottom: 0.85rem; font-size: 0.85rem; color: #334155; }
        .prose-doc ol { list-style-type: decimal; margin-left: 1.5rem; margin-bottom: 0.85rem; font-size: 0.85rem; color: #334155; }
        .prose-doc li { margin-bottom: 0.35rem; line-height: 1.5; }
        .prose-doc hr { border-color: #e2e8f0; margin-top: 1.5rem; margin-bottom: 1.5rem; }
        .prose-doc code { background-color: #f1f5f9; color: #0369a1; padding: 0.15rem 0.35rem; border-radius: 0.25rem; font-size: 0.8rem; font-family: 'JetBrains Mono', monospace; }
        .prose-doc pre code { background-color: transparent; color: inherit; padding: 0; }
        .prose-doc table { width: 100%; font-size: 0.8rem; border-collapse: collapse; margin-top: 1rem; margin-bottom: 1.5rem; }
        .prose-doc th { background-color: #f1f5f9; color: #0f172a; font-weight: 700; padding: 8px 12px; border: 1px solid #cbd5e1; text-align: center; }
        .prose-doc td { padding: 8px 12px; border: 1px solid #e2e8f0; text-align: center; color: #334155; }
        .prose-doc tr:hover { background-color: #f8fafc; }
        .prose-doc blockquote { border-left: 4px solid #0284c7; padding-left: 1rem; font-style: italic; color: #475569; margin: 1rem 0; }
    </style>
</head>
<body class="min-h-screen text-slate-800 antialiased">

    <!-- Modal Lightbox (Clean Centered Viewer) -->
    <div id="imgModal" onclick="closeModal()">
        <div class="relative w-full h-full flex flex-col items-center justify-center p-4" onclick="event.stopPropagation()">
            <button onclick="closeModal()" class="absolute top-6 right-6 bg-slate-800 hover:bg-slate-700 text-white rounded-full w-10 h-10 flex items-center justify-center font-bold text-lg shadow-lg">&times;</button>
            <img id="modalImg" src="" alt="Vista Previa de Figura" class="max-h-[85vh] max-w-full rounded-lg shadow-2xl border border-slate-700 object-contain bg-white">
            <div id="modalCaption" class="mt-4 text-xs font-semibold text-slate-200 bg-slate-900/95 px-4 py-2 rounded-lg border border-slate-700"></div>
        </div>
    </div>

    <!-- Header (Unified Slate-900 Theme) -->
    <header class="bg-slate-900 text-white shadow-md">
        <div class="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
            <div>
                <h1 class="text-xl md:text-2xl font-bold tracking-tight">Evaluación Comparativa de Métricas Estadísticas y de Distribución — extendido</h1>
                <p class="text-xs md:text-sm text-slate-300 mt-1">Región: <b>Centroamérica</b> | Período: <b>1991–2020</b> | Validación sobre 29 estaciones independientes</p>
            </div>
            <div class="flex items-center gap-3">
                <a href="benchmark_extended_metrics_summary.csv" download class="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs px-3 py-1.5 rounded-lg border border-slate-700 transition font-medium">
                    <span>Descargar CSV</span>
                </a>
                <span class="text-xs text-slate-400">Generado: {{ timestamp }}</span>
            </div>
        </div>
    </header>

    <!-- Main Container -->
    <main class="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">

        <!-- Navigation Tabs (Ordered identically to simple report) -->
        <div class="border-b border-slate-300 mb-6 flex flex-wrap gap-1">
            {% if list_rain %}
            <button onclick="switchTab('rainfall')" id="tab-btn-rainfall" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-sky-600 text-sky-700 bg-sky-50 rounded-t-lg transition">
                Precipitación Diaria — CHIRPS v2.0
            </button>
            {% endif %}
            {% if list_rain_v3 %}
            <button onclick="switchTab('rainfall_v3')" id="tab-btn-rainfall_v3" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                Precipitación Diaria — CHIRPS v3.0
            </button>
            {% endif %}
            {% if list_tmax %}
            <button onclick="switchTab('tmax')" id="tab-btn-tmax" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                Temperatura Máxima Diaria (Tmax)
            </button>
            {% endif %}
            {% if list_tmin %}
            <button onclick="switchTab('tmin')" id="tab-btn-tmin" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                Temperatura Mínima Diaria (Tmin)
            </button>
            {% endif %}
            {% if list_v2_vs_v3 %}
            <button onclick="switchTab('chirps_v2_vs_v3')" id="tab-btn-chirps_v2_vs_v3" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                CHIRPS v2.0 vs. v3.0
            </button>
            {% endif %}
            <button onclick="switchTab('consolidated')" id="tab-btn-consolidated" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                Resumen Ejecutivo
            </button>
            <button onclick="switchTab('glossary')" id="tab-btn-glossary" class="tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition">
                Descripción de Métricas y Consideraciones
            </button>
        </div>

        <!-- ========================================================================= -->
        <!-- TAB: RESUMEN EJECUTIVO MULTIVARIABLE -->
        <!-- ========================================================================= -->
        <div id="tab-content-consolidated" class="tab-panel hidden space-y-8">
            
            <!-- Selector Global de Criterio de Prioridad para el Resumen Ejecutivo -->
            <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
                <div>
                    <h2 class="text-base font-bold text-slate-900">Resumen Ejecutivo Multivariable: Top 3 Candidatos Sugeridos</h2>
                    <p class="text-xs text-slate-500 mt-0.5">Selecciona el criterio de prioridad operativa para actualizar simultáneamente el Top 3 y la comparativa contra el control crudo en las cuatro variables.</p>
                </div>
                <div class="flex flex-wrap items-center gap-2">
                    <label for="exec-profile-select" class="text-xs font-semibold text-slate-700">Criterio Global:</label>
                    <select id="exec-profile-select" onchange="applyExecutivePriorityProfile(this.value)"
                        class="bg-white border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500">
                        <option value="balanced">Equilibrado (GSS Estándar)</option>
                        <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                        <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                        <option value="extremes">Eventos Extremos / Ocurrencia</option>
                    </select>
                </div>
            </div>

            <!-- Cards Dinámicas de Top 3 Sugeridos por Variable -->
            <div id="exec-cards-grid" class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
            </div>

            <!-- Síntesis Comparativa Interactiva (Control Crudo vs. Top 3 Sugeridos) -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="border-b border-slate-100 pb-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div>
                        <h3 class="font-bold text-base text-slate-900">Comparativa Dinámica (Boxplots): Control Crudo vs. Top 3 Sugeridos</h3>
                        <p class="text-xs text-slate-500">Distribución sobre las estaciones independientes de validación. Se actualiza automáticamente al cambiar el criterio global o la métrica.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <label for="exec-metric-select" class="text-xs font-semibold text-slate-600">Métrica:</label>
                        <select id="exec-metric-select" onchange="applyExecutivePriorityProfile(document.getElementById('exec-profile-select').value)"
                            class="bg-white border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500">
                            <option value="kge">Eficiencia KGE (2012)</option>
                            <option value="r">Correlación (Pearson r)</option>
                            <option value="rmse">RMSE</option>
                            <option value="mae">MAE</option>
                            <option value="pbias">PBIAS (%)</option>
                        </select>
                        <span id="exec-profile-badge" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado (GSS)</span>
                    </div>
                </div>
                <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200">
                        <h4 class="text-xs font-bold text-sky-800 mb-1">Precipitación (CHIRPS v2.0)</h4>
                        <div id="exec-plot-rainfall" style="height: 300px;"></div>
                    </div>
                    <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200">
                        <h4 class="text-xs font-bold text-teal-800 mb-1">Precipitación (CHIRPS v3.0)</h4>
                        <div id="exec-plot-rainfall_v3" style="height: 300px;"></div>
                    </div>
                    <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200">
                        <h4 class="text-xs font-bold text-amber-800 mb-1">Temperatura Máxima (Tmax)</h4>
                        <div id="exec-plot-tmax" style="height: 300px;"></div>
                    </div>
                    <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200">
                        <h4 class="text-xs font-bold text-violet-800 mb-1">Temperatura Mínima (Tmin)</h4>
                        <div id="exec-plot-tmin" style="height: 300px;"></div>
                    </div>
                </div>
            </div>

            <!-- TABLA MAESTRA CONSOLIDADA: DATOS PRIMERO -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Maestra Consolidada: Todos los Experimentos Evaluados</span>
                            <span class="bg-slate-100 text-slate-700 text-[10px] font-mono px-2 py-0.5 rounded border border-slate-300">{{ list_all|length }} Experimentos Evaluados</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Haga clic en el encabezado de cualquier columna para ordenar de forma ascendente o descendente.</p>
                    </div>
                    <input type="text" id="searchAll" onkeyup="filterTable('tableAll', 'searchAll')" placeholder="🔍 Filtrar experimento o variable..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:bg-white transition">
                </div>

                <div class="overflow-x-auto">
                    <table id="tableAll" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableAll', 0, 'str')">Variable <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 1, 'num')">Rango <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 2, 'str')">ID Experimento <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 3, 'num')">GSS <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 4, 'num')">KGE <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 5, 'num')">Pearson r <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 6, 'num')">RMSE <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 7, 'num')">MAE <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 8, 'num')">PBIAS (%) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableAll', 9, 'num')">Δ KGE vs Rejilla Original (Ganancia Absoluta / % Relativo) <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for e in list_all %}
                            <tr class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-semibold uppercase text-sky-700">{{ e.variable }}</td>
                                <td class="font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">Sugerido #1</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td class="ext-score-cell font-bold text-sky-800">{{ "%.3f"|format(e.global_skill_score) }}</td>
                                <td>{{ "%.3f"|format(e.kge) }}</td>
                                <td>{{ "%.3f"|format(e.r) }}</td>
                                <td>{{ "%.2f"|format(e.rmse) }}</td>
                                <td>{{ "%.2f"|format(e.mae) }}</td>
                                <td>{{ "%+.1f"|format(e.pbias) }}%</td>
                                <td class="{% if e.delta_kge_raw > 0 %}text-emerald-700 font-bold{% elif e.delta_kge_raw < 0 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    <span>{{ "%+.3f"|format(e.delta_kge_raw) }} pts</span>
                                    <span class="text-[11px] font-normal text-slate-500">({{ "%+.1f"|format(e.pct_kge_gain) }}%)</span>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

        </div>

        <!-- ========================================================================= -->
        <!-- TAB 2: PRECIPITACIÓN DIARIA (CHIRPS) -->
        <!-- ========================================================================= -->
        <div id="tab-content-rainfall" class="tab-panel space-y-8">
            
                        <!-- Top 3 Suggested Candidates Card -->
            <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">
                    <div>
                        <h3 class="text-sm font-bold text-slate-900">Top 3 Candidatos Sugeridos (Admisibles)</h3>
                        <p class="text-[11px] text-slate-500">Controles crudos, líneas base e IDW isotrópico puro excluidos de la sugerencia operativa.</p>
                    </div>
                    <span id="ext-top3-badge-rainfall" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado (GSS)</span>
                </div>
                <div id="ext-top3-cards-rainfall" class="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {% for c in top3_by_var.get('rainfall', []) %}
                    <div class="rounded-xl border {% if loop.index == 1 %}border-emerald-300 bg-emerald-50/50{% else %}border-sky-200 bg-sky-50/30{% endif %} p-3.5 shadow-sm">
                        <div class="flex items-center justify-between gap-2">
                            <span class="px-2 py-0.5 text-[10px] font-bold rounded {% if loop.index == 1 %}bg-emerald-600 text-white{% elif loop.index == 2 %}bg-sky-600 text-white{% else %}bg-indigo-600 text-white{% endif %}">Sugerido #{{ loop.index }}</span>
                            <span class="text-xs font-bold text-slate-700">Índice: {{ "%.3f"|format(c.global_skill_score) }}</span>
                        </div>
                        <div class="text-sm font-bold text-slate-900 mt-1.5 break-all">{{ c.experiment_id }}</div>
                        <div class="text-xs text-slate-600 mt-1">
                            KGE: <b>{{ "%.3f"|format(c.kge) }}</b> | r: <b>{{ "%.3f"|format(c.r) }}</b> | RMSE: <b>{{ "%.2f"|format(c.rmse) }}</b> mm | ETS: <b>{{ "%.3f"|format(c.ets) }}</b>
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>

            <!-- 1. DATA FIRST: Master Table for Rainfall -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Maestra de Experimentos de Corrección: Precipitación Diaria</span>
                            <span class="bg-sky-100 text-sky-800 border border-sky-300 text-[10px] font-mono px-2 py-0.5 rounded">16 Experimentos de Corrección</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Haga clic en el encabezado de cualquier columna para ordenar ascendentemente o descendentemente.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <label for="ext-profile-rainfall" class="text-xs font-semibold text-slate-600">Criterio:</label>
                        <select id="ext-profile-rainfall" onchange="applyExtendedPriorityProfile('rainfall', 'tableRain', this.value, true)"
                            class="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:border-sky-500">
                            <option value="balanced">Equilibrado (GSS Estándar)</option>
                            <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                            <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                            <option value="extremes">Eventos Extremos / Ocurrencia</option>
                        </select>
                        <input type="text" id="searchRain" onkeyup="filterTable('tableRain', 'searchRain')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:bg-white transition">
                    </div>
                </div>

                <div id="ext-weights-desc-rainfall" class="text-[11px] text-slate-500 bg-slate-50 px-3 py-1.5 rounded border border-slate-100">Ponderación activa: 0.35·KGE + 0.25·r + 0.20·ETS + 0.20·PBIAS_score (GSS Estándar)</div>
                <div class="overflow-x-auto">
                    <table id="tableRain" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableRain', 0, 'num')">Rango <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 1, 'str')">ID Experimento <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 2, 'num')">GSS <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 3, 'num')">KGE Medio <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 4, 'num')">Pearson r <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 5, 'num')">RMSE (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 6, 'num')">MAE (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 7, 'num')">PBIAS (%) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 8, 'num')">ETS (Lluvia) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRain', 9, 'num')">Δ KGE vs Rejilla Original (Ganancia Absoluta / % Relativo) <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for e in list_rain %}
                            <tr data-exp-id="{{ e.experiment_id }}" class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="ext-rank-cell font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">Sugerido #1</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td class="ext-score-cell font-bold text-sky-800">{{ "%.3f"|format(e.global_skill_score) }}</td>
                                <td>{{ "%.3f"|format(e.kge) }}</td>
                                <td>{{ "%.3f"|format(e.r) }}</td>
                                <td>{{ "%.2f"|format(e.rmse) }}</td>
                                <td>{{ "%.2f"|format(e.mae) }}</td>
                                <td>{{ "%+.1f"|format(e.pbias) }}%</td>
                                <td>{{ "%.3f"|format(e.ets) if e.ets is defined and e.ets is not none and e.ets == e.ets else "-" }}</td>
                                <td class="{% if e.delta_kge_raw > 0 %}text-emerald-700 font-bold{% elif e.delta_kge_raw < 0 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    <span>{{ "%+.3f"|format(e.delta_kge_raw) }} pts</span>
                                    <span class="text-[11px] font-normal text-slate-500">({{ "%+.1f"|format(e.pct_kge_gain) }}%)</span>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

                        <!-- GALERÍA DE BOXPLOTS COMPARATIVOS -->
            <div class="space-y-4">
                <div class="border-b border-slate-200 pb-2 flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2">
                    <div>
                        <h3 class="text-base font-bold text-slate-900">Comparación entre Experimentos mediante Diagramas de Caja (Boxplots)</h3>
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes). Colores sincronizados con el criterio de prioridad: <span class="font-semibold text-emerald-700">Sugerido #1 (menta)</span>, <span class="font-semibold text-indigo-700">#2 (índigo)</span>, <span class="font-semibold text-pink-700">#3 (rosa)</span> y <span class="font-semibold text-slate-600">Control (gris)</span>.</p>
                    </div>
                    <button onclick="togglePrimaryOutliers()" class="primary-outlier-btn px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 shadow-sm whitespace-nowrap">
                        Mostrar outliers
                    </button>
                </div>

                <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {% for ch in plotly_boxplots.get('rainfall', []) %}
                    <div class="fig-card">
                        <div class="flex items-center justify-between mb-2">
                            <h4 class="font-bold text-sm text-slate-900">{{ ch.title }} <span class="text-xs font-normal text-slate-500">({{ ch.unit }})</span></h4>
                            <a href="figures/rainfall/boxplot_rainfall_{{ ch.col }}.png" target="_blank" class="text-xs text-sky-700 hover:underline font-medium">Abrir PNG (300 DPI)</a>
                        </div>
                        <div id="{{ ch.id }}" class="w-full" style="height: 400px;"></div>
                    </div>
                    {% endfor %}
                </div>
            </div>

        </div>

        {% if list_rain_v3 %}
        <!-- ========================================================================= -->
        <!-- TAB 2B: PRECIPITACIÓN DIARIA (CHIRPS v3.0) -->
        <!-- ========================================================================= -->
        <div id="tab-content-rainfall_v3" class="tab-panel hidden space-y-8">
            
                        <!-- Top 3 Suggested Candidates Card -->
            <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">
                    <div>
                        <h3 class="text-sm font-bold text-slate-900">Top 3 Candidatos Sugeridos (Admisibles)</h3>
                        <p class="text-[11px] text-slate-500">Controles crudos, líneas base e IDW isotrópico puro excluidos de la sugerencia operativa.</p>
                    </div>
                    <span id="ext-top3-badge-rainfall_v3" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado (GSS)</span>
                </div>
                <div id="ext-top3-cards-rainfall_v3" class="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {% for c in top3_by_var.get('rainfall_v3', []) %}
                    <div class="rounded-xl border {% if loop.index == 1 %}border-emerald-300 bg-emerald-50/50{% else %}border-sky-200 bg-sky-50/30{% endif %} p-3.5 shadow-sm">
                        <div class="flex items-center justify-between gap-2">
                            <span class="px-2 py-0.5 text-[10px] font-bold rounded {% if loop.index == 1 %}bg-emerald-600 text-white{% elif loop.index == 2 %}bg-sky-600 text-white{% else %}bg-indigo-600 text-white{% endif %}">Sugerido #{{ loop.index }}</span>
                            <span class="text-xs font-bold text-slate-700">Índice: {{ "%.3f"|format(c.global_skill_score) }}</span>
                        </div>
                        <div class="text-sm font-bold text-slate-900 mt-1.5 break-all">{{ c.experiment_id }}</div>
                        <div class="text-xs text-slate-600 mt-1">
                            KGE: <b>{{ "%.3f"|format(c.kge) }}</b> | r: <b>{{ "%.3f"|format(c.r) }}</b> | RMSE: <b>{{ "%.2f"|format(c.rmse) }}</b> mm | ETS: <b>{{ "%.3f"|format(c.ets) }}</b>
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>

            <!-- Master Table for Rainfall v3 -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Maestra de Experimentos de Corrección: Precipitación Diaria (CHIRPS v3.0)</span>
                            <span class="bg-teal-100 text-teal-800 border border-teal-300 text-[10px] font-mono px-2 py-0.5 rounded">{{ list_rain_v3|length }} Experimentos Evaluados</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Haga clic en el encabezado de cualquier columna para ordenar ascendentemente o descendentemente.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <label for="ext-profile-rainfall_v3" class="text-xs font-semibold text-slate-600">Criterio:</label>
                        <select id="ext-profile-rainfall_v3" onchange="applyExtendedPriorityProfile('rainfall_v3', 'tableRainV3', this.value, true)"
                            class="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:border-sky-500">
                            <option value="balanced">Equilibrado (GSS Estándar)</option>
                            <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                            <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                            <option value="extremes">Eventos Extremos / Ocurrencia</option>
                        </select>
                        <input type="text" id="searchRainV3" onkeyup="filterTable('tableRainV3', 'searchRainV3')" placeholder="🔍 Filtrar experimento v3..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-teal-500 focus:bg-white transition">
                    </div>
                </div>

                <div id="ext-weights-desc-rainfall_v3" class="text-[11px] text-slate-500 bg-slate-50 px-3 py-1.5 rounded border border-slate-100">Ponderación activa: 0.35·KGE + 0.25·r + 0.20·ETS + 0.20·PBIAS_score (GSS Estándar)</div>
                <div class="overflow-x-auto">
                    <table id="tableRainV3" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 0, 'num')">Rango <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 1, 'str')">ID Experimento <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 2, 'num')">GSS <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 3, 'num')">KGE Medio <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 4, 'num')">Pearson r <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 5, 'num')">RMSE (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 6, 'num')">MAE (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 7, 'num')">PBIAS (%) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 8, 'num')">ETS (Lluvia) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableRainV3', 9, 'num')">Δ KGE vs CHIRPS v3.0 Original <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for e in list_rain_v3 %}
                            <tr data-exp-id="{{ e.experiment_id }}" class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="ext-rank-cell font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">Sugerido #1</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original v3.0</span>
                                    {% endif %}
                                </td>
                                <td class="ext-score-cell font-bold text-sky-800">{{ "%.3f"|format(e.global_skill_score) }}</td>
                                <td>{{ "%.3f"|format(e.kge) }}</td>
                                <td>{{ "%.3f"|format(e.r) }}</td>
                                <td>{{ "%.2f"|format(e.rmse) }}</td>
                                <td>{{ "%.2f"|format(e.mae) }}</td>
                                <td>{{ "%+.1f"|format(e.pbias) }}%</td>
                                <td>{{ "%.3f"|format(e.ets) if e.ets is defined and e.ets is not none and e.ets == e.ets else "-" }}</td>
                                <td class="{% if e.delta_kge_raw > 0 %}text-emerald-700 font-bold{% elif e.delta_kge_raw < 0 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    <span>{{ "%+.3f"|format(e.delta_kge_raw) }} pts</span>
                                    <span class="text-[11px] font-normal text-slate-500">({{ "%+.1f"|format(e.pct_kge_gain) }}%)</span>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

                        <!-- GALERÍA DE BOXPLOTS COMPARATIVOS -->
            <div class="space-y-4">
                <div class="border-b border-slate-200 pb-2 flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2">
                    <div>
                        <h3 class="text-base font-bold text-slate-900">Comparación entre Experimentos mediante Diagramas de Caja (Boxplots)</h3>
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes). Colores sincronizados con el criterio de prioridad: <span class="font-semibold text-emerald-700">Sugerido #1 (menta)</span>, <span class="font-semibold text-indigo-700">#2 (índigo)</span>, <span class="font-semibold text-pink-700">#3 (rosa)</span> y <span class="font-semibold text-slate-600">Control (gris)</span>.</p>
                    </div>
                    <button onclick="togglePrimaryOutliers()" class="primary-outlier-btn px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 shadow-sm whitespace-nowrap">
                        Mostrar outliers
                    </button>
                </div>

                <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {% for ch in plotly_boxplots.get('rainfall_v3', []) %}
                    <div class="fig-card">
                        <div class="flex items-center justify-between mb-2">
                            <h4 class="font-bold text-sm text-slate-900">{{ ch.title }} <span class="text-xs font-normal text-slate-500">({{ ch.unit }})</span></h4>
                            <a href="figures/rainfall_v3/boxplot_rainfall_v3_{{ ch.col }}.png" target="_blank" class="text-xs text-sky-700 hover:underline font-medium">Abrir PNG (300 DPI)</a>
                        </div>
                        <div id="{{ ch.id }}" class="w-full" style="height: 400px;"></div>
                    </div>
                    {% endfor %}
                </div>
            </div>
        </div>
        {% endif %}

        {% if list_v2_vs_v3 %}
        <!-- ========================================================================= -->
        <!-- TAB 2C: COMPARATIVA DIRECTA CHIRPS v2.0 vs. CHIRPS v3.0 -->
        <!-- ========================================================================= -->
        <div id="tab-content-chirps_v2_vs_v3" class="tab-panel hidden space-y-6">
            {% set n_pairs = list_v2_vs_v3|length %}
            {% set n_gss_imp = list_v2_vs_v3|selectattr("delta_gss", "gt", 0)|list|length %}
            {% set n_kge_imp = list_v2_vs_v3|selectattr("delta_kge", "gt", 0)|list|length %}
            {% set n_rmse_imp = list_v2_vs_v3|selectattr("delta_rmse", "lt", 0)|list|length %}

            <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                    <div class="text-xs font-semibold uppercase text-slate-500">Pares Evaluados</div>
                    <div class="text-2xl font-bold text-slate-800 mt-1">{{ n_pairs }} pares</div>
                    <div class="text-xs text-slate-500 mt-1">Configuraciones homólogas v2.0 vs v3.0</div>
                </div>
                <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                    <div class="text-xs font-semibold uppercase text-slate-500">Mejora en GSS</div>
                    <div class="text-2xl font-bold text-emerald-700 mt-1">{{ n_gss_imp }}/{{ n_pairs }}</div>
                    <div class="text-xs text-slate-500 mt-1">Pares donde CHIRPS v3.0 supera en GSS</div>
                </div>
                <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                    <div class="text-xs font-semibold uppercase text-slate-500">Mejora en KGE</div>
                    <div class="text-2xl font-bold text-sky-700 mt-1">{{ n_kge_imp }}/{{ n_pairs }}</div>
                    <div class="text-xs text-slate-500 mt-1">Pares con mayor eficiencia KGE en v3.0</div>
                </div>
                <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
                    <div class="text-xs font-semibold uppercase text-slate-500">Reducción de RMSE</div>
                    <div class="text-2xl font-bold text-indigo-700 mt-1">{{ n_rmse_imp }}/{{ n_pairs }}</div>
                    <div class="text-xs text-slate-500 mt-1">Pares con menor error cuadrático en v3.0</div>
                </div>
            </div>

            <div class="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
                <div class="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div>
                        <h3 class="text-sm font-bold text-slate-800">Comparativa Pareada CHIRPS v2.0 vs. CHIRPS v3.0 (Δ = v3 − v2)</h3>
                        <p class="text-[11px] text-slate-500 mt-0.5">En verde se indican las mejoras netas de v3.0 frente a v2.0.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-3">
                        <a href="benchmark_extended_metrics_v2_vs_v3.csv" download class="text-xs text-slate-700 hover:underline font-medium whitespace-nowrap">Descargar CSV</a>
                        <a href="{{ comp_v2_vs_v3 }}" target="_blank" class="text-xs text-sky-700 hover:underline font-medium whitespace-nowrap">Abrir PNG (300 DPI)</a>
                        <input type="text" id="searchV2V3" onkeyup="filterTable('tableV2V3', 'searchV2V3')" placeholder="Filtrar experimento..."
                            class="px-3 py-1.5 text-xs border border-slate-300 rounded-lg bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500 w-48" />
                    </div>
                </div>
                <div class="overflow-x-auto">
                    <table id="tableV2V3" class="min-w-full divide-y divide-slate-200 text-xs">
                        <thead class="bg-slate-50">
                            <tr>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 0, 'str')">Experimento Base <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 1, 'num')">GSS v2 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 2, 'num')">GSS v3 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 3, 'num')">Δ GSS <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 4, 'num')">KGE v2 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 5, 'num')">KGE v3 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 6, 'num')">Δ KGE <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 7, 'num')">RMSE v2 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 8, 'num')">RMSE v3 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 9, 'num')">Δ RMSE <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 10, 'num')">ETS v2 <span class="sort-icon text-slate-400">↕</span></th>
                                <th class="px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap" onclick="sortTable('tableV2V3', 11, 'num')">ETS v3 <span class="sort-icon text-slate-400">↕</span></th>
                            </tr>
                        </thead>
                        <tbody class="bg-white">
                            {% for p in list_v2_vs_v3 %}
                            <tr class="{% if p.is_control %}bg-slate-100/80 font-medium{% else %}hover:bg-slate-50{% endif %} border-b border-slate-100">
                                <td class="px-2.5 py-2 font-mono text-slate-800 whitespace-nowrap">{{ p.base_id }}{% if p.is_control %} <span class="ml-1 px-1.5 py-0.5 text-[10px] rounded bg-slate-200 text-slate-700">Control</span>{% endif %}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.gss_v2) }}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.gss_v3) }}</td>
                                <td class="px-2.5 py-2 font-semibold {% if p.delta_gss > 0 %}text-emerald-700{% else %}text-rose-700{% endif %}">{{ "%+.3f"|format(p.delta_gss) }}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.kge_v2) }}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.kge_v3) }}</td>
                                <td class="px-2.5 py-2 font-semibold {% if p.delta_kge > 0 %}text-emerald-700{% else %}text-rose-700{% endif %}">{{ "%+.3f"|format(p.delta_kge) }}</td>
                                <td class="px-2.5 py-2">{{ "%.2f"|format(p.rmse_v2) }}</td>
                                <td class="px-2.5 py-2">{{ "%.2f"|format(p.rmse_v3) }}</td>
                                <td class="px-2.5 py-2 font-semibold {% if p.delta_rmse < 0 %}text-emerald-700{% else %}text-rose-700{% endif %}">{{ "%+.2f"|format(p.delta_rmse) }}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.ets_v2) }}</td>
                                <td class="px-2.5 py-2">{{ "%.3f"|format(p.ets_v3) }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

            <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
                <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">Global Skill Score (GSS)</h4><div id="v2v3_ext_gss" style="height:380px;"></div></div>
                <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">Eficiencia KGE (2012)</h4><div id="v2v3_ext_kge" style="height:380px;"></div></div>
                <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">RMSE (mm/día)</h4><div id="v2v3_ext_rmse" style="height:380px;"></div></div>
                <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">Equitable Threat Score (ETS)</h4><div id="v2v3_ext_ets" style="height:380px;"></div></div>
            </div>
        </div>
        {% endif %}

        <!-- ========================================================================= -->
        <!-- TAB 3: TEMPERATURA MÁXIMA (CHIRTS) -->
        <!-- ========================================================================= -->
        <div id="tab-content-tmax" class="tab-panel hidden space-y-8">
            
            <!-- Winner Highlight Card (Tmax) -->
                        <!-- Top 3 Suggested Candidates Card -->
            <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">
                    <div>
                        <h3 class="text-sm font-bold text-slate-900">Top 3 Candidatos Sugeridos (Admisibles)</h3>
                        <p class="text-[11px] text-slate-500">Controles crudos, líneas base e IDW isotrópico puro excluidos de la sugerencia operativa.</p>
                    </div>
                    <span id="ext-top3-badge-tmax" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado (GSS)</span>
                </div>
                <div id="ext-top3-cards-tmax" class="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {% for c in top3_by_var.get('tmax', []) %}
                    <div class="rounded-xl border {% if loop.index == 1 %}border-emerald-300 bg-emerald-50/50{% else %}border-sky-200 bg-sky-50/30{% endif %} p-3.5 shadow-sm">
                        <div class="flex items-center justify-between gap-2">
                            <span class="px-2 py-0.5 text-[10px] font-bold rounded {% if loop.index == 1 %}bg-emerald-600 text-white{% elif loop.index == 2 %}bg-sky-600 text-white{% else %}bg-indigo-600 text-white{% endif %}">Sugerido #{{ loop.index }}</span>
                            <span class="text-xs font-bold text-slate-700">Índice: {{ "%.3f"|format(c.global_skill_score) }}</span>
                        </div>
                        <div class="text-sm font-bold text-slate-900 mt-1.5 break-all">{{ c.experiment_id }}</div>
                        <div class="text-xs text-slate-600 mt-1">
                            KGE: <b>{{ "%.3f"|format(c.kge) }}</b> | r: <b>{{ "%.3f"|format(c.r) }}</b> | RMSE: <b>{{ "%.2f"|format(c.rmse) }}</b> °C
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>

            <!-- Nota Metodológica de Selección de Ganador -->
            <div class="bg-amber-50/80 border-l-4 border-amber-500 p-4 rounded-r-xl text-xs text-amber-950 space-y-1.5 shadow-sm">
                <div class="flex items-center gap-2 font-bold text-amber-900">
                    <span>⚠️</span>
                    <span>Dictamen Metodológico sobre la Línea Base vs. Experimento Ganador en Temperatura Máxima</span>
                </div>
                <p class="leading-relaxed">
                    Aunque la línea base plana bidimensional (<code class="bg-white/80 px-1 py-0.5 rounded font-mono font-bold text-slate-800">EXP_TX01_SBA_IDW_Baseline</code>) reporta un puntaje estadístico puntual alto en estaciones de validación debido a que la gran mayoría de estaciones meteorológicas se encuentran en valles y planicies bajas, <b>carece de acoplamiento orográfico con el DEM continental</b>. En terrenos montañosos no monitoreados (Sierra Madre, Cordillera de Talamanca, Cordillera Central de RD), este método genera un severo <i>aplanamiento orográfico</i> (+4 a +8 °C de sobreestimación artificial en cumbres). Conforme a las conclusiones del Documento 10, <code class="bg-white/80 px-1 py-0.5 rounded font-mono font-bold text-slate-800">EXP_TX01</code> fue descartado como producto operativo y <b><code class="bg-emerald-100 text-emerald-950 px-1.5 py-0.5 rounded font-mono font-bold border border-emerald-300">EXP_TX11_RK_Barnes_Hybrid</code></b> es adoptado como el <b>Ganador Físico Oficial</b>.
                </p>
            </div>

            <!-- Table for Tmax -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Maestra de Experimentos de Corrección: Temperatura Máxima</span>
                            <span class="bg-amber-100 text-amber-800 border border-amber-300 text-[10px] font-mono px-2 py-0.5 rounded">13 Experimentos de Corrección</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Haga clic en el encabezado de cualquier columna para ordenar ascendentemente o descendentemente.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <label for="ext-profile-tmax" class="text-xs font-semibold text-slate-600">Criterio:</label>
                        <select id="ext-profile-tmax" onchange="applyExtendedPriorityProfile('tmax', 'tableTmax', this.value, false)"
                            class="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:border-sky-500">
                            <option value="balanced">Equilibrado (GSS Estándar)</option>
                            <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                            <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                            <option value="extremes">Eventos Extremos / Ocurrencia</option>
                        </select>
                        <input type="text" id="searchTmax" onkeyup="filterTable('tableTmax', 'searchTmax')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-amber-500 focus:bg-white transition">
                    </div>
                </div>

                <div id="ext-weights-desc-tmax" class="text-[11px] text-slate-500 bg-slate-50 px-3 py-1.5 rounded border border-slate-100">Ponderación activa: 0.40·KGE + 0.30·r + 0.15·nRMSE_score + 0.15·PBIAS_score (GSS Estándar)</div>
                <div class="overflow-x-auto">
                    <table id="tableTmax" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 0, 'num')">Rango <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 1, 'str')">ID Experimento <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 2, 'num')">GSS <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 3, 'num')">KGE Medio <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 4, 'num')">Pearson r <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 5, 'num')">RMSE (°C) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 6, 'num')">MAE (°C) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 7, 'num')">PBIAS (%) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmax', 8, 'num')">Δ KGE vs Rejilla Original (Ganancia Absoluta / % Relativo) <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for e in list_tmax %}
                            <tr data-exp-id="{{ e.experiment_id }}" class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="ext-rank-cell font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">Sugerido #1</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td class="ext-score-cell font-bold text-sky-800">{{ "%.3f"|format(e.global_skill_score) }}</td>
                                <td>{{ "%.3f"|format(e.kge) }}</td>
                                <td>{{ "%.3f"|format(e.r) }}</td>
                                <td>{{ "%.2f"|format(e.rmse) }}</td>
                                <td>{{ "%.2f"|format(e.mae) }}</td>
                                <td>{{ "%+.1f"|format(e.pbias) }}%</td>
                                <td class="{% if e.delta_kge_raw > 0 %}text-emerald-700 font-bold{% elif e.delta_kge_raw < 0 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    <span>{{ "%+.3f"|format(e.delta_kge_raw) }} pts</span>
                                    <span class="text-[11px] font-normal text-slate-500">({{ "%+.1f"|format(e.pct_kge_gain) }}%)</span>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

                        <!-- GALERÍA DE BOXPLOTS COMPARATIVOS -->
            <div class="space-y-4">
                <div class="border-b border-slate-200 pb-2 flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2">
                    <div>
                        <h3 class="text-base font-bold text-slate-900">Comparación entre Experimentos mediante Diagramas de Caja (Boxplots)</h3>
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes). Colores sincronizados con el criterio de prioridad: <span class="font-semibold text-emerald-700">Sugerido #1 (menta)</span>, <span class="font-semibold text-indigo-700">#2 (índigo)</span>, <span class="font-semibold text-pink-700">#3 (rosa)</span> y <span class="font-semibold text-slate-600">Control (gris)</span>.</p>
                    </div>
                    <button onclick="togglePrimaryOutliers()" class="primary-outlier-btn px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 shadow-sm whitespace-nowrap">
                        Mostrar outliers
                    </button>
                </div>

                <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {% for ch in plotly_boxplots.get('tmax', []) %}
                    <div class="fig-card">
                        <div class="flex items-center justify-between mb-2">
                            <h4 class="font-bold text-sm text-slate-900">{{ ch.title }} <span class="text-xs font-normal text-slate-500">({{ ch.unit }})</span></h4>
                            <a href="figures/tmax/boxplot_tmax_{{ ch.col }}.png" target="_blank" class="text-xs text-sky-700 hover:underline font-medium">Abrir PNG (300 DPI)</a>
                        </div>
                        <div id="{{ ch.id }}" class="w-full" style="height: 400px;"></div>
                    </div>
                    {% endfor %}
                </div>
            </div>

        </div>

        <!-- ========================================================================= -->
        <!-- TAB 4: TEMPERATURA MÍNIMA (CHIRTS) -->
        <!-- ========================================================================= -->
        <div id="tab-content-tmin" class="tab-panel hidden space-y-8">
            
            <!-- Winner Highlight Card (Tmin) -->
                        <!-- Top 3 Suggested Candidates Card -->
            <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm">
                <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">
                    <div>
                        <h3 class="text-sm font-bold text-slate-900">Top 3 Candidatos Sugeridos (Admisibles)</h3>
                        <p class="text-[11px] text-slate-500">Controles crudos, líneas base e IDW isotrópico puro excluidos de la sugerencia operativa.</p>
                    </div>
                    <span id="ext-top3-badge-tmin" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado (GSS)</span>
                </div>
                <div id="ext-top3-cards-tmin" class="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {% for c in top3_by_var.get('tmin', []) %}
                    <div class="rounded-xl border {% if loop.index == 1 %}border-emerald-300 bg-emerald-50/50{% else %}border-sky-200 bg-sky-50/30{% endif %} p-3.5 shadow-sm">
                        <div class="flex items-center justify-between gap-2">
                            <span class="px-2 py-0.5 text-[10px] font-bold rounded {% if loop.index == 1 %}bg-emerald-600 text-white{% elif loop.index == 2 %}bg-sky-600 text-white{% else %}bg-indigo-600 text-white{% endif %}">Sugerido #{{ loop.index }}</span>
                            <span class="text-xs font-bold text-slate-700">Índice: {{ "%.3f"|format(c.global_skill_score) }}</span>
                        </div>
                        <div class="text-sm font-bold text-slate-900 mt-1.5 break-all">{{ c.experiment_id }}</div>
                        <div class="text-xs text-slate-600 mt-1">
                            KGE: <b>{{ "%.3f"|format(c.kge) }}</b> | r: <b>{{ "%.3f"|format(c.r) }}</b> | RMSE: <b>{{ "%.2f"|format(c.rmse) }}</b> °C
                        </div>
                    </div>
                    {% endfor %}
                </div>
            </div>

            <!-- Table for Tmin -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Maestra de Experimentos de Corrección: Temperatura Mínima</span>
                            <span class="bg-violet-100 text-violet-800 border border-violet-300 text-[10px] font-mono px-2 py-0.5 rounded">13 Experimentos de Corrección</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Haga clic en el encabezado de cualquier columna para ordenar ascendentemente o descendentemente.</p>
                    </div>
                    <div class="flex flex-wrap items-center gap-2">
                        <label for="ext-profile-tmin" class="text-xs font-semibold text-slate-600">Criterio:</label>
                        <select id="ext-profile-tmin" onchange="applyExtendedPriorityProfile('tmin', 'tableTmin', this.value, false)"
                            class="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:outline-none focus:border-sky-500">
                            <option value="balanced">Equilibrado (GSS Estándar)</option>
                            <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                            <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                            <option value="extremes">Eventos Extremos / Ocurrencia</option>
                        </select>
                        <input type="text" id="searchTmin" onkeyup="filterTable('tableTmin', 'searchTmin')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-violet-500 focus:bg-white transition">
                    </div>
                </div>

                <div id="ext-weights-desc-tmin" class="text-[11px] text-slate-500 bg-slate-50 px-3 py-1.5 rounded border border-slate-100">Ponderación activa: 0.40·KGE + 0.30·r + 0.15·nRMSE_score + 0.15·PBIAS_score (GSS Estándar)</div>
                <div class="overflow-x-auto">
                    <table id="tableTmin" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 0, 'num')">Rango <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 1, 'str')">ID Experimento <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 2, 'num')">GSS <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 3, 'num')">KGE Medio <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 4, 'num')">Pearson r <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 5, 'num')">RMSE (°C) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 6, 'num')">MAE (°C) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 7, 'num')">PBIAS (%) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableTmin', 8, 'num')">Δ KGE vs Rejilla Original (Ganancia Absoluta / % Relativo) <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for e in list_tmin %}
                            <tr data-exp-id="{{ e.experiment_id }}" class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="ext-rank-cell font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">Sugerido #1</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td class="ext-score-cell font-bold text-sky-800">{{ "%.3f"|format(e.global_skill_score) }}</td>
                                <td>{{ "%.3f"|format(e.kge) }}</td>
                                <td>{{ "%.3f"|format(e.r) }}</td>
                                <td>{{ "%.2f"|format(e.rmse) }}</td>
                                <td>{{ "%.2f"|format(e.mae) }}</td>
                                <td>{{ "%+.1f"|format(e.pbias) }}%</td>
                                <td class="{% if e.delta_kge_raw > 0 %}text-emerald-700 font-bold{% elif e.delta_kge_raw < 0 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    <span>{{ "%+.3f"|format(e.delta_kge_raw) }} pts</span>
                                    <span class="text-[11px] font-normal text-slate-500">({{ "%+.1f"|format(e.pct_kge_gain) }}%)</span>
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>

                        <!-- GALERÍA DE BOXPLOTS COMPARATIVOS -->
            <div class="space-y-4">
                <div class="border-b border-slate-200 pb-2 flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2">
                    <div>
                        <h3 class="text-base font-bold text-slate-900">Comparación entre Experimentos mediante Diagramas de Caja (Boxplots)</h3>
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes). Colores sincronizados con el criterio de prioridad: <span class="font-semibold text-emerald-700">Sugerido #1 (menta)</span>, <span class="font-semibold text-indigo-700">#2 (índigo)</span>, <span class="font-semibold text-pink-700">#3 (rosa)</span> y <span class="font-semibold text-slate-600">Control (gris)</span>.</p>
                    </div>
                    <button onclick="togglePrimaryOutliers()" class="primary-outlier-btn px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 shadow-sm whitespace-nowrap">
                        Mostrar outliers
                    </button>
                </div>

                <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {% for ch in plotly_boxplots.get('tmin', []) %}
                    <div class="fig-card">
                        <div class="flex items-center justify-between mb-2">
                            <h4 class="font-bold text-sm text-slate-900">{{ ch.title }} <span class="text-xs font-normal text-slate-500">({{ ch.unit }})</span></h4>
                            <a href="figures/tmin/boxplot_tmin_{{ ch.col }}.png" target="_blank" class="text-xs text-sky-700 hover:underline font-medium">Abrir PNG (300 DPI)</a>
                        </div>
                        <div id="{{ ch.id }}" class="w-full" style="height: 400px;"></div>
                    </div>
                    {% endfor %}
                </div>
            </div>

        </div>

        <!-- ========================================================================= -->
        <!-- TAB 5: GUÍA METODOLÓGICA COMPLETA DE EVALUACIÓN Y VALIDACIÓN (DOCUMENTO 12) -->
        <!-- ========================================================================= -->
        <div id="tab-content-glossary" class="tab-panel hidden space-y-8">
            
            <div class="bg-white border border-slate-200 rounded-xl p-8 shadow-sm">
                <div class="prose-doc max-w-none">
                    {{ methodology_html }}
                </div>
            </div>

        </div>

    </main>

    <!-- Footer (Light Theme) -->
    <footer class="bg-slate-100 border-t border-slate-200 py-6 text-center text-xs text-slate-600 mt-12">
        <div class="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row justify-between items-center gap-2">
            <div>CDT 8.0 Climate Data Tools • Suite Regional de Centroamérica (1991–2020)</div>
            <div>Validación Holdout Ciega en 29 Estaciones • Dashboard Diagnóstico y Evaluación Regional (300 DPI)</div>
        </div>
    </footer>

    <!-- Interactive Vanilla Logic: Tab Switching, Sorting, Filtering, Modal Lightbox, Math & Diagrams -->
    <script>
        // Tab Switching
        
        const PRIMARY_BOXPLOTS = {{ plotly_boxplots_json | safe }};
        const renderedPrimaryTabs = new Set();
        let showPrimaryOutliers = false;

        function renderPrimaryBoxplots(tabId) {
            if (renderedPrimaryTabs.has(tabId) || !PRIMARY_BOXPLOTS[tabId]) return;
            renderedPrimaryTabs.add(tabId);
            for (const ch of PRIMARY_BOXPLOTS[tabId]) {
                const traces = ch.traces.map(t => Object.assign({}, t, {
                    boxpoints: 'outliers',
                    marker: Object.assign({}, t.marker, { opacity: showPrimaryOutliers ? 0.75 : 0 })
                }));
                const yaxisCfg = {
                    title: ch.unit,
                    zeroline: true,
                    zerolinecolor: '#cbd5e1',
                    gridcolor: '#f1f5f9',
                    autorange: showPrimaryOutliers || !ch.whisker_range
                };
                if (!showPrimaryOutliers && ch.whisker_range) {
                    yaxisCfg.range = ch.whisker_range;
                }
                const layout = {
                    margin: { t: 20, r: 20, b: 95, l: 60 },
                    yaxis: yaxisCfg,
                    xaxis: { tickangle: -35, tickfont: { size: 10 } },
                    showlegend: false,
                    plot_bgcolor: '#ffffff',
                    paper_bgcolor: '#ffffff',
                    shapes: ch.ref_val !== null && ch.ref_val !== undefined ? [{
                        type: 'line', xref: 'paper', x0: 0, x1: 1, y0: ch.ref_val, y1: ch.ref_val,
                        line: { color: '#dc2626', width: 1.3, dash: 'dash' }
                    }] : []
                };
                Plotly.newPlot(ch.id, traces, layout, { responsive: true, displaylogo: false });
            }
        }

        function togglePrimaryOutliers() {
            showPrimaryOutliers = !showPrimaryOutliers;
            document.querySelectorAll('.primary-outlier-btn').forEach(b => {
                b.textContent = showPrimaryOutliers ? 'Ocultar outliers' : 'Mostrar outliers';
            });
            renderedPrimaryTabs.forEach(tabId => {
                if (!PRIMARY_BOXPLOTS[tabId]) return;
                for (const ch of PRIMARY_BOXPLOTS[tabId]) {
                    Plotly.restyle(ch.id, { 'marker.opacity': showPrimaryOutliers ? 0.75 : 0 });
                    if (showPrimaryOutliers || !ch.whisker_range) {
                        Plotly.relayout(ch.id, { 'yaxis.autorange': true });
                    } else {
                        Plotly.relayout(ch.id, { 'yaxis.autorange': false, 'yaxis.range': ch.whisker_range });
                    }
                }
            });
        }


        const EXT_ROWS_DATA = {{ ext_rows_json | safe }};
        const EXT_PROFILES = {
            rain: {
                balanced: { label: 'Equilibrado (GSS)', desc: '0.35·KGE + 0.25·r + 0.20·ETS + 0.20·PBIAS_score (GSS Estándar)' },
                daily_error: { label: 'Menor Error Diario', desc: '0.40·nMAE + 0.40·nRMSE + 0.20·r' },
                bias_control: { label: 'Balance Hídrico (Sesgo)', desc: '0.45·PBIAS_score + 0.25·|1−FBI|_score + 0.30·KGE' },
                extremes: { label: 'Eventos Extremos / Ocurrencia', desc: '0.30·nRMSE + 0.30·ETS + 0.20·POD + 0.20·(1−FAR)' }
            },
            temp: {
                balanced: { label: 'Equilibrado (GSS)', desc: '0.40·KGE + 0.30·r + 0.15·nRMSE_score + 0.15·PBIAS_score (GSS Estándar)' },
                daily_error: { label: 'Menor Error Diario', desc: '0.40·nMAE + 0.40·nRMSE + 0.20·r' },
                bias_control: { label: 'Balance Térmico (Sesgo)', desc: '0.45·PBIAS_score + 0.30·KGE + 0.25·nMAE' },
                extremes: { label: 'Eventos Extremos', desc: '0.45·nRMSE + 0.30·r + 0.25·KGE' }
            }
        };

        function computeScoredRows(vkey, profileKey, isRain) {
            const rowsData = EXT_ROWS_DATA[vkey] || [];
            if (!rowsData.length) return [];
            const maxRmse = Math.max(...rowsData.map(d => d.rmse), 1e-6);
            const maxMae = Math.max(...rowsData.map(d => d.mae), 1e-6);
            const minRmse = Math.min(...rowsData.map(d => d.rmse));
            const minMae = Math.min(...rowsData.map(d => d.mae));
            const normMin = (val, mn, mx) => (mx - mn <= 1e-9) ? 1.0 : Math.max(0, Math.min(1, 1.0 - (val - mn) / (mx - mn)));

            const scored = rowsData.map(d => {
                let s = d.gss;
                const nRmse = normMin(d.rmse, minRmse, maxRmse);
                const nMae = normMin(d.mae, minMae, maxMae);
                const pbScore = Math.max(0, Math.min(1, 1.0 - Math.abs(d.pbias) / 50.0));
                const kgeC = Math.max(-1, Math.min(1, d.kge));
                const rC = Math.max(0, Math.min(1, d.r));
                if (profileKey === 'balanced') {
                    s = d.gss;
                } else if (profileKey === 'daily_error') {
                    s = 0.40 * nMae + 0.40 * nRmse + 0.20 * rC;
                } else if (profileKey === 'bias_control') {
                    if (isRain) {
                        const fbiScore = Math.max(0, Math.min(1, 1.0 - Math.abs(1.0 - d.fbi)));
                        s = 0.45 * pbScore + 0.25 * fbiScore + 0.30 * kgeC;
                    } else {
                        s = 0.45 * pbScore + 0.30 * kgeC + 0.25 * nMae;
                    }
                } else if (profileKey === 'extremes') {
                    if (isRain) {
                        s = 0.30 * nRmse + 0.30 * Math.max(0, d.ets) + 0.20 * Math.max(0, d.pod) + 0.20 * Math.max(0, 1.0 - d.far);
                    } else {
                        s = 0.45 * nRmse + 0.30 * rC + 0.25 * kgeC;
                    }
                }
                return Object.assign({}, d, { active_score: s });
            });
            scored.sort((a, b) => b.active_score - a.active_score);
            return scored;
        }

        function applyExecutivePriorityProfile(profileKey) {
            const varsMeta = [
                { vkey: 'rainfall', title: 'Precipitación (CHIRPS v2.0)', border: 'border-sky-500', accent: 'text-sky-700', isRain: true, unit: 'mm' },
                { vkey: 'rainfall_v3', title: 'Precipitación (CHIRPS v3.0)', border: 'border-teal-500', accent: 'text-teal-700', isRain: true, unit: 'mm' },
                { vkey: 'tmax', title: 'Temperatura Máxima (Tmax)', border: 'border-amber-500', accent: 'text-amber-700', isRain: false, unit: '°C' },
                { vkey: 'tmin', title: 'Temperatura Mínima (Tmin)', border: 'border-violet-500', accent: 'text-violet-700', isRain: false, unit: '°C' }
            ];
            const cfg = EXT_PROFILES.rain[profileKey];
            const badge = document.getElementById('exec-profile-badge');
            if (badge && cfg) badge.textContent = 'Perfil: ' + cfg.label;

            const cardsGrid = document.getElementById('exec-cards-grid');
            if (cardsGrid) {
                cardsGrid.innerHTML = varsMeta.map(vm => {
                    const scored = computeScoredRows(vm.vkey, profileKey, vm.isRain);
                    if (!scored.length) return '';
                    const top3 = scored.filter(d => d.is_admissible).slice(0, 3);
                    const itemsHtml = top3.map((c, idx) => {
                        const n = idx + 1;
                        const pill = n === 1 ? 'bg-emerald-600 text-white' : (n === 2 ? 'bg-indigo-600 text-white' : 'bg-pink-600 text-white');
                        return `<div class="py-2 ${idx > 0 ? 'border-t border-slate-100' : ''}">
                            <div class="flex items-center justify-between gap-1">
                                <span class="px-1.5 py-0.5 text-[10px] font-bold rounded ${pill}">#${n}</span>
                                <span class="text-[11px] font-bold text-slate-700">Índice: ${c.active_score.toFixed(3)}</span>
                            </div>
                            <div class="text-xs font-bold text-slate-900 mt-1 truncate" title="${c.experiment_id}">${c.experiment_id}</div>
                            <div class="text-[11px] text-slate-500">KGE: <b>${c.kge.toFixed(3)}</b> | r: <b>${c.r.toFixed(3)}</b> | RMSE: <b>${c.rmse.toFixed(2)}</b> ${vm.unit}</div>
                        </div>`;
                    }).join('');
                    return `<div class="bg-white border-t-4 ${vm.border} rounded-xl p-4 shadow-sm border-x border-b border-slate-200">
                        <div class="text-xs font-bold ${vm.accent} uppercase tracking-wider mb-2">${vm.title}</div>
                        ${itemsHtml}
                    </div>`;
                }).join('');
            }

            const execMetricEl = document.getElementById('exec-metric-select');
            const execMetric = execMetricEl ? execMetricEl.value : 'kge';

            for (const vm of varsMeta) {
                const plotEl = document.getElementById('exec-plot-' + vm.vkey);
                if (!plotEl) continue;
                const scored = computeScoredRows(vm.vkey, profileKey, vm.isRain);
                if (!scored.length) continue;
                const raw = scored.find(d => d.is_control);
                const top3 = scored.filter(d => d.is_admissible).slice(0, 3);
                const chartsForVar = PRIMARY_BOXPLOTS[vm.vkey] || [];
                const metricChart = chartsForVar.find(c => c.col === execMetric) || chartsForVar[0];
                if (!metricChart) continue;

                const traceByExp = {};
                for (const t of metricChart.traces) {
                    traceByExp[t.exp_id] = t;
                }

                const items = [];
                if (raw && traceByExp[raw.experiment_id]) {
                    items.push({ label: 'Control Crudo', trace: traceByExp[raw.experiment_id], fill: '#cbd5e1', line: '#64748b' });
                }
                const pCols = [
                    { fill: '#6ee7b7', line: '#059669' },
                    { fill: '#a5b4fc', line: '#4f46e5' },
                    { fill: '#fbcfe8', line: '#db2777' }
                ];
                top3.forEach((c, i) => {
                    if (traceByExp[c.experiment_id]) {
                        const shortName = '#' + (i + 1) + ' ' + c.experiment_id.replace('EXP_', '').slice(0, 15);
                        items.push({ label: shortName, trace: traceByExp[c.experiment_id], fill: pCols[i].fill, line: pCols[i].line });
                    }
                });

                const wMins = [];
                const wMaxs = [];
                const traces = items.map(it => {
                    const arr = (it.trace.y || []).slice().sort((a, b) => a - b);
                    if (arr.length) {
                        const q1 = arr[Math.floor(arr.length * 0.25)];
                        const q3 = arr[Math.floor(arr.length * 0.75)];
                        const iqr = q3 - q1;
                        const lows = arr.filter(v => v >= q1 - 1.5 * iqr);
                        const highs = arr.filter(v => v <= q3 + 1.5 * iqr);
                        wMins.push(lows.length ? lows[0] : q1);
                        wMaxs.push(highs.length ? highs[highs.length - 1] : q3);
                    }
                    return {
                        type: 'box',
                        name: it.label,
                        y: it.trace.y,
                        text: it.trace.text,
                        boxpoints: 'outliers',
                        fillcolor: it.fill,
                        line: { color: it.line, width: 1.5 },
                        marker: { color: it.line, size: 4, opacity: 0 },
                        hovertemplate: '<b>%{x}</b><br>Estación: %{text}<br>' + metricChart.title + ': %{y:.3f}<extra></extra>'
                    };
                });

                let yRange = null;
                if (wMins.length && wMaxs.length) {
                    let yMin = Math.min(...wMins);
                    let yMax = Math.max(...wMaxs);
                    if (metricChart.ref_val !== null && metricChart.ref_val !== undefined) {
                        yMin = Math.min(yMin, metricChart.ref_val);
                        yMax = Math.max(yMax, metricChart.ref_val);
                    }
                    const pad = (yMax > yMin) ? (yMax - yMin) * 0.1 : 0.2;
                    yRange = [yMin - pad, yMax + pad];
                }

                const layout = {
                    margin: { t: 18, r: 12, b: 55, l: 50 },
                    yaxis: { title: metricChart.title + ' (' + metricChart.unit + ')', range: yRange, autorange: !yRange, gridcolor: '#e2e8f0', titlefont: { size: 10 } },
                    xaxis: { tickfont: { size: 10 } },
                    showlegend: false,
                    plot_bgcolor: '#ffffff',
                    paper_bgcolor: 'rgba(0,0,0,0)',
                    shapes: metricChart.ref_val !== null && metricChart.ref_val !== undefined ? [{
                        type: 'line', xref: 'paper', x0: 0, x1: 1, y0: metricChart.ref_val, y1: metricChart.ref_val,
                        line: { color: '#dc2626', width: 1.2, dash: 'dash' }
                    }] : []
                };
                Plotly.newPlot(plotEl, traces, layout, { responsive: true, displaylogo: false });
            }
        }

        document.addEventListener('DOMContentLoaded', () => {
            renderPrimaryBoxplots('rainfall');
        });

        function applyExtendedPriorityProfile(vkey, tableId, profileKey, isRain) {
            const rowsData = EXT_ROWS_DATA[vkey];
            const table = document.getElementById(tableId);
            if (!rowsData || !table) return;

            const cfg = (isRain ? EXT_PROFILES.rain : EXT_PROFILES.temp)[profileKey];
            const descEl = document.getElementById('ext-weights-desc-' + vkey);
            if (descEl && cfg) descEl.textContent = 'Ponderación activa: ' + cfg.desc;
            const badgeEl = document.getElementById('ext-top3-badge-' + vkey);
            if (badgeEl && cfg) badgeEl.textContent = 'Perfil: ' + cfg.label;

            const maxRmse = Math.max(...rowsData.map(d => d.rmse), 1e-6);
            const maxMae = Math.max(...rowsData.map(d => d.mae), 1e-6);
            const minRmse = Math.min(...rowsData.map(d => d.rmse));
            const minMae = Math.min(...rowsData.map(d => d.mae));

            const normMin = (val, mn, mx) => (mx - mn <= 1e-9) ? 1.0 : Math.max(0, Math.min(1, 1.0 - (val - mn) / (mx - mn)));

            const scored = rowsData.map(d => {
                let s = d.gss;
                const nRmse = normMin(d.rmse, minRmse, maxRmse);
                const nMae = normMin(d.mae, minMae, maxMae);
                const pbScore = Math.max(0, Math.min(1, 1.0 - Math.abs(d.pbias) / 50.0));
                const kgeC = Math.max(-1, Math.min(1, d.kge));
                const rC = Math.max(0, Math.min(1, d.r));
                if (profileKey === 'balanced') {
                    s = d.gss;
                } else if (profileKey === 'daily_error') {
                    s = 0.40 * nMae + 0.40 * nRmse + 0.20 * rC;
                } else if (profileKey === 'bias_control') {
                    if (isRain) {
                        const fbiScore = Math.max(0, Math.min(1, 1.0 - Math.abs(1.0 - d.fbi)));
                        s = 0.45 * pbScore + 0.25 * fbiScore + 0.30 * kgeC;
                    } else {
                        s = 0.45 * pbScore + 0.30 * kgeC + 0.25 * nMae;
                    }
                } else if (profileKey === 'extremes') {
                    if (isRain) {
                        s = 0.30 * nRmse + 0.30 * Math.max(0, d.ets) + 0.20 * Math.max(0, d.pod) + 0.20 * Math.max(0, 1.0 - d.far);
                    } else {
                        s = 0.45 * nRmse + 0.30 * rC + 0.25 * kgeC;
                    }
                }
                return Object.assign({}, d, { active_score: s });
            });

            scored.sort((a, b) => b.active_score - a.active_score);
            const top3 = scored.filter(d => d.is_admissible).slice(0, 3);
            const top3Ids = top3.map(d => d.experiment_id);

            const tbody = table.querySelector('tbody');
            const trMap = {};
            Array.from(tbody.querySelectorAll('tr')).forEach(tr => {
                const eid = tr.getAttribute('data-exp-id');
                if (eid) trMap[eid] = tr;
            });

            scored.forEach((d, idx) => {
                const tr = trMap[d.experiment_id];
                if (!tr) return;
                const rankCell = tr.querySelector('.ext-rank-cell');
                if (rankCell) rankCell.textContent = '#' + (idx + 1);
                const scoreCell = tr.querySelector('.ext-score-cell');
                if (scoreCell) scoreCell.textContent = d.active_score.toFixed(3);
                tbody.appendChild(tr);
            });

            const cardsEl = document.getElementById('ext-top3-cards-' + vkey);
            if (cardsEl) {
                const unitLbl = isRain ? 'mm' : '°C';
                cardsEl.innerHTML = top3.map((c, i) => {
                    const n = i + 1;
                    const borderCls = n === 1 ? 'border-emerald-300 bg-emerald-50/50' : 'border-sky-200 bg-sky-50/30';
                    const badgeCls = n === 1 ? 'bg-emerald-600 text-white' : (n === 2 ? 'bg-sky-600 text-white' : 'bg-indigo-600 text-white');
                    const etsHtml = isRain ? ` | ETS: <b>${c.ets.toFixed(3)}</b>` : '';
                    return `<div class="rounded-xl border ${borderCls} p-3.5 shadow-sm">
                        <div class="flex items-center justify-between gap-2">
                            <span class="px-2 py-0.5 text-[10px] font-bold rounded ${badgeCls}">Sugerido #${n}</span>
                            <span class="text-xs font-bold text-slate-700">Índice: ${c.active_score.toFixed(3)}</span>
                        </div>
                        <div class="text-sm font-bold text-slate-900 mt-1.5 break-all">${c.experiment_id}</div>
                        <div class="text-xs text-slate-600 mt-1">KGE: <b>${c.kge.toFixed(3)}</b> | r: <b>${c.r.toFixed(3)}</b> | RMSE: <b>${c.rmse.toFixed(2)}</b> ${unitLbl}${etsHtml}</div>
                    </div>`;
                }).join('');
            }

            syncExtendedBoxplotColors(vkey, top3Ids, isRain);
        }

        function syncExtendedBoxplotColors(vkey, top3Ids, isRain) {
            const charts = PRIMARY_BOXPLOTS[vkey];
            if (!charts) return;
            for (const ch of charts) {
                const fills = [];
                const lines = [];
                for (const t of ch.traces) {
                    const pos = top3Ids.indexOf(t.exp_id) + 1;
                    let fc, lc;
                    if (pos === 1) { fc = '#6ee7b7'; lc = '#059669'; }
                    else if (pos === 2) { fc = '#a5b4fc'; lc = '#4f46e5'; }
                    else if (pos === 3) { fc = '#fbcfe8'; lc = '#db2777'; }
                    else if (t.is_raw) { fc = '#cbd5e1'; lc = '#64748b'; }
                    else if (isRain) { fc = '#bae6fd'; lc = '#0284c7'; }
                    else if (vkey === 'tmax') { fc = '#fde68a'; lc = '#d97706'; }
                    else { fc = '#ddd6fe'; lc = '#7c3aed'; }
                    t.fillcolor = fc;
                    t.line = Object.assign({}, t.line, { color: lc });
                    t.marker = Object.assign({}, t.marker, { color: lc });
                    fills.push(fc);
                    lines.push(lc);
                }
                if (renderedPrimaryTabs.has(vkey)) {
                    Plotly.restyle(ch.id, { fillcolor: fills, 'line.color': lines, 'marker.color': lines });
                }
            }
        }

        const EXT_V2V3_DATA = {{ list_v2_vs_v3 | tojson }};
        let renderedExtV2V3 = false;
        function renderExtendedV2V3Charts() {
            if (renderedExtV2V3 || !EXT_V2V3_DATA || !EXT_V2V3_DATA.length) return;
            renderedExtV2V3 = true;
            const x = EXT_V2V3_DATA.map(r => r.base_id.replace('EXP_', ''));
            const specs = [
                { id: 'v2v3_ext_gss', k2: 'gss_v2', k3: 'gss_v3', unit: 'Adimensional' },
                { id: 'v2v3_ext_kge', k2: 'kge_v2', k3: 'kge_v3', unit: 'Adimensional' },
                { id: 'v2v3_ext_rmse', k2: 'rmse_v2', k3: 'rmse_v3', unit: 'mm/día' },
                { id: 'v2v3_ext_ets', k2: 'ets_v2', k3: 'ets_v3', unit: 'Adimensional' }
            ];
            for (const sp of specs) {
                const traces = [
                    { type: 'bar', name: 'CHIRPS v2.0', x, y: EXT_V2V3_DATA.map(r => r[sp.k2]), marker: { color: '#93c5fd', line: { color: '#2563eb', width: 1 } } },
                    { type: 'bar', name: 'CHIRPS v3.0', x, y: EXT_V2V3_DATA.map(r => r[sp.k3]), marker: { color: '#fdba74', line: { color: '#ea580c', width: 1 } } }
                ];
                const layout = {
                    barmode: 'group',
                    margin: { t: 15, r: 15, b: 95, l: 55 },
                    yaxis: { title: sp.unit, gridcolor: '#f1f5f9' },
                    xaxis: { tickangle: -35, tickfont: { size: 10 } },
                    legend: { orientation: 'h', y: 1.12 },
                    plot_bgcolor: '#ffffff',
                    paper_bgcolor: '#ffffff'
                };
                Plotly.newPlot(sp.id, traces, layout, { responsive: true, displaylogo: false });
            }
        }

        function switchTab(tabId) {
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('hidden'));
            document.querySelectorAll('.tab-btn').forEach(b => {
                b.classList.remove('border-sky-600', 'text-sky-700', 'bg-sky-50', 'active');
                b.classList.add('border-transparent', 'text-slate-600');
            });
            
            const targetPanel = document.getElementById('tab-content-' + tabId);
            const targetBtn = document.getElementById('tab-btn-' + tabId);
            if (targetPanel) targetPanel.classList.remove('hidden');
            if (targetBtn) {
                targetBtn.classList.add('border-sky-600', 'text-sky-700', 'bg-sky-50');
                targetBtn.classList.remove('border-transparent', 'text-slate-600');
            }
            
            if (tabId === 'consolidated') {
                const profEl = document.getElementById('exec-profile-select');
                applyExecutivePriorityProfile(profEl ? profEl.value : 'balanced');
            } else if (tabId === 'chirps_v2_vs_v3') {
                renderExtendedV2V3Charts();
            } else {
                renderPrimaryBoxplots(tabId);
            }
            setTimeout(renderMath, 30);
            if (window.mermaid) {
                try { mermaid.contentLoaded(); } catch(e) {}
            }
        }

        // Table Column Sorter (Works on any table by column index)
        const sortDirections = {};
        function sortTable(tableId, colIdx, type) {
            const table = document.getElementById(tableId);
            if (!table) return;
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            
            // Toggle direction
            const key = tableId + '_' + colIdx;
            const isAsc = !sortDirections[key];
            sortDirections[key] = isAsc;

            // Update header icons
            const headers = table.querySelectorAll('th');
            headers.forEach((th, idx) => {
                const icon = th.querySelector('.sort-icon');
                if (icon) {
                    if (idx === colIdx) {
                        icon.textContent = isAsc ? '▲' : '▼';
                        icon.style.color = '#0284c7';
                    } else {
                        icon.textContent = '⇅';
                        icon.style.color = '#94a3b8';
                    }
                }
            });

            rows.sort((a, b) => {
                const cellA = a.children[colIdx]?.innerText.trim() || '';
                const cellB = b.children[colIdx]?.innerText.trim() || '';
                
                if (type === 'num') {
                    const cleanA = cellA.replace(/[^0-9.-]/g, '');
                    const cleanB = cellB.replace(/[^0-9.-]/g, '');
                    const numA = cleanA !== '' ? parseFloat(cleanA) : -999999;
                    const numB = cleanB !== '' ? parseFloat(cleanB) : -999999;
                    return isAsc ? numA - numB : numB - numA;
                } else {
                    return isAsc ? cellA.localeCompare(cellB) : cellB.localeCompare(cellA);
                }
            });

            // Re-append sorted rows
            rows.forEach(r => tbody.appendChild(r));
        }

        // Table Instant Filter
        function filterTable(tableId, inputId) {
            const query = (document.getElementById(inputId)?.value || '').toLowerCase();
            const table = document.getElementById(tableId);
            if (!table) return;
            const rows = table.querySelectorAll('tbody tr');
            rows.forEach(r => {
                const text = r.innerText.toLowerCase();
                r.style.display = text.includes(query) ? '' : 'none';
            });
        }

        // Modal Lightbox
        function openModal(imgSrc, caption) {
            const modal = document.getElementById('imgModal');
            const modalImg = document.getElementById('modalImg');
            const modalCaption = document.getElementById('modalCaption');
            if (modal && modalImg) {
                modalImg.src = imgSrc;
                if (modalCaption) modalCaption.textContent = caption || 'Figura Diagnóstica (300 DPI)';
                modal.style.display = 'block';
            }
        }
        function closeModal() {
            const modal = document.getElementById('imgModal');
            if (modal) modal.style.display = 'none';
        }
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') closeModal();
        });

        // KaTeX Math Rendering Engine (Strict delimiters: only $$ and $)
        function renderMath() {
            if (window.renderMathInElement) {
                try {
                    renderMathInElement(document.body, {
                        delimiters: [
                            {left: '$$', right: '$$', display: true},
                            {left: '$', right: '$', display: false}
                        ],
                        ignoredTags: ["script", "noscript", "style", "textarea", "pre", "code", "option"],
                        throwOnError: false
                    });
                } catch(e) {
                    console.error('KaTeX render error:', e);
                }
            }
        }

        // Initialize Mermaid for Flowcharts
        if (window.mermaid) {
            mermaid.initialize({
                startOnLoad: true,
                theme: 'neutral',
                fontFamily: 'Inter, sans-serif'
            });
        }

        // Render on page load
        document.addEventListener('DOMContentLoaded', () => {
            renderMath();
            if (window.mermaid) {
                try { mermaid.contentLoaded(); } catch(e) {}
            }
        });
        window.addEventListener('load', renderMath);
    </script>
</body>
</html>
"""

    tmpl = Template(html_template)
    rendered_html = tmpl.render(
        timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        win_rain=win_rain,
        win_rain_v3=win_rain_v3,
        win_tmax=win_tmax,
        win_tmin=win_tmin,
        list_rain=list_rain,
        list_rain_v3=list_rain_v3,
        list_v2_vs_v3=list_v2_vs_v3,
        list_tmax=list_tmax,
        list_tmin=list_tmin,
        list_all=list_all,
        fig_rain=figures_map.get("rainfall", {}),
        fig_rain_v3=figures_map.get("rainfall_v3", {}),
        fig_tmax=figures_map.get("tmax", {}),
        fig_tmin=figures_map.get("tmin", {}),
        comp_overview=comparison_figures.get("overview", "figures/comparisons_winner_vs_raw/comparison_all_variables_executive_summary.png"),
        comp_v2_vs_v3=comparison_figures.get("chirps_v2_vs_v3", "figures/comparisons_winner_vs_raw/comparison_chirps_v2_vs_v3_head_to_head.png"),
        methodology_html=methodology_html,
        plotly_boxplots=plotly_boxplots,
        top3_by_var=top3_by_var,
        ext_rows_json=json.dumps(ext_rows_by_var),
        plotly_boxplots_json=json.dumps(plotly_boxplots),
    )

    with open(out_p, "w", encoding="utf-8") as f:
        f.write(rendered_html)
    print(f"  [DASHBOARD] Clean Light-Theme Static Dashboard generated: {out_p}")
    return str(out_p)
