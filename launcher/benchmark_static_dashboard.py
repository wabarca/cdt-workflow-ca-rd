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
    <title>CDT 8.0 • Benchmark Regional Centroamérica (1991–2020)</title>
    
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

    <!-- Header (Light Theme) -->
    <header class="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-sm">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
            <div>
                <div class="flex items-center gap-2">
                    <span class="bg-sky-600 text-white text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded">CDT 8.0</span>
                    <span class="text-xs text-sky-700 font-bold font-mono">Suite Regional de Reconstrucción de Mallas</span>
                </div>
                <h1 class="text-xl sm:text-2xl font-black tracking-tight text-slate-900 mt-1">
                    Centroamérica: Evaluación y Benchmark de Experimentos
                </h1>
                <p class="text-xs text-slate-500">
                    Validación independiente en 29 estaciones ciegas (1991–2020) • Tablas y Figuras Diagnósticas de Alta Resolución (300 DPI)
                </p>
            </div>
            <div class="flex items-center gap-3">
                <a href="benchmark_extended_leaderboard_summary.csv" download class="inline-flex items-center gap-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs px-3 py-1.5 rounded-lg border border-slate-300 transition font-medium">
                    <span>📊 Descargar CSV</span>
                </a>
                <a href="benchmark_leaderboard.json" download class="inline-flex items-center gap-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs px-3 py-1.5 rounded-lg border border-slate-300 transition font-medium">
                    <span>💾 JSON</span>
                </a>
                <span class="text-[11px] text-slate-400 font-mono hidden lg:inline">{{ timestamp }}</span>
            </div>
        </div>

        <!-- Navigation Tabs -->
        <nav class="max-w-7xl mx-auto px-4 sm:px-6 flex overflow-x-auto space-x-1 border-t border-slate-100">
            <button onclick="switchTab('consolidated')" id="tab-btn-consolidated" class="tab-btn active px-4 py-2.5 text-xs whitespace-nowrap transition">
                🌟 Resumen Ejecutivo Multivariable
            </button>
            {% if list_rain %}
            <button onclick="switchTab('rainfall')" id="tab-btn-rainfall" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                🌧️ Precipitación (CHIRPS v2.0)
            </button>
            {% endif %}
            {% if list_rain_v3 %}
            <button onclick="switchTab('rainfall_v3')" id="tab-btn-rainfall_v3" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                🌧️ Precipitación (CHIRPS v3.0)
            </button>
            {% endif %}
            {% if list_v2_vs_v3 %}
            <button onclick="switchTab('chirps_v2_vs_v3')" id="tab-btn-chirps_v2_vs_v3" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                ⚖️ Comparativa CHIRPS v2 vs. v3
            </button>
            {% endif %}
            {% if list_tmax %}
            <button onclick="switchTab('tmax')" id="tab-btn-tmax" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                ☀️ Temperatura Máxima (CHIRTS)
            </button>
            {% endif %}
            {% if list_tmin %}
            <button onclick="switchTab('tmin')" id="tab-btn-tmin" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                🌙 Temperatura Mínima (CHIRTS)
            </button>
            {% endif %}
            <button onclick="switchTab('glossary')" id="tab-btn-glossary" class="tab-btn px-4 py-2.5 text-xs whitespace-nowrap transition">
                📖 Definición e Interpretación
            </button>
        </nav>
    </header>

    <!-- Main Container -->
    <main class="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-8">

        <!-- ========================================================================= -->
        <!-- TAB 1: RESUMEN EJECUTIVO MULTIVARIABLE (LIGHT THEME) -->
        <!-- ========================================================================= -->
        <div id="tab-content-consolidated" class="tab-panel space-y-8">
            
            <!-- Cards de los Ganadores Oficiales -->
            <div class="grid grid-cols-1 {% if win_rain_v3 %}md:grid-cols-4{% else %}md:grid-cols-3{% endif %} gap-5">
                
                {% if win_rain %}
                <!-- Winner Rain Card (CHIRPS v2.0) -->
                <div class="bg-white border-t-4 border-sky-500 rounded-xl p-5 shadow-sm border-x border-b border-slate-200">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-bold text-sky-700 uppercase tracking-wider">Precipitación (CHIRPS v2.0)</span>
                        <span class="bg-sky-100 text-sky-800 text-[10px] font-bold px-2 py-0.5 rounded border border-sky-300">Rango #01</span>
                    </div>
                    <div class="font-bold text-base text-slate-900 truncate" title="{{ win_rain.experiment_id }}">{{ win_rain.experiment_id }}</div>
                    <p class="text-[11px] text-slate-500 mt-1 line-clamp-2">{{ win_rain.description }}</p>
                    <div class="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-100 text-center">
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">GSS</div>
                            <div class="text-xs font-bold text-sky-700">{{ "%.3f"|format(win_rain.global_skill_score) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">KGE</div>
                            <div class="text-xs font-bold text-slate-900">{{ "%.3f"|format(win_rain.kge) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">RMSE</div>
                            <div class="text-xs font-bold text-emerald-700">{{ "%.2f"|format(win_rain.rmse) }} <span class="text-[8px]">mm</span></div>
                        </div>
                    </div>
                </div>
                {% endif %}

                {% if win_rain_v3 %}
                <!-- Winner Rain v3 Card (CHIRPS v3.0) -->
                <div class="bg-white border-t-4 border-teal-500 rounded-xl p-5 shadow-sm border-x border-b border-slate-200">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-bold text-teal-700 uppercase tracking-wider">Precipitación (CHIRPS v3.0)</span>
                        <span class="bg-teal-100 text-teal-800 text-[10px] font-bold px-2 py-0.5 rounded border border-teal-300">Rango #01</span>
                    </div>
                    <div class="font-bold text-base text-slate-900 truncate" title="{{ win_rain_v3.experiment_id }}">{{ win_rain_v3.experiment_id }}</div>
                    <p class="text-[11px] text-slate-500 mt-1 line-clamp-2">{{ win_rain_v3.description }}</p>
                    <div class="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-100 text-center">
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">GSS</div>
                            <div class="text-xs font-bold text-teal-700">{{ "%.3f"|format(win_rain_v3.global_skill_score) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">KGE</div>
                            <div class="text-xs font-bold text-slate-900">{{ "%.3f"|format(win_rain_v3.kge) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">RMSE</div>
                            <div class="text-xs font-bold text-emerald-700">{{ "%.2f"|format(win_rain_v3.rmse) }} <span class="text-[8px]">mm</span></div>
                        </div>
                    </div>
                </div>
                {% endif %}

                {% if win_tmax %}
                <!-- Winner Tmax Card -->
                <div class="bg-white border-t-4 border-amber-500 rounded-xl p-5 shadow-sm border-x border-b border-slate-200">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-bold text-amber-700 uppercase tracking-wider">Temperatura Máxima</span>
                        <span class="bg-emerald-100 text-emerald-800 text-[10px] font-bold px-2 py-0.5 rounded border border-emerald-300">Ganador Climatológico</span>
                    </div>
                    <div class="font-bold text-base text-slate-900 truncate" title="{{ win_tmax.experiment_id }}">{{ win_tmax.experiment_id }}</div>
                    <p class="text-[11px] text-slate-500 mt-1 line-clamp-2">{{ win_tmax.description }}</p>
                    <div class="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-100 text-center">
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">GSS</div>
                            <div class="text-xs font-bold text-amber-700">{{ "%.3f"|format(win_tmax.global_skill_score) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">KGE</div>
                            <div class="text-xs font-bold text-slate-900">{{ "%.3f"|format(win_tmax.kge) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">RMSE</div>
                            <div class="text-xs font-bold text-emerald-700">{{ "%.2f"|format(win_tmax.rmse) }} <span class="text-[8px]">°C</span></div>
                        </div>
                    </div>
                </div>
                {% endif %}

                {% if win_tmin %}
                <!-- Winner Tmin Card -->
                <div class="bg-white border-t-4 border-violet-500 rounded-xl p-5 shadow-sm border-x border-b border-slate-200">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-bold text-violet-700 uppercase tracking-wider">Temperatura Mínima</span>
                        <span class="bg-violet-100 text-violet-800 text-[10px] font-bold px-2 py-0.5 rounded border border-violet-300">Rango #01</span>
                    </div>
                    <div class="font-bold text-base text-slate-900 truncate" title="{{ win_tmin.experiment_id }}">{{ win_tmin.experiment_id }}</div>
                    <p class="text-[11px] text-slate-500 mt-1 line-clamp-2">{{ win_tmin.description }}</p>
                    <div class="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-100 text-center">
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">GSS</div>
                            <div class="text-xs font-bold text-violet-700">{{ "%.3f"|format(win_tmin.global_skill_score) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">KGE</div>
                            <div class="text-xs font-bold text-slate-900">{{ "%.3f"|format(win_tmin.kge) }}</div>
                        </div>
                        <div class="bg-slate-50 p-1.5 rounded">
                            <div class="text-[9px] uppercase text-slate-400 font-semibold">RMSE</div>
                            <div class="text-xs font-bold text-emerald-700">{{ "%.2f"|format(win_tmin.rmse) }} <span class="text-[8px]">°C</span></div>
                        </div>
                    </div>
                </div>
                {% endif %}

            </div>

            <!-- Síntesis Comparativa Multivariable -->
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-slate-100 pb-3">
                    <div>
                        <h3 class="font-bold text-base text-slate-900">Síntesis Diagnóstica: Rejilla Original vs. Experimento Ganador</h3>
                        <p class="text-xs text-slate-500">Comparativa consolidada en las 29 estaciones independientes holdout (1991–2020)</p>
                    </div>
                    <a href="{{ comp_overview }}" download class="inline-flex items-center gap-1.5 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-4 py-2 rounded-lg transition shadow-sm">
                        <span>⬇️ Descargar Síntesis (300 DPI)</span>
                    </a>
                </div>
                <div class="bg-slate-50 rounded-lg p-3 border border-slate-200 flex justify-center cursor-pointer hover:border-slate-400 transition" onclick="openModal('{{ comp_overview }}', 'Síntesis Ejecutiva Multivariable (Lluvia, Tmax, Tmin)')">
                    <img src="{{ comp_overview }}" alt="Síntesis Ejecutiva de Desempeño" class="rounded max-h-[520px] object-contain shadow-sm">
                </div>
                <p class="text-[11px] text-slate-500 text-center italic">Haga clic en la imagen para ampliar en alta definición.</p>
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
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">🏆 Ganador Climatológico</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td>{{ "%.3f"|format(e.global_skill_score) }}</td>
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
        <div id="tab-content-rainfall" class="tab-panel hidden space-y-8">
            
            <!-- Winner Highlight Card (Light Theme) -->
            {% if win_rain %}
            <div class="bg-gradient-to-r from-sky-50 via-white to-sky-50 border border-sky-300 rounded-xl p-6 shadow-sm relative overflow-hidden">
                <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 relative z-10">
                    <div>
                        <div class="flex items-center gap-2 mb-1">
                            <span class="bg-sky-600 text-white text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded">Experimento Óptimo Seleccionado</span>
                            <span class="text-xs text-sky-800 font-mono font-bold">Rango #01 en Precipitación Diaria</span>
                        </div>
                        <h2 class="text-2xl font-black text-slate-900 tracking-tight">{{ win_rain.experiment_id }}</h2>
                        <p class="text-xs text-slate-600 max-w-2xl mt-1 leading-relaxed">{{ win_rain.description }}</p>
                    </div>
                    <div class="grid grid-cols-4 gap-3 bg-white rounded-lg p-3 border border-sky-200 text-center shadow-sm">
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">GSS</div>
                            <div class="text-base font-bold text-sky-700">{{ "%.3f"|format(win_rain.global_skill_score) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">KGE</div>
                            <div class="text-base font-bold text-slate-900">{{ "%.3f"|format(win_rain.kge) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">Pearson r</div>
                            <div class="text-base font-bold text-slate-700">{{ "%.3f"|format(win_rain.r) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">RMSE</div>
                            <div class="text-base font-bold text-emerald-700">{{ "%.2f"|format(win_rain.rmse) }} <span class="text-[9px]">mm</span></div>
                        </div>
                    </div>
                </div>
            </div>
            {% endif %}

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
                    <input type="text" id="searchRain" onkeyup="filterTable('tableRain', 'searchRain')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-sky-500 focus:bg-white transition">
                </div>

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
                            <tr class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">🏆 Ganador Climatológico</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td>{{ "%.3f"|format(e.global_skill_score) }}</td>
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
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes) sobre las estaciones holdout. Ganador propuesto en verde y control crudo en gris.</p>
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
            
            {% if win_rain_v3 %}
            <div class="bg-gradient-to-r from-teal-50 via-white to-teal-50 border border-teal-300 rounded-xl p-6 shadow-sm relative overflow-hidden">
                <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 relative z-10">
                    <div>
                        <div class="flex items-center gap-2 mb-1">
                            <span class="bg-teal-600 text-white text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded">Experimento Óptimo Seleccionado (CHIRPS v3.0)</span>
                            <span class="text-xs text-teal-800 font-mono font-bold">Rango #01 en Precipitación Diaria (CHIRPS v3.0)</span>
                        </div>
                        <h2 class="text-2xl font-black text-slate-900 tracking-tight">{{ win_rain_v3.experiment_id }}</h2>
                        <p class="text-xs text-slate-600 max-w-2xl mt-1 leading-relaxed">{{ win_rain_v3.description }}</p>
                    </div>
                    <div class="grid grid-cols-4 gap-3 bg-white rounded-lg p-3 border border-teal-200 text-center shadow-sm">
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">GSS</div>
                            <div class="text-base font-bold text-teal-700">{{ "%.3f"|format(win_rain_v3.global_skill_score) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">KGE</div>
                            <div class="text-base font-bold text-slate-900">{{ "%.3f"|format(win_rain_v3.kge) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">Pearson r</div>
                            <div class="text-base font-bold text-slate-700">{{ "%.3f"|format(win_rain_v3.r) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">RMSE</div>
                            <div class="text-base font-bold text-emerald-700">{{ "%.2f"|format(win_rain_v3.rmse) }} <span class="text-[9px]">mm</span></div>
                        </div>
                    </div>
                </div>
            </div>
            {% endif %}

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
                    <input type="text" id="searchRainV3" onkeyup="filterTable('tableRainV3', 'searchRainV3')" placeholder="🔍 Filtrar experimento v3..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-teal-500 focus:bg-white transition">
                </div>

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
                            <tr class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">🏆 Ganador Climatológico</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original v3.0</span>
                                    {% endif %}
                                </td>
                                <td>{{ "%.3f"|format(e.global_skill_score) }}</td>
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
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes) sobre las estaciones holdout. Ganador propuesto en verde y control crudo en gris.</p>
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
        <div id="tab-content-chirps_v2_vs_v3" class="tab-panel hidden space-y-8">
            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-slate-100 pb-3">
                    <div>
                        <h3 class="font-bold text-base text-slate-900">Comparativa Pareada Directa: CHIRPS v2.0 vs. CHIRPS v3.0 (R00–R15)</h3>
                        <p class="text-xs text-slate-500">Evaluación bajo configuraciones idénticas de corrección de sesgo y fusión espacial en las estaciones holdout independientes</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <a href="benchmark_extended_chirps_v2_vs_v3_comparison.csv" download class="inline-flex items-center gap-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold px-3 py-2 rounded-lg border border-slate-300 transition">
                            <span>📊 CSV Pareado</span>
                        </a>
                        <a href="{{ comp_v2_vs_v3 }}" download class="inline-flex items-center gap-1.5 bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold px-4 py-2 rounded-lg transition shadow-sm">
                            <span>⬇️ Descargar Figura (300 DPI)</span>
                        </a>
                    </div>
                </div>
                <div class="bg-slate-50 rounded-lg p-3 border border-slate-200 flex justify-center cursor-pointer hover:border-slate-400 transition" onclick="openModal('{{ comp_v2_vs_v3 }}', 'Comparativa Directa CHIRPS v2.0 vs. CHIRPS v3.0 (R00–R15)')">
                    <img src="{{ comp_v2_vs_v3 }}" alt="Comparativa CHIRPS v2 vs v3" class="rounded max-h-[600px] object-contain shadow-sm">
                </div>
            </div>

            <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2">
                    <div>
                        <h3 class="font-bold text-sm text-slate-900 flex items-center gap-2">
                            <span>📋 Tabla Comparativa Pareada por Experimento: CHIRPS v2.0 vs. CHIRPS v3.0</span>
                            <span class="bg-teal-100 text-teal-800 border border-teal-300 text-[10px] font-mono px-2 py-0.5 rounded">{{ list_v2_vs_v3|length }} Pares Evaluados</span>
                        </h3>
                        <p class="text-[11px] text-slate-500">Δ KGE positivo (verde) indica que CHIRPS v3.0 supera a CHIRPS v2.0 bajo el mismo algoritmo.</p>
                    </div>
                    <input type="text" id="searchV2V3" onkeyup="filterTable('tableV2V3', 'searchV2V3')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-teal-500 focus:bg-white transition">
                </div>

                <div class="overflow-x-auto">
                    <table id="tableV2V3" class="data-table w-full text-xs">
                        <thead>
                            <tr>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 0, 'str')">Experimento Base <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 1, 'num')">KGE v2.0 <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 2, 'num')">KGE v3.0 <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 3, 'num')">Δ KGE (v3 - v2) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 4, 'num')">RMSE v2.0 (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 5, 'num')">RMSE v3.0 (mm) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 6, 'num')">Δ RMSE (v3 - v2) <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 7, 'num')">ETS v2.0 <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 8, 'num')">ETS v3.0 <span class="sort-icon">⇅</span></th>
                                <th class="sortable-th" onclick="sortTable('tableV2V3', 9, 'str')">Versión Superior <span class="sort-icon">⇅</span></th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for p in list_v2_vs_v3 %}
                            <tr class="{% if p.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-mono text-left font-medium">{{ p.base_id }}</td>
                                <td>{{ "%.3f"|format(p.kge_v2) }}</td>
                                <td>{{ "%.3f"|format(p.kge_v3) }}</td>
                                <td class="{% if p.delta_kge > 0.001 %}text-emerald-700 font-bold{% elif p.delta_kge < -0.001 %}text-sky-700 font-bold{% else %}text-slate-500{% endif %}">
                                    {{ "%+.3f"|format(p.delta_kge) }}
                                </td>
                                <td>{{ "%.2f"|format(p.rmse_v2) }}</td>
                                <td>{{ "%.2f"|format(p.rmse_v3) }}</td>
                                <td class="{% if p.delta_rmse < -0.01 %}text-emerald-700 font-bold{% elif p.delta_rmse > 0.01 %}text-rose-700{% else %}text-slate-500{% endif %}">
                                    {{ "%+.2f"|format(p.delta_rmse) }}
                                </td>
                                <td>{{ "%.3f"|format(p.ets_v2) }}</td>
                                <td>{{ "%.3f"|format(p.ets_v3) }}</td>
                                <td>
                                    {% if p.better_version == "CHIRPS v3.0" %}
                                    <span class="bg-teal-100 text-teal-800 text-[10px] px-2 py-0.5 rounded border border-teal-300 font-bold">CHIRPS v3.0</span>
                                    {% elif p.better_version == "CHIRPS v2.0" %}
                                    <span class="bg-sky-100 text-sky-800 text-[10px] px-2 py-0.5 rounded border border-sky-300 font-bold">CHIRPS v2.0</span>
                                    {% else %}
                                    <span class="bg-slate-100 text-slate-600 text-[10px] px-2 py-0.5 rounded border border-slate-300">Empate</span>
                                    {% endif %}
                                </td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
        {% endif %}

        <!-- ========================================================================= -->
        <!-- TAB 3: TEMPERATURA MÁXIMA (CHIRTS) -->
        <!-- ========================================================================= -->
        <div id="tab-content-tmax" class="tab-panel hidden space-y-8">
            
            <!-- Winner Highlight Card (Tmax) -->
            {% if win_tmax %}
            <div class="bg-gradient-to-r from-amber-50 via-white to-amber-50 border border-amber-300 rounded-xl p-6 shadow-sm relative overflow-hidden">
                <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 relative z-10">
                    <div>
                        <div class="flex items-center gap-2 mb-1">
                            <span class="bg-emerald-600 text-white text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded">Ganador Físico Oficial</span>
                            <span class="text-xs text-emerald-800 font-mono font-bold">Acoplamiento Orográfico DEM Validado</span>
                        </div>
                        <h2 class="text-2xl font-black text-slate-900 tracking-tight">{{ win_tmax.experiment_id }}</h2>
                        <p class="text-xs text-slate-600 max-w-2xl mt-1 leading-relaxed">{{ win_tmax.description }}</p>
                    </div>
                    <div class="grid grid-cols-4 gap-3 bg-white rounded-lg p-3 border border-amber-200 text-center shadow-sm">
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">GSS</div>
                            <div class="text-base font-bold text-amber-700">{{ "%.3f"|format(win_tmax.global_skill_score) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">KGE</div>
                            <div class="text-base font-bold text-slate-900">{{ "%.3f"|format(win_tmax.kge) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">Pearson r</div>
                            <div class="text-base font-bold text-slate-700">{{ "%.3f"|format(win_tmax.r) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">RMSE</div>
                            <div class="text-base font-bold text-emerald-700">{{ "%.2f"|format(win_tmax.rmse) }} <span class="text-[9px]">°C</span></div>
                        </div>
                    </div>
                </div>
            </div>
            {% endif %}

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
                    <input type="text" id="searchTmax" onkeyup="filterTable('tableTmax', 'searchTmax')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-amber-500 focus:bg-white transition">
                </div>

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
                            <tr class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">🏆 Ganador Climatológico</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td>{{ "%.3f"|format(e.global_skill_score) }}</td>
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
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes) sobre las estaciones holdout. Ganador propuesto en verde y control crudo en gris.</p>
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
            {% if win_tmin %}
            <div class="bg-gradient-to-r from-violet-50 via-white to-violet-50 border border-violet-300 rounded-xl p-6 shadow-sm relative overflow-hidden">
                <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 relative z-10">
                    <div>
                        <div class="flex items-center gap-2 mb-1">
                            <span class="bg-violet-600 text-white text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded">Experimento Óptimo Seleccionado</span>
                            <span class="text-xs text-violet-800 font-mono font-bold">Rango #01 en Temp. Mínima</span>
                        </div>
                        <h2 class="text-2xl font-black text-slate-900 tracking-tight">{{ win_tmin.experiment_id }}</h2>
                        <p class="text-xs text-slate-600 max-w-2xl mt-1 leading-relaxed">{{ win_tmin.description }}</p>
                    </div>
                    <div class="grid grid-cols-4 gap-3 bg-white rounded-lg p-3 border border-violet-200 text-center shadow-sm">
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">GSS</div>
                            <div class="text-base font-bold text-violet-700">{{ "%.3f"|format(win_tmin.global_skill_score) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">KGE</div>
                            <div class="text-base font-bold text-slate-900">{{ "%.3f"|format(win_tmin.kge) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">Pearson r</div>
                            <div class="text-base font-bold text-slate-700">{{ "%.3f"|format(win_tmin.r) }}</div>
                        </div>
                        <div class="px-2">
                            <div class="text-[10px] uppercase text-slate-500 font-semibold">RMSE</div>
                            <div class="text-base font-bold text-emerald-700">{{ "%.2f"|format(win_tmin.rmse) }} <span class="text-[9px]">°C</span></div>
                        </div>
                    </div>
                </div>
            </div>
            {% endif %}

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
                    <input type="text" id="searchTmin" onkeyup="filterTable('tableTmin', 'searchTmin')" placeholder="🔍 Filtrar experimento..." class="bg-slate-50 border border-slate-300 rounded px-3 py-1.5 text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:border-violet-500 focus:bg-white transition">
                </div>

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
                            <tr class="{% if e.is_winner %}bg-emerald-50 text-emerald-950 font-bold{% elif e.is_control %}bg-slate-100 text-slate-800 font-semibold{% endif %}">
                                <td class="font-mono">#{{ e.rank }}</td>
                                <td class="font-mono text-left font-medium">
                                    <span>{{ e.experiment_id }}</span>
                                    {% if e.is_winner %}
                                    <span class="ml-1.5 bg-emerald-100 text-emerald-800 text-[10px] px-1.5 py-0.5 rounded border border-emerald-300 font-bold">🏆 Ganador Climatológico</span>
                                    {% elif "Baseline" in e.experiment_id %}
                                    <span class="ml-1.5 bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.5 rounded border border-amber-300 font-bold">📐 Línea Base 2D</span>
                                    {% elif "_IDW_" in e.experiment_id %}
                                    <span class="ml-1.5 bg-rose-100 text-rose-800 text-[10px] px-1.5 py-0.5 rounded border border-rose-300 font-bold">🚫 Ojos de Buey (IDW)</span>
                                    {% elif e.is_control %}
                                    <span class="ml-1.5 bg-slate-200 text-slate-700 text-[10px] px-1.5 py-0.5 rounded border border-slate-300 font-bold">⚡ Rejilla Original</span>
                                    {% endif %}
                                </td>
                                <td>{{ "%.3f"|format(e.global_skill_score) }}</td>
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
                        <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes) sobre las estaciones holdout. Ganador propuesto en verde y control crudo en gris.</p>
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

        function switchTab(tabId) {
            document.querySelectorAll('.tab-panel').forEach(p => p.classList.add('hidden'));
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            
            const targetPanel = document.getElementById('tab-content-' + tabId);
            const targetBtn = document.getElementById('tab-btn-' + tabId);
            if (targetPanel) targetPanel.classList.remove('hidden');
            if (targetBtn) targetBtn.classList.add('active');
            
            // Re-render math and mermaid when switching tab
            renderPrimaryBoxplots(tabId);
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
        plotly_boxplots_json=json.dumps(plotly_boxplots),
    )

    with open(out_p, "w", encoding="utf-8") as f:
        f.write(rendered_html)
    print(f"  [DASHBOARD] Clean Light-Theme Static Dashboard generated: {out_p}")
    return str(out_p)
