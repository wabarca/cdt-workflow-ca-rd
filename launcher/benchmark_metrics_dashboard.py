"""Simplified Statistical & Distribution Metrics Benchmark Reporter.

Computes per-station bias, dispersion, quantile, correlation, and wet-day
frequency metrics across all evaluated CDT experiments (1991-2020), ranks
admissible configurations using a differentiated composite performance index,
generates 300 DPI comparative boxplots (clean box-and-whisker view), builds
a paired CHIRPS v2.0 vs. v3.0 comparison, and compiles a standalone interactive
HTML report (benchmark_report_metrics.html).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import datetime
import json
import multiprocessing
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from launcher.station_manager import evaluate_netcdf_against_stations


# =============================================================================
# 1. METRIC DEFINITIONS & METADATA
# =============================================================================

RAIN_METRICS: List[Tuple[str, str, str, Optional[float]]] = [
    ("mean_bias", "Mean Bias", "mm/día", 0.0),
    ("pbias", "PBIAS", "%", 0.0),
    ("mae", "MAE", "mm/día", 0.0),
    ("rmse", "RMSE", "mm/día", 0.0),
    ("r_spearman", "Correlación (Spearman)", "Adimensional", 1.0),
    ("var_bias", "Variance Bias", "mm²", 0.0),
    ("std_bias", "Std Bias", "mm/día", 0.0),
    ("p95_bias", "P95 Bias", "mm/día", 0.0),
    ("p90_bias", "P90 Bias", "mm/día", 0.0),
    ("p10_bias", "P10 Bias", "mm/día", 0.0),
    ("wet_days_bias", "Wet Days Bias (≥ 1 mm)", "días/año", 0.0),
]

TEMP_METRICS: List[Tuple[str, str, str, Optional[float]]] = [
    ("mean_bias", "Mean Bias", "°C", 0.0),
    ("mae", "MAE", "°C", 0.0),
    ("rmse", "RMSE", "°C", 0.0),
    ("r", "Correlación (Pearson)", "Adimensional", 1.0),
    ("var_bias", "Variance Bias", "°C²", 0.0),
    ("p90_bias", "P90 Bias", "°C", 0.0),
    ("p10_bias", "P10 Bias", "°C", 0.0),
]

PRIMARY_RAIN_METRICS: List[Tuple[str, str, str, Optional[float]]] = [
    ("kge", "Eficiencia KGE (2012)", "Adimensional", 1.0),
    ("r", "Correlación de Pearson (r)", "Adimensional", 1.0),
    ("r2", "Coeficiente de Determinación (R²)", "Adimensional", 1.0),
    ("rmse", "RMSE", "mm/día", 0.0),
    ("mae", "MAE", "mm/día", 0.0),
    ("pbias", "PBIAS", "%", 0.0),
    ("pod", "POD (Prob. de Detección)", "Adimensional", 1.0),
    ("far", "FAR (Razón de Falsas Alarmas)", "Adimensional", 0.0),
    ("fbi", "FBI (Sesgo de Frecuencia)", "Adimensional", 1.0),
    ("ets", "ETS (Amenaza Equitativa)", "Adimensional", 1.0),
    ("hss", "HSS (Habilidad de Heidke)", "Adimensional", 1.0),
]

PRIMARY_TEMP_METRICS: List[Tuple[str, str, str, Optional[float]]] = [
    ("kge", "Eficiencia KGE (2012)", "Adimensional", 1.0),
    ("r", "Correlación de Pearson (r)", "Adimensional", 1.0),
    ("r2", "Coeficiente de Determinación (R²)", "Adimensional", 1.0),
    ("rmse", "RMSE", "°C", 0.0),
    ("mae", "MAE", "°C", 0.0),
    ("pbias", "PBIAS", "%", 0.0),
]

REQUIRED_DIST_COLS = {
    "mean_bias",
    "r_spearman",
    "var_bias",
    "std_bias",
    "p10_bias",
    "p90_bias",
    "p95_bias",
}

VAR_TITLES = {
    "rainfall": "Precipitación Diaria — CHIRPS v2.0",
    "rainfall_v3": "Precipitación Diaria — CHIRPS v3.0",
    "tmax": "Temperatura Máxima Diaria (Tmax)",
    "tmin": "Temperatura Mínima Diaria (Tmin)",
}


def _infer_var_type(exp_dir: Path) -> Tuple[str, str]:
    exp_id = exp_dir.name
    if re.search(r"EXP_TX\d+", exp_id, re.IGNORECASE) or "tmax" in exp_id.lower():
        var_type = "tmax"
    elif re.search(r"EXP_TN\d+", exp_id, re.IGNORECASE) or "tmin" in exp_id.lower():
        var_type = "tmin"
    elif exp_id.lower().endswith("_v3") or "chirps_v3" in exp_id.lower() or "chirpsv3" in exp_id.lower():
        var_type = "rainfall_v3"
    else:
        var_type = "rainfall"

    desc = exp_id.replace("_", " ")
    manifest_path = exp_dir / "manifest.json"
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as mf:
                mdata = json.load(mf)
            vt = str(mdata.get("variable_type", var_type)).lower()
            if exp_id.lower().endswith("_v3") and vt in ("rainfall", "precip", "rain"):
                vt = "rainfall_v3"
            var_type = vt
            desc = mdata.get("description", desc)
        except Exception:
            pass
    return var_type, desc


def _resolve_raw_nc(exp_id: str, region: str) -> Optional[Path]:
    raw_dir = root_dir / "data" / "raw_netcdf"
    if not raw_dir.exists():
        return None
    reg_suffix = "centroamerica" if region.lower() == "ca" else "la_espanola"
    eid = exp_id.lower()
    if "r00" in eid and "v3" in eid:
        cand = raw_dir / f"chirpsv3_ca-rd_1991_2020_{reg_suffix}.nc"
    elif "r00" in eid:
        cand = raw_dir / f"chirpsv2_ca-rd_1991-2020_{reg_suffix}.nc"
    elif "tx00" in eid:
        cand = raw_dir / f"CHIRTS-ERA5.daily_Tmax.1991-2020_{reg_suffix}.nc"
    elif "tn00" in eid:
        cand = raw_dir / f"CHIRTS-ERA5.daily_Tmin.1991-2020_{reg_suffix}.nc"
    else:
        return None
    return cand if cand.exists() else None


def _short_label(exp_id: str) -> str:
    """Compact readable experiment label for axis ticks."""
    m = re.match(r"^(EXP_[A-Z]+\d+)_?(.*)$", exp_id)
    if not m:
        return exp_id[:26]
    prefix, rest = m.group(1), m.group(2)
    rest = rest.replace("Raw_CHIRPS_v3", "Raw v3").replace("Raw_CHIRPS", "Raw v2").replace("Raw_CHIRTS", "Raw")
    rest = rest.replace("_", " ")
    if len(rest) > 22:
        rest = rest[:21] + "…"
    return f"{prefix}\n{rest}" if rest else prefix


def _exp_sort_key(exp_id: str) -> Tuple[int, str]:
    m = re.search(r"(\d+)", exp_id)
    num = int(m.group(1)) if m else 999
    return (num, exp_id)


# =============================================================================
# 2. DATA HARVESTING & BACKFILL
# =============================================================================

def _compute_single_exp_metrics(task: Tuple[str, str, str, str, str]) -> Tuple[str, Optional[str]]:
    exp_id, nc_path_str, holdout_csv_str, eval_csv_str, var_family = task
    try:
        df_st, _ = evaluate_netcdf_against_stations(
            netcdf_path=nc_path_str,
            station_file=holdout_csv_str,
            var_type=var_family,
            wet_threshold=1.0,
        )
        if not df_st.empty:
            df_st.to_csv(eval_csv_str, index=False)
            return exp_id, None
        return exp_id, "Sin datos coincidentes"
    except Exception as exc:
        return exp_id, str(exc)


def harvest_distribution_metrics(
    experiments_root: Path | str,
    region: str = "ca",
    max_workers: int = 6,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Loads or computes per-station distribution metrics for all experiments."""
    root = Path(experiments_root)
    if not root.exists():
        return pd.DataFrame(), pd.DataFrame()

    pending_tasks: List[Tuple[str, str, str, str, str]] = []
    for exp_dir in sorted(root.iterdir()):
        if not exp_dir.is_dir():
            continue
        exp_id = exp_dir.name
        var_type, _ = _infer_var_type(exp_dir)
        is_rain = var_type in ("rainfall", "rainfall_v3", "rain", "precip")
        needed = set(REQUIRED_DIST_COLS) | ({"wet_days_bias"} if is_rain else set())

        has_cached = False
        for cand_csv in (exp_dir / "validation_metrics_by_station.csv", exp_dir / "evaluation_metrics_by_station.csv"):
            if cand_csv.exists():
                try:
                    cols = set(pd.read_csv(cand_csv, nrows=1).columns)
                    if needed.issubset(cols):
                        has_cached = True
                        break
                except Exception:
                    pass

        if not has_cached:
            holdout_csv = exp_dir / "station_split" / "stations_holdout.csv"
            nc_files = list(exp_dir.glob("*.nc"))
            nc_path = nc_files[0] if nc_files else _resolve_raw_nc(exp_id, region)
            if nc_path is not None and nc_path.exists() and holdout_csv.exists():
                pending_tasks.append((
                    exp_id,
                    str(nc_path),
                    str(holdout_csv),
                    str(exp_dir / "evaluation_metrics_by_station.csv"),
                    "rainfall" if is_rain else "temperature",
                ))

    if pending_tasks:
        print(f"  [Metrics] Procesando {len(pending_tasks)} experimentos en paralelo ({max_workers} workers)...", flush=True)
        # Use 'spawn' so Linux does not fork after HDF5/NetCDF4/OpenMP/matplotlib are loaded
        mp_ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=max_workers, mp_context=mp_ctx) as pool:
            futs = [pool.submit(_compute_single_exp_metrics, t) for t in pending_tasks]
            for fut in as_completed(futs):
                eid, err = fut.result()
                if err:
                    print(f"  [WARN] {eid}: {err}", flush=True)
                else:
                    print(f"  [OK] {eid}", flush=True)

    summary_rows: List[Dict[str, Any]] = []
    station_rows: List[pd.DataFrame] = []

    for exp_dir in sorted(root.iterdir()):
        if not exp_dir.is_dir():
            continue

        exp_id = exp_dir.name
        var_type, desc = _infer_var_type(exp_dir)
        is_rain = var_type in ("rainfall", "rainfall_v3", "rain", "precip")

        val_csv = exp_dir / "validation_metrics_by_station.csv"
        eval_csv = exp_dir / "evaluation_metrics_by_station.csv"
        df_st: Optional[pd.DataFrame] = None

        if val_csv.exists():
            try:
                cand = pd.read_csv(val_csv)
                needed = set(REQUIRED_DIST_COLS) | ({"wet_days_bias"} if is_rain else set())
                if needed.issubset(set(cand.columns)):
                    df_st = cand
            except Exception:
                df_st = None

        if df_st is None and eval_csv.exists():
            try:
                cand = pd.read_csv(eval_csv)
                needed = set(REQUIRED_DIST_COLS) | ({"wet_days_bias"} if is_rain else set())
                if needed.issubset(set(cand.columns)):
                    df_st = cand
            except Exception:
                df_st = None

        if df_st is None or df_st.empty:
            continue

        df_st = df_st.copy()
        df_st["experiment_id"] = exp_id
        df_st["variable"] = var_type
        station_rows.append(df_st)

        row: Dict[str, Any] = {
            "experiment_id": exp_id,
            "variable": var_type,
            "description": desc,
            "n_stations": int(len(df_st)),
            "is_raw_control": bool(re.search(r"EXP_[A-Z]+00|_Raw_|00_Raw", exp_id)),
            "is_baseline": bool(re.search(r"_Baseline|01_", exp_id)),
            "is_idw_bullseye": bool(re.search(r"_IDW_", exp_id) and not re.search(r"_Baseline", exp_id)),
        }
        row["is_admissible"] = not (row["is_raw_control"] or row["is_baseline"] or row["is_idw_bullseye"])

        metric_spec = RAIN_METRICS if is_rain else TEMP_METRICS
        for col, _, _, _ in metric_spec:
            if col in df_st.columns:
                vals = pd.to_numeric(df_st[col], errors="coerce")
                row[f"{col}_mean"] = float(vals.mean(skipna=True))
                row[f"{col}_median"] = float(vals.median(skipna=True))
            else:
                row[f"{col}_mean"] = np.nan
                row[f"{col}_median"] = np.nan
        summary_rows.append(row)

    df_summaries = pd.DataFrame(summary_rows)
    df_stations = pd.concat(station_rows, ignore_index=True) if station_rows else pd.DataFrame()
    return df_summaries, df_stations


# =============================================================================
# 3. COMPOSITE SCORE & OPERATIONAL WINNER SELECTION
# =============================================================================

def _norm_min_best(series: pd.Series) -> pd.Series:
    abs_s = series.abs()
    mn = abs_s.min()
    mx = abs_s.max()
    if pd.isna(mn) or pd.isna(mx) or mx - mn <= 1e-12:
        return pd.Series(1.0, index=series.index)
    return (1.0 - (abs_s - mn) / (mx - mn)).clip(0.0, 1.0)


def _norm_max_best(series: pd.Series) -> pd.Series:
    clipped = series.clip(0.0, 1.0)
    mn = clipped.min()
    mx = clipped.max()
    if pd.isna(mn) or pd.isna(mx) or mx - mn <= 1e-12:
        return pd.Series(1.0, index=series.index)
    return ((clipped - mn) / (mx - mn)).clip(0.0, 1.0)


def compute_composite_ranking(df_summaries: pd.DataFrame) -> pd.DataFrame:
    """Computes differentiated composite index and selects operational winner per variable."""
    if df_summaries.empty:
        return df_summaries

    ranked_parts: List[pd.DataFrame] = []
    for var_type, df_v in df_summaries.groupby("variable"):
        df = df_v.copy()
        is_rain = var_type in ("rainfall", "rainfall_v3")

        if is_rain:
            s_corr = _norm_max_best(df["r_spearman_mean"].fillna(0.0))
            s_mae = _norm_min_best(df["mae_mean"].fillna(df["mae_mean"].max()))
            s_rmse = _norm_min_best(df["rmse_mean"].fillna(df["rmse_mean"].max()))
            s_mb = _norm_min_best(df["mean_bias_mean"].fillna(df["mean_bias_mean"].abs().max()))
            s_wd = _norm_min_best(df["wet_days_bias_mean"].fillna(df["wet_days_bias_mean"].abs().max()))
            s_var = _norm_min_best(df["var_bias_mean"].fillna(df["var_bias_mean"].abs().max()))
            df["composite_score"] = (
                0.30 * s_corr
                + 0.20 * s_mae
                + 0.20 * s_rmse
                + 0.15 * s_mb
                + 0.10 * s_wd
                + 0.05 * s_var
            )
        else:
            s_corr = _norm_max_best(df["r_mean"].fillna(0.0))
            s_rmse = _norm_min_best(df["rmse_mean"].fillna(df["rmse_mean"].max()))
            s_mae = _norm_min_best(df["mae_mean"].fillna(df["mae_mean"].max()))
            s_mb = _norm_min_best(df["mean_bias_mean"].fillna(df["mean_bias_mean"].abs().max()))
            s_var = _norm_min_best(df["var_bias_mean"].fillna(df["var_bias_mean"].abs().max()))
            df["composite_score"] = (
                0.30 * s_corr
                + 0.25 * s_rmse
                + 0.20 * s_mae
                + 0.15 * s_mb
                + 0.10 * s_var
            )

        df = df.sort_values(by="composite_score", ascending=False).reset_index(drop=True)
        df["rank"] = df.index + 1

        adm = df[df["is_admissible"]]
        winner_id = adm.iloc[0]["experiment_id"] if not adm.empty else df.iloc[0]["experiment_id"]
        df["is_winner"] = df["experiment_id"] == winner_id
        ranked_parts.append(df)

    return pd.concat(ranked_parts, ignore_index=True)


# =============================================================================
# 4. PAIRED CHIRPS v2.0 vs. v3.0 COMPARISON
# =============================================================================

def compute_chirps_v2_vs_v3(df_ranked: pd.DataFrame) -> pd.DataFrame:
    """Pairs each CHIRPS v2 experiment with its corresponding CHIRPS v3 counterpart."""
    df_v2 = df_ranked[df_ranked["variable"] == "rainfall"].copy()
    df_v3 = df_ranked[df_ranked["variable"] == "rainfall_v3"].copy()
    if df_v2.empty or df_v3.empty:
        return pd.DataFrame()

    v3_map = {re.sub(r"_v3$", "", r["experiment_id"], flags=re.IGNORECASE): r for _, r in df_v3.iterrows()}
    rows = []
    for _, r2 in df_v2.iterrows():
        eid = r2["experiment_id"]
        if eid not in v3_map:
            continue
        r3 = v3_map[eid]
        rows.append({
            "base_experiment": eid,
            "is_raw_control": bool(r2["is_raw_control"]),
            "is_admissible": bool(r2["is_admissible"]),
            "mae_v2": r2["mae_mean"],
            "mae_v3": r3["mae_mean"],
            "delta_mae": r3["mae_mean"] - r2["mae_mean"],  # negative = improvement
            "rmse_v2": r2["rmse_mean"],
            "rmse_v3": r3["rmse_mean"],
            "delta_rmse": r3["rmse_mean"] - r2["rmse_mean"],  # negative = improvement
            "corr_v2": r2["r_spearman_mean"],
            "corr_v3": r3["r_spearman_mean"],
            "delta_corr": r3["r_spearman_mean"] - r2["r_spearman_mean"],  # positive = improvement
            "mb_v2": r2["mean_bias_mean"],
            "mb_v3": r3["mean_bias_mean"],
            "delta_abs_mb": abs(r3["mean_bias_mean"]) - abs(r2["mean_bias_mean"]),  # negative = improvement
            "wd_v2": r2["wet_days_bias_mean"],
            "wd_v3": r3["wet_days_bias_mean"],
            "delta_abs_wd": abs(r3["wet_days_bias_mean"]) - abs(r2["wet_days_bias_mean"]),  # negative = improvement
            "var_v2": r2["var_bias_mean"],
            "var_v3": r3["var_bias_mean"],
            "score_v2": r2["composite_score"],
            "score_v3": r3["composite_score"],
            "delta_score": r3["composite_score"] - r2["composite_score"],
        })

    df_comp = pd.DataFrame(rows)
    if not df_comp.empty:
        df_comp["_sort"] = df_comp["base_experiment"].map(_exp_sort_key)
        df_comp = df_comp.sort_values("_sort").drop(columns=["_sort"]).reset_index(drop=True)
    return df_comp


def generate_v2_vs_v3_figure(df_comp: pd.DataFrame, out_path: Path) -> Optional[Path]:
    if df_comp.empty:
        return None

    labels = [_short_label(e).replace("\n", " ") for e in df_comp["base_experiment"]]
    x = np.arange(len(labels))
    w = 0.36

    fig, axes = plt.subplots(2, 2, figsize=(15, 9), dpi=300)
    panels = [
        (axes[0, 0], "mae_v2", "mae_v3", "MAE (mm/día)", "Error Absoluto Medio (Menor es mejor)"),
        (axes[0, 1], "rmse_v2", "rmse_v3", "RMSE (mm/día)", "Raíz del Error Cuadrático Medio (Menor es mejor)"),
        (axes[1, 0], "corr_v2", "corr_v3", "Spearman (ρ)", "Correlación Temporal (Mayor es mejor)"),
        (axes[1, 1], "wd_v2", "wd_v3", "Wet Days Bias (días/año)", "Sesgo de Días Húmedos (Cercano a 0 es mejor)"),
    ]

    for ax, c2, c3, ylabel, title in panels:
        ax.bar(x - w / 2, df_comp[c2], width=w, color="#93c5fd", edgecolor="#2563eb", linewidth=0.7, alpha=0.95, label="CHIRPS v2.0")
        ax.bar(x + w / 2, df_comp[c3], width=w, color="#fdba74", edgecolor="#ea580c", linewidth=0.7, alpha=0.95, label="CHIRPS v3.0")
        if "Wet Days" in title:
            ax.axhline(0.0, color="#dc2626", linestyle="--", linewidth=1.0)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=38, ha="right", fontsize=7.5)
        ax.set_ylabel(ylabel, fontsize=9, fontweight="bold")
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.grid(axis="y", linestyle=":", alpha=0.6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(fontsize=8, frameon=True)

    fig.suptitle("Comparativa Pareada: CHIRPS v2.0 vs. CHIRPS v3.0", fontsize=13, fontweight="bold", y=0.99)
    fig.tight_layout()
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out_path


# =============================================================================
# 5. 300 DPI BOXPLOT GENERATION (NO OUTLIERS FOR CLEAN COMPARISON)
# =============================================================================

def generate_metrics_boxplots(
    df_stations: pd.DataFrame,
    df_ranked: pd.DataFrame,
    figures_dir: Path,
    metrics_by_var: Optional[Dict[str, List[Tuple[str, str, str, Optional[float]]]]] = None,
    subdir_per_var: bool = False,
) -> Dict[str, List[Dict[str, str]]]:
    """Generates comparative 300 DPI boxplots (boxes & whiskers only) per variable and metric."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    generated: Dict[str, List[Dict[str, str]]] = {}

    if df_stations.empty:
        return generated

    winner_ids = set(df_ranked.loc[df_ranked["is_winner"], "experiment_id"].tolist())

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial"],
        "axes.edgecolor": "#cbd5e1",
        "axes.linewidth": 0.8,
    })

    for var_type in ["rainfall", "rainfall_v3", "tmax", "tmin"]:
        df_v = df_stations[df_stations["variable"] == var_type]
        if df_v.empty and "variable" in df_stations.columns:
            continue

        is_rain = var_type in ("rainfall", "rainfall_v3")
        if metrics_by_var is not None and var_type in metrics_by_var:
            metrics_list = metrics_by_var[var_type]
        else:
            metrics_list = RAIN_METRICS if is_rain else TEMP_METRICS
        exp_ids = sorted(df_v["experiment_id"].unique(), key=_exp_sort_key)
        labels = [_short_label(e) for e in exp_ids]

        target_dir = (figures_dir / var_type) if subdir_per_var else figures_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        generated[var_type] = []

        for col, title, unit, ref_val in metrics_list:
            if col not in df_v.columns:
                continue

            data_arrays = []
            for eid in exp_ids:
                s = pd.to_numeric(df_v.loc[df_v["experiment_id"] == eid, col], errors="coerce").dropna().values
                data_arrays.append(s)

            if all(len(a) == 0 for a in data_arrays):
                continue

            fig_w = max(10.5, 0.72 * len(exp_ids) + 2.0)
            fig, ax = plt.subplots(figsize=(fig_w, 5.2), dpi=300)

            bp = ax.boxplot(
                data_arrays,
                patch_artist=True,
                showfliers=False,
                medianprops={"color": "#0f172a", "linewidth": 1.6},
                whiskerprops={"color": "#475569", "linewidth": 1.0},
                capprops={"color": "#475569", "linewidth": 1.0},
            )

            for patch, eid in zip(bp["boxes"], exp_ids):
                if re.search(r"EXP_[A-Z]+00", eid):
                    patch.set_facecolor("#cbd5e1")
                    patch.set_alpha(0.85)
                else:
                    if is_rain:
                        patch.set_facecolor("#bae6fd")
                    elif var_type == "tmax":
                        patch.set_facecolor("#fde68a")
                    else:
                        patch.set_facecolor("#ddd6fe")
                    patch.set_alpha(0.85)
                patch.set_edgecolor("#475569")
                patch.set_linewidth(0.9)

            if ref_val is not None:
                ax.axhline(ref_val, color="#dc2626", linestyle="--", linewidth=1.1, alpha=0.8, label=f"Referencia ideal ({ref_val:g})")
                ax.legend(loc="upper right", frameon=True, fontsize=8.5)

            ax.set_xticks(range(1, len(exp_ids) + 1))
            ax.set_xticklabels(labels, rotation=32, ha="right", fontsize=8)
            ax.set_ylabel(f"{title} ({unit})", fontsize=10, fontweight="bold", color="#1e293b")
            ax.set_title(f"{VAR_TITLES.get(var_type, var_type)} — {title}", fontsize=11.5, fontweight="bold", color="#0f172a", pad=10)
            ax.grid(axis="y", linestyle=":", alpha=0.6, color="#cbd5e1")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            fig.tight_layout()
            fname = f"boxplot_{var_type}_{col}.png"
            out_file = target_dir / fname
            fig.savefig(out_file, dpi=300, bbox_inches="tight")
            plt.close(fig)

            rel_path = f"{var_type}/{fname}" if subdir_per_var else fname
            generated[var_type].append({
                "col": col,
                "title": title,
                "unit": unit,
                "filename": rel_path,
            })

    return generated


# =============================================================================
# 6. INTERACTIVE HTML REPORT (benchmark_report_metrics.html)
# =============================================================================

def _build_plotly_boxplot_payload(
    df_stations: pd.DataFrame,
    df_ranked: pd.DataFrame,
    var_type: str,
    metrics_list: List[Tuple[str, str, str, Optional[float]]],
) -> List[Dict[str, Any]]:
    df_v = df_stations[df_stations["variable"] == var_type]
    if df_v.empty:
        return []

    if "is_admissible" in df_ranked.columns:
        adm_mask = df_ranked["is_admissible"].astype(bool)
    else:
        adm_mask = ~df_ranked["experiment_id"].astype(str).str.contains(r"_Baseline|_Raw_|00_Raw|_IDW_|^01_", regex=True)
    adm_ranked = df_ranked[(df_ranked["variable"] == var_type) & adm_mask].sort_values("rank")
    top3_ids = adm_ranked["experiment_id"].head(3).tolist()
    exp_ids = sorted(df_v["experiment_id"].unique(), key=_exp_sort_key)
    is_rain = var_type in ("rainfall", "rainfall_v3")
    charts: List[Dict[str, Any]] = []

    for col, title, unit, ref_val in metrics_list:
        if col not in df_v.columns:
            continue
        traces = []
        w_mins = []
        w_maxs = []
        for eid in exp_ids:
            sub = df_v[df_v["experiment_id"] == eid]
            vals = pd.to_numeric(sub[col], errors="coerce")
            mask = vals.notna()
            y_vals = [round(float(v), 4) for v in vals[mask].tolist()]
            st_names = [str(s) for s in sub.loc[mask, "station_id"].tolist()]
            if y_vals:
                arr = np.asarray(y_vals, dtype=float)
                q1, q3 = np.percentile(arr, [25, 75])
                iqr = q3 - q1
                low_vals = arr[arr >= q1 - 1.5 * iqr]
                high_vals = arr[arr <= q3 + 1.5 * iqr]
                w_mins.append(float(low_vals.min()) if len(low_vals) else float(q1))
                w_maxs.append(float(high_vals.max()) if len(high_vals) else float(q3))

            is_raw = bool(re.search(r"EXP_[A-Z]+00", eid))
            top_pos = top3_ids.index(eid) + 1 if eid in top3_ids else 0
            if top_pos == 1:
                fill_color, line_color = "#6ee7b7", "#059669"
            elif top_pos == 2:
                fill_color, line_color = "#a5b4fc", "#4f46e5"
            elif top_pos == 3:
                fill_color, line_color = "#fbcfe8", "#db2777"
            elif is_raw:
                fill_color, line_color = "#cbd5e1", "#64748b"
            elif is_rain:
                fill_color, line_color = "#bae6fd", "#0284c7"
            elif var_type == "tmax":
                fill_color, line_color = "#fde68a", "#d97706"
            else:
                fill_color, line_color = "#ddd6fe", "#7c3aed"
            short_x = eid.replace("EXP_", "")
            traces.append({
                "type": "box",
                "name": short_x,
                "exp_id": eid,
                "is_raw": is_raw,
                "y": y_vals,
                "text": st_names,
                "boxpoints": "outliers",
                "fillcolor": fill_color,
                "marker": {"color": line_color, "size": 4, "opacity": 0},
                "line": {"color": line_color, "width": 1.4},
                "hovertemplate": "<b>%{x}</b><br>Estación: %{text}<br>" + f"{title}: " + "%{y:.3f} " + unit + "<extra></extra>",
            })

        whisker_range = None
        if w_mins and w_maxs:
            ymin, ymax = min(w_mins), max(w_maxs)
            if ref_val is not None:
                ymin = min(ymin, ref_val)
                ymax = max(ymax, ref_val)
            pad = (ymax - ymin) * 0.08 if ymax > ymin else 0.5
            whisker_range = [round(ymin - pad, 4), round(ymax + pad, 4)]

        charts.append({
            "id": f"plot_{var_type}_{col}",
            "col": col,
            "title": title,
            "unit": unit,
            "ref_val": ref_val,
            "whisker_range": whisker_range,
            "traces": traces,
        })
    return charts


def generate_metrics_dashboard(
    experiments_root: Path | str,
    output_dir: Path | str,
    region: str = "ca",
) -> Path:
    """Generates figures_metrics/ and benchmark_report_metrics.html."""
    exp_root = Path(experiments_root)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    figures_dir = out_dir / "figures_metrics"

    print(f"\n[Métricas Estadísticas] Consolidando métricas por estación ({region.upper()})...")
    df_summaries, df_stations = harvest_distribution_metrics(exp_root, region=region)

    if df_summaries.empty or df_stations.empty:
        raise RuntimeError(f"No se encontraron datos de experimentos en {exp_root}")

    df_ranked = compute_composite_ranking(df_summaries)
    df_comp_v2v3 = compute_chirps_v2_vs_v3(df_ranked)

    print(f"[Métricas Estadísticas] Generando boxplots comparativos a 300 DPI en {figures_dir}...")
    generate_metrics_boxplots(df_stations, df_ranked, figures_dir)
    if not df_comp_v2v3.empty:
        generate_v2_vs_v3_figure(df_comp_v2v3, figures_dir / "comparison_chirps_v2_vs_v3.png")
        df_comp_v2v3.to_csv(out_dir / "benchmark_simple_metrics_v2_vs_v3.csv", index=False)

    summary_csv = out_dir / "benchmark_simple_metrics_summary.csv"
    df_ranked.to_csv(summary_csv, index=False)

    region_name = "Centroamérica" if region.lower() == "ca" else "República Dominicana"
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    available_vars = [v for v in ["rainfall", "rainfall_v3", "tmax", "tmin"] if not df_ranked[df_ranked["variable"] == v].empty]
    plotly_payloads: Dict[str, List[Dict[str, Any]]] = {}
    tables_html: Dict[str, str] = {}
    cards_html: Dict[str, str] = {}

    for vt in available_vars:
        is_rain = vt in ("rainfall", "rainfall_v3")
        mlist = RAIN_METRICS if is_rain else TEMP_METRICS
        plotly_payloads[vt] = _build_plotly_boxplot_payload(df_stations, df_ranked, vt, mlist)

        df_sub = df_ranked[df_ranked["variable"] == vt].sort_values("rank").copy()

        n_exp = len(df_sub)
        n_adm = int(df_sub["is_admissible"].sum())
        n_stn = int(df_sub["n_stations"].max()) if not df_sub.empty else 0

        adm_rows = df_sub[df_sub["is_admissible"]].head(3)
        raw_rows = df_sub[df_sub["is_raw_control"]]
        raw = raw_rows.iloc[0] if not raw_rows.empty else None

        unit_str = "mm/día" if is_rain else "°C"
        corr_col = "r_spearman_mean" if is_rain else "r_mean"
        corr_lbl = "Spearman" if is_rain else "Pearson"

        top3_items_html = []
        for idx_t, (_, t_row) in enumerate(adm_rows.iterrows(), start=1):
            border_cls = "border-emerald-300 bg-emerald-50/50" if idx_t == 1 else "border-sky-200 bg-sky-50/30"
            badge_cls = "bg-emerald-600 text-white" if idx_t == 1 else ("bg-sky-600 text-white" if idx_t == 2 else "bg-indigo-600 text-white")
            top3_items_html.append(
                f"<div class='rounded-xl border {border_cls} p-3.5 shadow-sm'>"
                f"<div class='flex items-center justify-between gap-2'>"
                f"<span class='px-2 py-0.5 text-[10px] font-bold rounded {badge_cls}'>Sugerido #{idx_t}</span>"
                f"<span class='text-xs font-bold text-slate-700'>Índice: {t_row['composite_score']:.3f}</span>"
                f"</div>"
                f"<div class='text-sm font-bold text-slate-900 mt-1.5 break-all'>{t_row['experiment_id']}</div>"
                f"<div class='text-xs text-slate-600 mt-1'>MAE: <b>{t_row['mae_mean']:.3f}</b> {unit_str} | RMSE: <b>{t_row['rmse_mean']:.3f}</b> {unit_str} | {corr_lbl}: <b>{t_row[corr_col]:.3f}</b></div>"
                f"</div>"
            )

        raw_info = (
            f"Control sin corregir: <b>{raw['experiment_id']}</b> (MAE: <b>{raw['mae_mean']:.3f}</b> {unit_str}, RMSE: <b>{raw['rmse_mean']:.3f}</b> {unit_str}, {corr_lbl}: <b>{raw[corr_col]:.3f}</b>)"
            if raw is not None else "Sin control crudo disponible"
        )

        cards_html[vt] = f"""
        <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm mb-6">
          <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1 mb-3">
            <div>
              <h3 class="text-sm font-bold text-slate-800">Top 3 Candidatos Sugeridos (Admisibles)</h3>
              <p class="text-[11px] text-slate-500">{raw_info} • {n_adm} admisibles / {n_exp} totales ({n_stn} estaciones de validación)</p>
            </div>
            <span id="top3-profile-badge-{vt}" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado</span>
          </div>
          <div id="top3-cards-{vt}" class="grid grid-cols-1 md:grid-cols-3 gap-3">
            {''.join(top3_items_html)}
          </div>
        </div>
        """

        table_id = f"table-{vt}"
        header_specs = [
            ("Rank", "num", ""),
            ("Experimento", "text", ""),
            ("Índice Compuesto", "num", "<br><span class='font-normal text-slate-400 text-[11px]'>(0–1)</span>"),
        ] + [
            (title, "num", f"<br><span class='font-normal text-slate-400 text-[11px]'>({unit})</span>")
            for _, title, unit, _ in mlist
        ]

        th_cells = "".join(
            f"<th onclick=\"sortTable('{table_id}', {c_idx}, '{stype}')\" "
            f"class='px-3 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase tracking-wider border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 transition'>"
            f"<div class='flex items-center gap-1'><span>{htitle}{hunit}</span><span class='sort-icon text-slate-400 text-[11px]'>↕</span></div>"
            f"</th>"
            for c_idx, (htitle, stype, hunit) in enumerate(header_specs)
        )

        adm_top3_ids = list(adm_rows["experiment_id"].values)
        rows_str = []
        for _, r in df_sub.iterrows():
            eid = r["experiment_id"]
            is_raw = bool(r["is_raw_control"])
            is_base = bool(r["is_baseline"])
            is_idw = bool(r["is_idw_bullseye"])
            is_adm = bool(r["is_admissible"])

            top_idx = adm_top3_ids.index(eid) + 1 if eid in adm_top3_ids else 0
            if top_idx == 1:
                row_cls = "bg-emerald-50/70 font-medium"
                badge = " <span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-emerald-600 text-white font-semibold'>Sugerido #1</span>"
            elif top_idx in (2, 3):
                row_cls = "bg-sky-50/50 font-medium"
                badge = f" <span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-sky-600 text-white font-semibold'>Sugerido #{top_idx}</span>"
            elif is_raw:
                row_cls = "bg-slate-100/80 font-medium"
                badge = " <span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-slate-200 text-slate-700'>Control</span>"
            elif is_base:
                row_cls = "hover:bg-slate-50"
                badge = " <span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-amber-100 text-amber-800'>Base</span>"
            elif is_idw:
                row_cls = "hover:bg-slate-50"
                badge = " <span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-rose-100 text-rose-700'>IDW (no admisible)</span>"
            else:
                row_cls = "hover:bg-slate-50"
                badge = "<span class='role-badge'></span>"

            row_metrics_dict = {
                col: (None if pd.isna(r.get(f"{col}_mean", np.nan)) else round(float(r.get(f"{col}_mean", 0.0)), 6))
                for col, _, _, _ in mlist
            }
            metrics_json_attr = json.dumps(row_metrics_dict).replace("'", "&#39;")
            role_type = "raw" if is_raw else ("base" if is_base else ("idw" if is_idw else "adm"))

            cells = [
                f"<td data-sort-val='{int(r['rank'])}' class='rank-cell px-3 py-2 text-xs font-bold text-slate-600'>#{int(r['rank'])}</td>",
                f"<td data-sort-val='{eid}' class='px-3 py-2 text-xs font-mono text-slate-800 whitespace-nowrap'>{eid}{badge}</td>",
                f"<td data-sort-val='{float(r['composite_score']):.8f}' class='score-cell px-3 py-2 text-xs font-bold text-sky-800 whitespace-nowrap'>{r['composite_score']:.3f}</td>",
            ]
            for col, _, _, _ in mlist:
                m_val = r.get(f"{col}_mean", np.nan)
                med_val = r.get(f"{col}_median", np.nan)
                if pd.isna(m_val):
                    cells.append("<td data-sort-val='' class='px-3 py-2 text-xs text-slate-400'>—</td>")
                else:
                    cells.append(
                        f"<td data-sort-val='{float(m_val):.8f}' class='px-3 py-2 text-xs text-slate-700 whitespace-nowrap'>"
                        f"<b>{m_val:.3f}</b> "
                        f"<span class='text-slate-400 text-[11px]'>(med: {med_val:.3f})</span>"
                        f"</td>"
                    )
            rows_str.append(
                f"<tr data-exp-id='{eid}' data-admissible='{str(is_adm).lower()}' data-role='{role_type}' "
                f"data-metrics='{metrics_json_attr}' class='{row_cls} border-b border-slate-100'>{''.join(cells)}</tr>"
            )

        tables_html[vt] = f"""
        <div class="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden mb-8">
          <div class="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
            <div>
              <h3 class="text-sm font-bold text-slate-800">Resumen Regional por Experimento (Media y Mediana sobre Estaciones de Validación)</h3>
              <p class="text-[11px] text-slate-500 mt-0.5">Haz clic en cualquier columna para ordenar o cambia el criterio de prioridad para evaluar la estabilidad del Top 3.</p>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <label for="profile-{vt}" class="text-xs font-semibold text-slate-600">Criterio de Prioridad:</label>
              <select id="profile-{vt}" onchange="applyPriorityProfile('{vt}', this.value, {str(is_rain).lower()})"
                class="px-2.5 py-1.5 text-xs font-medium border border-slate-300 rounded-lg bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500">
                <option value="balanced">Equilibrado (Estándar)</option>
                <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
                <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
                <option value="extremes">Eventos Extremos (RMSE/Percentiles)</option>
              </select>
              <input type="text" oninput="filterTable('{table_id}', this.value)" placeholder="Filtrar experimento..."
                class="px-3 py-1.5 text-xs border border-slate-300 rounded-lg bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500 w-44" />
            </div>
          </div>
          <div class="px-5 py-2 bg-slate-50/60 border-b border-slate-100 text-[11px] text-slate-500" id="weights-desc-{vt}">
            Ponderación activa: {'30% Spearman + 20% MAE + 20% RMSE + 15% |Mean Bias| + 10% |Wet Days Bias| + 5% |Var Bias|' if is_rain else '30% Pearson + 25% RMSE + 20% MAE + 15% |Mean Bias| + 10% |Var Bias|'}
          </div>
          <div class="overflow-x-auto">
            <table id="{table_id}" class="min-w-full divide-y divide-slate-200">
              <thead class="bg-slate-50"><tr>{th_cells}</tr></thead>
              <tbody class="bg-white">{''.join(rows_str)}</tbody>
            </table>
          </div>
        </div>
        """

    # Tab buttons & panels
    tab_buttons = []
    tab_panels = []
    for idx, vt in enumerate(available_vars):
        active = idx == 0
        btn_cls = "border-sky-600 text-sky-700 bg-sky-50" if active else "border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50"
        tab_buttons.append(
            f"<button onclick=\"switchTab('{vt}')\" id=\"tab-btn-{vt}\" "
            f"class=\"tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 rounded-t-lg transition {btn_cls}\">"
            f"{VAR_TITLES.get(vt, vt)}</button>"
        )

        chart_divs = []
        for ch in plotly_payloads[vt]:
            fig_png = f"figures_metrics/boxplot_{vt}_{ch['col']}.png"
            chart_divs.append(f"""
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4">
              <div class="flex items-center justify-between mb-2">
                <h4 class="text-sm font-bold text-slate-800">{ch['title']} <span class="text-xs font-normal text-slate-500">({ch['unit']})</span></h4>
                <a href="{fig_png}" target="_blank" class="text-xs text-sky-700 hover:underline font-medium">Abrir PNG (300 DPI)</a>
              </div>
              <div id="{ch['id']}" class="w-full" style="height: 410px;"></div>
            </div>
            """)

        hidden_cls = "" if active else "hidden"
        tab_panels.append(f"""
        <section id="tab-panel-{vt}" class="tab-panel {hidden_cls}">
          {cards_html[vt]}
          {tables_html[vt]}
          <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-4">
            <div>
              <h3 class="text-base font-bold text-slate-800">Comparación entre Experimentos mediante Diagramas de Caja (Boxplots)</h3>
              <p class="text-xs text-slate-500">Vista limpia por defecto (cajas y bigotes). Colores sincronizados con el criterio de prioridad: <span class="font-semibold text-emerald-700">Sugerido #1 (menta)</span>, <span class="font-semibold text-indigo-700">#2 (índigo)</span>, <span class="font-semibold text-pink-700">#3 (rosa)</span> y <span class="font-semibold text-slate-600">Control (gris)</span>.</p>
            </div>
            <button onclick="toggleOutliers()" class="outlier-toggle-btn px-3 py-1.5 text-xs font-semibold rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 shadow-sm whitespace-nowrap">
              Mostrar outliers
            </button>
          </div>
          <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
            {''.join(chart_divs)}
          </div>
        </section>
        """)

    # Paired CHIRPS v2.0 vs v3.0 tab
    v2v3_payload_json = "[]"
    if not df_comp_v2v3.empty:
        tab_buttons.append(
            "<button onclick=\"switchTab('v2v3')\" id=\"tab-btn-v2v3\" "
            "class=\"tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition\">"
            "CHIRPS v2.0 vs. v3.0</button>"
        )

        n_pairs = len(df_comp_v2v3)
        n_mae_imp = int((df_comp_v2v3["delta_mae"] < 0).sum())
        n_rmse_imp = int((df_comp_v2v3["delta_rmse"] < 0).sum())
        n_corr_imp = int((df_comp_v2v3["delta_corr"] > 0).sum())
        n_wd_imp = int((df_comp_v2v3["delta_abs_wd"] < 0).sum())

        v2v3_headers = [
            ("Experimento Base", "text"),
            ("MAE v2", "num"), ("MAE v3", "num"), ("Δ MAE", "num"),
            ("RMSE v2", "num"), ("RMSE v3", "num"), ("Δ RMSE", "num"),
            ("Spearman v2", "num"), ("Spearman v3", "num"), ("Δ ρ", "num"),
            ("Wet Days v2", "num"), ("Wet Days v3", "num"), ("Δ |Wet Days|", "num"),
            ("Índice v2", "num"), ("Índice v3", "num"), ("Δ Índice", "num"),
        ]
        v2v3_th = "".join(
            f"<th onclick=\"sortTable('table-v2v3', {i}, '{st}')\" "
            f"class='px-2.5 py-2.5 text-left text-xs font-semibold text-slate-700 uppercase border-b border-slate-200 cursor-pointer select-none hover:bg-slate-100 whitespace-nowrap'>"
            f"<div class='flex items-center gap-1'><span>{h}</span><span class='sort-icon text-slate-400 text-[11px]'>↕</span></div></th>"
            for i, (h, st) in enumerate(v2v3_headers)
        )

        def _delta_cell(val: float, lower_is_better: bool = True) -> str:
            good = (val < 0) if lower_is_better else (val > 0)
            cls = "text-emerald-700 font-semibold" if good else "text-rose-700 font-semibold"
            return f"<td data-sort-val='{val:.8f}' class='px-2.5 py-2 text-xs {cls} whitespace-nowrap'>{val:+.3f}</td>"

        v2v3_rows = []
        for _, r in df_comp_v2v3.iterrows():
            badge = " <span class='ml-1 px-1.5 py-0.5 text-[10px] rounded bg-slate-200 text-slate-700'>Control</span>" if r["is_raw_control"] else ""
            row_cells = [
                f"<td data-sort-val='{r['base_experiment']}' class='px-2.5 py-2 text-xs font-mono text-slate-800 whitespace-nowrap'>{r['base_experiment']}{badge}</td>",
                f"<td data-sort-val='{r['mae_v2']:.8f}' class='px-2.5 py-2 text-xs'>{r['mae_v2']:.3f}</td>",
                f"<td data-sort-val='{r['mae_v3']:.8f}' class='px-2.5 py-2 text-xs'>{r['mae_v3']:.3f}</td>",
                _delta_cell(r["delta_mae"], True),
                f"<td data-sort-val='{r['rmse_v2']:.8f}' class='px-2.5 py-2 text-xs'>{r['rmse_v2']:.3f}</td>",
                f"<td data-sort-val='{r['rmse_v3']:.8f}' class='px-2.5 py-2 text-xs'>{r['rmse_v3']:.3f}</td>",
                _delta_cell(r["delta_rmse"], True),
                f"<td data-sort-val='{r['corr_v2']:.8f}' class='px-2.5 py-2 text-xs'>{r['corr_v2']:.3f}</td>",
                f"<td data-sort-val='{r['corr_v3']:.8f}' class='px-2.5 py-2 text-xs'>{r['corr_v3']:.3f}</td>",
                _delta_cell(r["delta_corr"], False),
                f"<td data-sort-val='{r['wd_v2']:.8f}' class='px-2.5 py-2 text-xs'>{r['wd_v2']:.2f}</td>",
                f"<td data-sort-val='{r['wd_v3']:.8f}' class='px-2.5 py-2 text-xs'>{r['wd_v3']:.2f}</td>",
                _delta_cell(r["delta_abs_wd"], True),
                f"<td data-sort-val='{r['score_v2']:.8f}' class='px-2.5 py-2 text-xs'>{r['score_v2']:.3f}</td>",
                f"<td data-sort-val='{r['score_v3']:.8f}' class='px-2.5 py-2 text-xs'>{r['score_v3']:.3f}</td>",
                _delta_cell(r["delta_score"], False),
            ]
            v2v3_rows.append(f"<tr class='hover:bg-slate-50 border-b border-slate-100'>{''.join(row_cells)}</tr>")

        x_names = [e.replace("EXP_", "") for e in df_comp_v2v3["base_experiment"].tolist()]
        v2v3_charts = [
            {
                "id": "v2v3_mae", "title": "MAE (mm/día)", "unit": "mm/día",
                "v2": [round(float(v), 4) for v in df_comp_v2v3["mae_v2"]],
                "v3": [round(float(v), 4) for v in df_comp_v2v3["mae_v3"]],
                "x": x_names,
            },
            {
                "id": "v2v3_rmse", "title": "RMSE (mm/día)", "unit": "mm/día",
                "v2": [round(float(v), 4) for v in df_comp_v2v3["rmse_v2"]],
                "v3": [round(float(v), 4) for v in df_comp_v2v3["rmse_v3"]],
                "x": x_names,
            },
            {
                "id": "v2v3_corr", "title": "Correlación de Spearman (ρ)", "unit": "Adimensional",
                "v2": [round(float(v), 4) for v in df_comp_v2v3["corr_v2"]],
                "v3": [round(float(v), 4) for v in df_comp_v2v3["corr_v3"]],
                "x": x_names,
            },
            {
                "id": "v2v3_wd", "title": "Wet Days Bias (días/año)", "unit": "días/año",
                "v2": [round(float(v), 4) for v in df_comp_v2v3["wd_v2"]],
                "v3": [round(float(v), 4) for v in df_comp_v2v3["wd_v3"]],
                "x": x_names,
            },
        ]
        v2v3_payload_json = json.dumps(v2v3_charts)

        tab_panels.append(f"""
        <section id="tab-panel-v2v3" class="tab-panel hidden">
          <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
            <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div class="text-xs font-semibold uppercase text-slate-500">Pares Evaluados</div>
              <div class="text-2xl font-bold text-slate-800 mt-1">{n_pairs} pares</div>
              <div class="text-xs text-slate-500 mt-1">Configuraciones homólogas v2.0 vs v3.0</div>
            </div>
            <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div class="text-xs font-semibold uppercase text-slate-500">Mejora en MAE / RMSE</div>
              <div class="text-lg font-bold text-emerald-700 mt-1">{n_mae_imp}/{n_pairs} MAE | {n_rmse_imp}/{n_pairs} RMSE</div>
              <div class="text-xs text-slate-500 mt-1">Pares donde CHIRPS v3.0 reduce el error</div>
            </div>
            <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div class="text-xs font-semibold uppercase text-slate-500">Mejora en Correlación (ρ)</div>
              <div class="text-2xl font-bold text-sky-700 mt-1">{n_corr_imp}/{n_pairs}</div>
              <div class="text-xs text-slate-500 mt-1">Pares con mayor sincronía temporal en v3.0</div>
            </div>
            <div class="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div class="text-xs font-semibold uppercase text-slate-500">Menor Sesgo de Días Húmedos</div>
              <div class="text-2xl font-bold text-indigo-700 mt-1">{n_wd_imp}/{n_pairs}</div>
              <div class="text-xs text-slate-500 mt-1">Pares con menor |Wet Days Bias| en v3.0</div>
            </div>
          </div>

          <div class="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden mb-8">
            <div class="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <div>
                <h3 class="text-sm font-bold text-slate-800">Comparativa Pareada CHIRPS v2.0 vs. CHIRPS v3.0 (Δ = v3 − v2)</h3>
                <p class="text-[11px] text-slate-500 mt-0.5">En verde se indican las mejoras netas de v3.0 frente a v2.0.</p>
              </div>
              <div class="flex items-center gap-3">
                <a href="figures_metrics/comparison_chirps_v2_vs_v3.png" target="_blank" class="text-xs text-sky-700 hover:underline font-medium whitespace-nowrap">Abrir PNG (300 DPI)</a>
                <input type="text" oninput="filterTable('table-v2v3', this.value)" placeholder="Filtrar experimento..."
                  class="px-3 py-1.5 text-xs border border-slate-300 rounded-lg bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500 w-48" />
              </div>
            </div>
            <div class="overflow-x-auto">
              <table id="table-v2v3" class="min-w-full divide-y divide-slate-200">
                <thead class="bg-slate-50"><tr>{v2v3_th}</tr></thead>
                <tbody class="bg-white">{''.join(v2v3_rows)}</tbody>
              </table>
            </div>
          </div>

          <div class="grid grid-cols-1 xl:grid-cols-2 gap-6">
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">MAE (mm/día)</h4><div id="v2v3_mae" style="height:380px;"></div></div>
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">RMSE (mm/día)</h4><div id="v2v3_rmse" style="height:380px;"></div></div>
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">Correlación de Spearman (ρ)</h4><div id="v2v3_corr" style="height:380px;"></div></div>
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4"><h4 class="text-sm font-bold text-slate-800 mb-2">Wet Days Bias (días/año)</h4><div id="v2v3_wd" style="height:380px;"></div></div>
          </div>
        </section>
        """)

    # Executive Summary tab (placed right before Metodología)
    tab_buttons.append(
        "<button onclick=\"switchTab('exec')\" id=\"tab-btn-exec\" "
        "class=\"tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition\">"
        "Resumen Ejecutivo</button>"
    )

    tab_panels.append("""
    <section id="tab-panel-exec" class="tab-panel hidden space-y-6">
      <div class="bg-white border border-slate-200 rounded-xl p-5 shadow-sm flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h2 class="text-base font-bold text-slate-900">Resumen Ejecutivo Multivariable: Top 3 Candidatos Sugeridos</h2>
          <p class="text-xs text-slate-500 mt-0.5">Selecciona el criterio de prioridad operativa para actualizar simultáneamente el Top 3 y la comparativa contra el control crudo.</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <label for="exec-profile-select" class="text-xs font-semibold text-slate-700">Criterio Global:</label>
          <select id="exec-profile-select" onchange="applySimpleExecutiveProfile(this.value)"
            class="bg-white border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-500">
            <option value="balanced">Equilibrado (Estándar)</option>
            <option value="daily_error">Menor Error Diario (MAE/RMSE)</option>
            <option value="bias_control">Balance Hídrico / Térmico (Sesgo)</option>
            <option value="extremes">Eventos Extremos (RMSE/Percentiles)</option>
          </select>
        </div>
      </div>

      <div id="exec-cards-grid" class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5"></div>

      <div class="bg-white border border-slate-200 rounded-xl p-6 shadow-sm space-y-4">
        <div class="border-b border-slate-100 pb-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h3 class="font-bold text-base text-slate-900">Comparativa Dinámica (Boxplots): Control Crudo vs. Top 3 Sugeridos</h3>
            <p class="text-xs text-slate-500">Distribución sobre las estaciones independientes de validación.</p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <label for="exec-metric-select" class="text-xs font-semibold text-slate-600">Métrica:</label>
            <select id="exec-metric-select" onchange="applySimpleExecutiveProfile(document.getElementById('exec-profile-select').value)"
              class="bg-white border border-slate-300 rounded-lg px-2.5 py-1 text-xs font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500">
              <option value="mae">MAE</option>
              <option value="rmse">RMSE</option>
              <option value="corr">Correlación (Spearman / Pearson)</option>
              <option value="mean_bias">Mean Bias</option>
              <option value="pbias">PBIAS (%)</option>
              <option value="var_bias">Variance Bias</option>
            </select>
            <span id="exec-profile-badge" class="text-[11px] font-semibold px-2.5 py-1 rounded bg-slate-100 text-slate-700 border border-slate-200">Perfil: Equilibrado</span>
          </div>
        </div>
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200"><h4 class="text-xs font-bold text-sky-800 mb-1">Precipitación (CHIRPS v2.0)</h4><div id="exec-plot-rainfall" style="height:300px;"></div></div>
          <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200"><h4 class="text-xs font-bold text-teal-800 mb-1">Precipitación (CHIRPS v3.0)</h4><div id="exec-plot-rainfall_v3" style="height:300px;"></div></div>
          <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200"><h4 class="text-xs font-bold text-amber-800 mb-1">Temperatura Máxima (Tmax)</h4><div id="exec-plot-tmax" style="height:300px;"></div></div>
          <div class="bg-slate-50/50 rounded-lg p-3 border border-slate-200"><h4 class="text-xs font-bold text-violet-800 mb-1">Temperatura Mínima (Tmin)</h4><div id="exec-plot-tmin" style="height:300px;"></div></div>
        </div>
      </div>
    </section>
    """)

    # Methodological description tab
    tab_buttons.append(
        "<button onclick=\"switchTab('metodologia')\" id=\"tab-btn-metodologia\" "
        "class=\"tab-btn px-4 py-2.5 text-sm font-semibold border-b-2 border-transparent text-slate-600 hover:text-slate-800 hover:bg-slate-50 rounded-t-lg transition\">"
        "Descripción de Métricas y Consideraciones</button>"
    )

    methodology_panel = """
    <section id="tab-panel-metodologia" class="tab-panel hidden">
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6 md:p-8 space-y-6">
        <div>
          <h2 class="text-xl font-bold text-slate-900">Descripción de las Métricas Empleadas y Consideraciones Metodológicas</h2>
          <p class="text-sm text-slate-600 mt-2 leading-relaxed">
            Las métricas presentadas en este reporte evalúan el desempeño de las rejillas climáticas reconstruidas (1991–2020) frente a las observaciones diarias en estaciones meteorológicas independientes de validación. Cada métrica se calcula primero de forma individual por estación sobre los días con dato válido simultáneo y posteriormente se resume regionalmente mediante la media y la mediana.
          </p>
        </div>

        <div class="overflow-x-auto">
          <table class="min-w-full border border-slate-200 text-sm">
            <thead class="bg-slate-50 text-slate-700">
              <tr>
                <th class="px-4 py-3 text-left font-semibold border-b border-slate-200">Métrica</th>
                <th class="px-4 py-3 text-left font-semibold border-b border-slate-200">Formulación</th>
                <th class="px-4 py-3 text-left font-semibold border-b border-slate-200">Valor Óptimo</th>
                <th class="px-4 py-3 text-left font-semibold border-b border-slate-200">Interpretación y Consideraciones</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-200 text-slate-700">
              <tr>
                <td class="px-4 py-3 font-semibold">Mean Bias<br><span class="text-xs font-normal text-slate-500">(Sesgo Medio)</span></td>
                <td class="px-4 py-3 font-mono text-xs">mean(S − O)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Mide el desplazamiento sistemático promedio (sobreestimación si &gt; 0, subestimación si &lt; 0). Puede ocultar errores diarios grandes de signo opuesto que se compensan entre sí.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">MAE<br><span class="text-xs font-normal text-slate-500">(Error Absoluto Medio)</span></td>
                <td class="px-4 py-3 font-mono text-xs">mean(|S − O|)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Cuantifica la magnitud lineal promedio del error diario en unidades físicas (°C o mm/día), otorgando el mismo peso a todos los días sin amplificar valores atípicos aislados.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">RMSE<br><span class="text-xs font-normal text-slate-500">(Raíz del Error Cuadrático Medio)</span></td>
                <td class="px-4 py-3 font-mono text-xs">sqrt(mean((S − O)²))</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Penaliza cuadráticamente las desviaciones grandes, por lo que es altamente sensible a eventos extremos (tormentas convectivas intensas o picos térmicos). Su lectura conjunta con el MAE permite distinguir entre error típico cotidiano y errores en extremos. En precipitación diaria, pequeños desplazamientos espaciales de núcleos convectivos generan una doble penalización (omisión en una celda y falsa alarma en la vecina) que eleva el RMSE.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">Correlación de Pearson (r)<br><span class="text-xs font-normal text-slate-500">(Temperatura)</span></td>
                <td class="px-4 py-3 font-mono text-xs">cov(S, O) / (σ_S · σ_O)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">+1.0</td>
                <td class="px-4 py-3">Evalúa la sincronía temporal y la covariación lineal entre la serie reconstruida y la estación en variables aproximadamente continuas y simétricas como Tmax y Tmin. No detecta sesgos aditivos ni multiplicativos constantes.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">Correlación de Spearman (ρ)<br><span class="text-xs font-normal text-slate-500">(Precipitación)</span></td>
                <td class="px-4 py-3 font-mono text-xs">Pearson sobre rangos(S, O)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">+1.0</td>
                <td class="px-4 py-3">Mide la asociación monótona no paramétrica. Se emplea en precipitación diaria porque su distribución es fuertemente asimétrica y con alta proporción de ceros, evitando que unos pocos eventos extremos dominen el coeficiente.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">Variance Bias &amp; Std Bias</td>
                <td class="px-4 py-3 font-mono text-xs">Var(S) − Var(O)<br>σ(S) − σ(O)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Evalúan si la rejilla reproduce la amplitud de variabilidad observada (con varianza muestral ddof=1). Valores negativos indican suavizado excesivo de la variabilidad diaria; valores positivos indican dispersión espuria o ruido.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">P10, P90 y P95 Bias<br><span class="text-xs font-normal text-slate-500">(Sesgos por Percentiles)</span></td>
                <td class="px-4 py-3 font-mono text-xs">P_q(S) − P_q(O)</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Comparan las colas de la distribución marginal sin requerir coincidencia día a día. En temperatura, P10 y P90 auditan extremos fríos y cálidos. En precipitación diaria de regiones con estación seca marcada, P10 suele ser 0.0 mm tanto en observaciones como en rejillas, por lo que P90 y P95 concentran la capacidad diagnóstica sobre lluvias intensas.</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">Wet Days Bias<br><span class="text-xs font-normal text-slate-500">(Sesgo de Días Húmedos)</span></td>
                <td class="px-4 py-3 font-mono text-xs">(N_S≥1mm − N_O≥1mm) / años_válidos</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">0.0</td>
                <td class="px-4 py-3">Mide la diferencia promedio anual en la frecuencia de días con precipitación ≥ 1.0 mm (umbral estándar de día húmedo). Se normaliza por los años efectivos de datos válidos de cada estación individual para evitar subestimaciones cuando existen días faltantes. Valores positivos reflejan exceso de lloviznas ("llovizna fantasma").</td>
              </tr>
              <tr>
                <td class="px-4 py-3 font-semibold">Índice Compuesto y Admisibilidad</td>
                <td class="px-4 py-3 font-mono text-xs">Lluvia: 0.30·ρ + 0.20·MAE + 0.20·RMSE + 0.15·|MB| + 0.10·|WD| + 0.05·|VarB|<br>Temp: 0.30·r + 0.25·RMSE + 0.20·MAE + 0.15·|MB| + 0.10·|VarB|</td>
                <td class="px-4 py-3 font-semibold text-emerald-700">1.0</td>
                <td class="px-4 py-3">Resume en escala [0, 1] el desempeño global normalizado entre las configuraciones evaluadas, ponderando sincronía temporal, magnitud de error, sesgo medio y dispersión/frecuencia. Para la selección del ganador propuesto se excluyen controles sin corregir, líneas base y esquemas IDW isotrópicos puros (debido a artefactos concéntricos alrededor de las estaciones).</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="bg-amber-50 border border-amber-200 rounded-lg p-4 text-xs text-amber-900 leading-relaxed">
          <b>Consideración sobre el alcance de este reporte:</b> Este conjunto de métricas audita la exactitud puntual (MAE, RMSE), la covariación temporal (Pearson/Spearman) y la fidelidad distribucional marginal (sesgo medio, varianza, percentiles y frecuencia anual de días húmedos). Para el análisis de métricas compuestas hidrológicas (KGE), índices categóricos de ocurrencia diaria (POD, FAR, FBI, ETS, HSS) y jerarquización multiobjetivo, consúltese el reporte extendido de benchmark (<code>benchmark_report_extended.html</code>).
        </div>
      </div>
    </section>
    """

    payload_json = json.dumps(plotly_payloads)

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Evaluación Comparativa de Métricas Estadísticas y de Distribución — simple | {region_name} (1991–2020)</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.plot.ly/plotly-2.32.0.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap');
    body {{ font-family: 'Inter', sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
  </style>
</head>
<body class="bg-slate-100 text-slate-800 min-h-screen">
  <header class="bg-slate-900 text-white shadow-md">
    <div class="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-5 flex flex-col md:flex-row md:items-center md:justify-between gap-3">
      <div>
        <h1 class="text-xl md:text-2xl font-bold tracking-tight">Evaluación Comparativa de Métricas Estadísticas y de Distribución — simple</h1>
        <p class="text-xs md:text-sm text-slate-300 mt-1">Región: <b>{region_name}</b> | Período: <b>1991–2020</b> | Validación sobre estaciones independientes</p>
      </div>
      <div class="flex items-center gap-3">
        <a href="benchmark_simple_metrics_summary.csv" download class="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs px-3 py-1.5 rounded-lg border border-slate-700 transition font-medium">
          <span>Descargar CSV</span>
        </a>
        <span class="text-xs text-slate-400">Generado: {timestamp}</span>
      </div>
    </div>
  </header>

  <main class="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-6">
    <div class="border-b border-slate-300 mb-6 flex flex-wrap gap-1">
      {''.join(tab_buttons)}
    </div>

    {''.join(tab_panels)}
    {methodology_panel}
  </main>

  <script>
    const PAYLOADS = {payload_json};
    const V2V3_CHARTS = {v2v3_payload_json};
    const renderedTabs = new Set();
    let showOutliers = false;

    function renderTabCharts(tabKey) {{
      if (renderedTabs.has(tabKey)) return;
      if (tabKey === 'exec') {{
        const profEl = document.getElementById('exec-profile-select');
        applySimpleExecutiveProfile(profEl ? profEl.value : 'balanced');
        return;
      }}
      if (tabKey === 'v2v3') {{
        renderedTabs.add(tabKey);
        for (const c of V2V3_CHARTS) {{
          const traces = [
            {{ type: 'bar', name: 'CHIRPS v2.0', x: c.x, y: c.v2, marker: {{ color: '#93c5fd', line: {{ color: '#2563eb', width: 1 }} }} }},
            {{ type: 'bar', name: 'CHIRPS v3.0', x: c.x, y: c.v3, marker: {{ color: '#fdba74', line: {{ color: '#ea580c', width: 1 }} }} }}
          ];
          const layout = {{
            barmode: 'group',
            margin: {{ t: 15, r: 15, b: 95, l: 55 }},
            yaxis: {{ title: c.unit, gridcolor: '#f1f5f9' }},
            xaxis: {{ tickangle: -35, tickfont: {{ size: 10 }} }},
            legend: {{ orientation: 'h', y: 1.12 }},
            plot_bgcolor: '#ffffff', paper_bgcolor: '#ffffff'
          }};
          Plotly.newPlot(c.id, traces, layout, {{ responsive: true, displaylogo: false }});
        }}
        return;
      }}
      if (!PAYLOADS[tabKey]) return;
      renderedTabs.add(tabKey);
      for (const ch of PAYLOADS[tabKey]) {{
        const traces = ch.traces.map(t => Object.assign({{}}, t, {{
          boxpoints: 'outliers',
          marker: Object.assign({{}}, t.marker, {{ opacity: showOutliers ? 0.75 : 0 }})
        }}));
        const yaxisCfg = {{
          title: ch.unit,
          zeroline: true,
          zerolinecolor: '#cbd5e1',
          gridcolor: '#f1f5f9',
          autorange: showOutliers || !ch.whisker_range
        }};
        if (!showOutliers && ch.whisker_range) {{
          yaxisCfg.range = ch.whisker_range;
        }}
        const layout = {{
          margin: {{ t: 20, r: 20, b: 95, l: 60 }},
          yaxis: yaxisCfg,
          xaxis: {{ tickangle: -35, tickfont: {{ size: 10 }} }},
          showlegend: false,
          plot_bgcolor: '#ffffff',
          paper_bgcolor: '#ffffff',
          shapes: ch.ref_val !== null && ch.ref_val !== undefined ? [{{
            type: 'line', xref: 'paper', x0: 0, x1: 1, y0: ch.ref_val, y1: ch.ref_val,
            line: {{ color: '#dc2626', width: 1.3, dash: 'dash' }}
          }}] : []
        }};
        Plotly.newPlot(ch.id, traces, layout, {{ responsive: true, displaylogo: false }});
      }}
    }}

    function toggleOutliers() {{
      showOutliers = !showOutliers;
      document.querySelectorAll('.outlier-toggle-btn').forEach(b => {{
        b.textContent = showOutliers ? 'Ocultar outliers' : 'Mostrar outliers';
      }});
      renderedTabs.forEach(tabKey => {{
        if (!PAYLOADS[tabKey]) return;
        for (const ch of PAYLOADS[tabKey]) {{
          Plotly.restyle(ch.id, {{ 'marker.opacity': showOutliers ? 0.75 : 0 }});
          if (showOutliers || !ch.whisker_range) {{
            Plotly.relayout(ch.id, {{ 'yaxis.autorange': true }});
          }} else {{
            Plotly.relayout(ch.id, {{ 'yaxis.autorange': false, 'yaxis.range': ch.whisker_range }});
          }}
        }}
      }});
    }}

    function switchTab(tabKey) {{
      document.querySelectorAll('.tab-panel').forEach(el => el.classList.add('hidden'));
      document.querySelectorAll('.tab-btn').forEach(btn => {{
        btn.classList.remove('border-sky-600', 'text-sky-700', 'bg-sky-50');
        btn.classList.add('border-transparent', 'text-slate-600');
      }});
      const panel = document.getElementById('tab-panel-' + tabKey);
      const btn = document.getElementById('tab-btn-' + tabKey);
      if (panel) panel.classList.remove('hidden');
      if (btn) {{
        btn.classList.add('border-sky-600', 'text-sky-700', 'bg-sky-50');
        btn.classList.remove('border-transparent', 'text-slate-600');
      }}
      renderTabCharts(tabKey);
    }}

    const sortState = {{}};

    function sortTable(tableId, colIdx, sortType) {{
      const table = document.getElementById(tableId);
      if (!table) return;
      const tbody = table.querySelector('tbody');
      const rows = Array.from(tbody.querySelectorAll('tr'));
      const headers = Array.from(table.querySelectorAll('thead th'));

      const prev = sortState[tableId];
      const asc = (prev && prev.colIdx === colIdx) ? !prev.asc : true;
      sortState[tableId] = {{ colIdx, asc }};

      headers.forEach((th, idx) => {{
        const icon = th.querySelector('.sort-icon');
        if (!icon) return;
        if (idx === colIdx) {{
          icon.textContent = asc ? '▲' : '▼';
          icon.classList.remove('text-slate-400');
          icon.classList.add('text-sky-600');
        }} else {{
          icon.textContent = '↕';
          icon.classList.remove('text-sky-600');
          icon.classList.add('text-slate-400');
        }}
      }});

      rows.sort((a, b) => {{
        const cellA = a.children[colIdx];
        const cellB = b.children[colIdx];
        const rawA = cellA ? (cellA.getAttribute('data-sort-val') ?? cellA.textContent.trim()) : '';
        const rawB = cellB ? (cellB.getAttribute('data-sort-val') ?? cellB.textContent.trim()) : '';

        if (sortType === 'num') {{
          const numA = rawA === '' ? NaN : parseFloat(rawA);
          const numB = rawB === '' ? NaN : parseFloat(rawB);
          if (Number.isNaN(numA) && Number.isNaN(numB)) return 0;
          if (Number.isNaN(numA)) return 1;
          if (Number.isNaN(numB)) return -1;
          return asc ? (numA - numB) : (numB - numA);
        }}
        return asc ? rawA.localeCompare(rawB, 'es', {{ numeric: true }}) : rawB.localeCompare(rawA, 'es', {{ numeric: true }});
      }});

      rows.forEach(r => tbody.appendChild(r));
    }}

    function filterTable(tableId, query) {{
      const table = document.getElementById(tableId);
      if (!table) return;
      const q = query.trim().toLowerCase();
      const rows = table.querySelectorAll('tbody tr');
      rows.forEach(r => {{
        const text = Array.from(r.children).slice(0, 2).map(c => c.textContent.toLowerCase()).join(' ');
        r.style.display = text.includes(q) ? '' : 'none';
      }});
    }}

    const SIMPLE_PROFILES = {{
      rain: {{
        balanced: {{ label: 'Equilibrado', desc: '30% Spearman + 20% MAE + 20% RMSE + 15% |Mean Bias| + 10% |Wet Days Bias| + 5% |Var Bias|', weights: {{ r_spearman: 0.30, mae: 0.20, rmse: 0.20, mean_bias: 0.15, wet_days_bias: 0.10, var_bias: 0.05 }} }},
        daily_error: {{ label: 'Menor Error Diario', desc: '40% MAE + 40% RMSE + 20% Spearman', weights: {{ mae: 0.40, rmse: 0.40, r_spearman: 0.20 }} }},
        bias_control: {{ label: 'Balance Hídrico (Sesgo)', desc: '40% |Mean Bias| + 30% |Wet Days Bias| + 15% MAE + 15% Spearman', weights: {{ mean_bias: 0.40, wet_days_bias: 0.30, mae: 0.15, r_spearman: 0.15 }} }},
        extremes: {{ label: 'Eventos Extremos', desc: '40% RMSE + 30% |P95 Bias| + 15% |Var Bias| + 15% Spearman', weights: {{ rmse: 0.40, p95_bias: 0.30, var_bias: 0.15, r_spearman: 0.15 }} }}
      }},
      temp: {{
        balanced: {{ label: 'Equilibrado', desc: '30% Pearson + 25% RMSE + 20% MAE + 15% |Mean Bias| + 10% |Var Bias|', weights: {{ r: 0.30, rmse: 0.25, mae: 0.20, mean_bias: 0.15, var_bias: 0.10 }} }},
        daily_error: {{ label: 'Menor Error Diario', desc: '40% MAE + 40% RMSE + 20% Pearson', weights: {{ mae: 0.40, rmse: 0.40, r: 0.20 }} }},
        bias_control: {{ label: 'Balance Térmico (Sesgo)', desc: '45% |Mean Bias| + 25% |Var Bias| + 15% MAE + 15% Pearson', weights: {{ mean_bias: 0.45, var_bias: 0.25, mae: 0.15, r: 0.15 }} }},
        extremes: {{ label: 'Eventos Extremos', desc: '40% RMSE + 20% |P90 Bias| + 20% |P10 Bias| + 20% Pearson', weights: {{ rmse: 0.40, p90_bias: 0.20, p10_bias: 0.20, r: 0.20 }} }}
      }}
    }};

    function applyPriorityProfile(vt, profileKey, isRain) {{
      const table = document.getElementById('table-' + vt);
      if (!table) return;
      const cfg = (isRain ? SIMPLE_PROFILES.rain : SIMPLE_PROFILES.temp)[profileKey];
      if (!cfg) return;

      const descEl = document.getElementById('weights-desc-' + vt);
      if (descEl) descEl.textContent = 'Ponderación activa: ' + cfg.desc;
      const badgeEl = document.getElementById('top3-profile-badge-' + vt);
      if (badgeEl) badgeEl.textContent = 'Perfil: ' + cfg.label;

      const tbody = table.querySelector('tbody');
      const rows = Array.from(tbody.querySelectorAll('tr'));
      const parsed = rows.map(tr => ({{
        tr,
        eid: tr.getAttribute('data-exp-id'),
        isAdm: tr.getAttribute('data-admissible') === 'true',
        role: tr.getAttribute('data-role'),
        m: JSON.parse(tr.getAttribute('data-metrics') || '{{}}')
      }}));

      // Compute min/max for each weighted metric
      const stats = {{}};
      for (const key of Object.keys(cfg.weights)) {{
        const isCorr = (key === 'r' || key === 'r_spearman');
        const vals = parsed.map(p => p.m[key]).filter(v => v !== null && v !== undefined && !Number.isNaN(v)).map(v => isCorr ? Math.max(0, Math.min(1, v)) : Math.abs(v));
        stats[key] = {{
          isCorr,
          min: vals.length ? Math.min(...vals) : 0,
          max: vals.length ? Math.max(...vals) : 1
        }};
      }}

      for (const item of parsed) {{
        let score = 0;
        for (const [key, w] of Object.entries(cfg.weights)) {{
          const raw = item.m[key];
          if (raw === null || raw === undefined || Number.isNaN(raw)) continue;
          const st = stats[key];
          const val = st.isCorr ? Math.max(0, Math.min(1, raw)) : Math.abs(raw);
          const norm = (st.max - st.min <= 1e-12) ? 1.0 : (st.isCorr ? (val - st.min) / (st.max - st.min) : 1.0 - (val - st.min) / (st.max - st.min));
          score += w * Math.max(0, Math.min(1, norm));
        }}
        item.score = score;
      }}

      parsed.sort((a, b) => b.score - a.score);
      const top3 = parsed.filter(p => p.isAdm).slice(0, 3).map(p => p.eid);

      parsed.forEach((item, idx) => {{
        const rank = idx + 1;
        const rankCell = item.tr.querySelector('.rank-cell');
        if (rankCell) {{
          rankCell.setAttribute('data-sort-val', rank);
          rankCell.textContent = '#' + rank;
        }}
        const scoreCell = item.tr.querySelector('.score-cell');
        if (scoreCell) {{
          scoreCell.setAttribute('data-sort-val', item.score.toFixed(8));
          scoreCell.textContent = item.score.toFixed(3);
        }}
        const topIdx = top3.indexOf(item.eid) + 1;
        const roleBadge = item.tr.querySelector('.role-badge');
        item.tr.classList.remove('bg-emerald-50/70', 'bg-sky-50/50', 'bg-slate-100/80', 'font-medium');
        if (topIdx === 1) {{
          item.tr.classList.add('bg-emerald-50/70', 'font-medium');
          if (roleBadge) roleBadge.outerHTML = "<span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-emerald-600 text-white font-semibold'>Sugerido #1</span>";
        }} else if (topIdx === 2 || topIdx === 3) {{
          item.tr.classList.add('bg-sky-50/50', 'font-medium');
          if (roleBadge) roleBadge.outerHTML = `<span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-sky-600 text-white font-semibold'>Sugerido #${{topIdx}}</span>`;
        }} else if (item.role === 'raw') {{
          item.tr.classList.add('bg-slate-100/80', 'font-medium');
          if (roleBadge) roleBadge.outerHTML = "<span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-slate-200 text-slate-700'>Control</span>";
        }} else if (item.role === 'base') {{
          if (roleBadge) roleBadge.outerHTML = "<span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-amber-100 text-amber-800'>Base</span>";
        }} else if (item.role === 'idw') {{
          if (roleBadge) roleBadge.outerHTML = "<span class='role-badge ml-1 px-1.5 py-0.5 text-[10px] rounded bg-rose-100 text-rose-700'>IDW (no admisible)</span>";
        }} else {{
          if (roleBadge) roleBadge.outerHTML = "<span class='role-badge'></span>";
        }}
        tbody.appendChild(item.tr);
      }});

      const cardsWrap = document.getElementById('top3-cards-' + vt);
      if (cardsWrap) {{
        const unitStr = isRain ? 'mm/día' : '°C';
        const corrKey = isRain ? 'r_spearman' : 'r';
        const corrLbl = isRain ? 'Spearman' : 'Pearson';
        const admItems = parsed.filter(p => p.isAdm).slice(0, 3);
        cardsWrap.innerHTML = admItems.map((it, i) => {{
          const n = i + 1;
          const borderCls = n === 1 ? 'border-emerald-300 bg-emerald-50/50' : 'border-sky-200 bg-sky-50/30';
          const badgeCls = n === 1 ? 'bg-emerald-600 text-white' : (n === 2 ? 'bg-sky-600 text-white' : 'bg-indigo-600 text-white');
          const mae = (it.m.mae ?? 0).toFixed(3);
          const rmse = (it.m.rmse ?? 0).toFixed(3);
          const corr = (it.m[corrKey] ?? 0).toFixed(3);
          return `<div class='rounded-xl border ${{borderCls}} p-3.5 shadow-sm'>
            <div class='flex items-center justify-between gap-2'>
              <span class='px-2 py-0.5 text-[10px] font-bold rounded ${{badgeCls}}'>Sugerido #${{n}}</span>
              <span class='text-xs font-bold text-slate-700'>Índice: ${{it.score.toFixed(3)}}</span>
            </div>
            <div class='text-sm font-bold text-slate-900 mt-1.5 break-all'>${{it.eid}}</div>
            <div class='text-xs text-slate-600 mt-1'>MAE: <b>${{mae}}</b> ${{unitStr}} | RMSE: <b>${{rmse}}</b> ${{unitStr}} | ${{corrLbl}}: <b>${{corr}}</b></div>
          </div>`;
        }}).join('');
      }}

      syncSimpleBoxplotColors(vt, top3, isRain);
    }}

    function computeSimpleScoredRows(vt, profileKey, isRain) {{
      const table = document.getElementById('table-' + vt);
      if (!table) return [];
      const cfg = (isRain ? SIMPLE_PROFILES.rain : SIMPLE_PROFILES.temp)[profileKey];
      if (!cfg) return [];
      const rows = Array.from(table.querySelectorAll('tbody tr')).map(tr => ({{
        eid: tr.getAttribute('data-exp-id'),
        isAdm: tr.getAttribute('data-admissible') === 'true',
        role: tr.getAttribute('data-role'),
        m: JSON.parse(tr.getAttribute('data-metrics') || '{{}}')
      }}));
      const stats = {{}};
      for (const key of Object.keys(cfg.weights)) {{
        const isCorr = (key === 'r' || key === 'r_spearman');
        const vals = rows.map(p => p.m[key]).filter(v => v !== null && v !== undefined && !Number.isNaN(v)).map(v => isCorr ? Math.max(0, Math.min(1, v)) : Math.abs(v));
        stats[key] = {{ isCorr, min: vals.length ? Math.min(...vals) : 0, max: vals.length ? Math.max(...vals) : 1 }};
      }}
      for (const item of rows) {{
        let score = 0;
        for (const [key, w] of Object.entries(cfg.weights)) {{
          const raw = item.m[key];
          if (raw === null || raw === undefined || Number.isNaN(raw)) continue;
          const st = stats[key];
          const val = st.isCorr ? Math.max(0, Math.min(1, raw)) : Math.abs(raw);
          const norm = (st.max - st.min <= 1e-12) ? 1.0 : (st.isCorr ? (val - st.min) / (st.max - st.min) : 1.0 - (val - st.min) / (st.max - st.min));
          score += w * Math.max(0, Math.min(1, norm));
        }}
        item.score = score;
      }}
      rows.sort((a, b) => b.score - a.score);
      return rows;
    }}

    function applySimpleExecutiveProfile(profileKey) {{
      const varsMeta = [
        {{ vt: 'rainfall', title: 'Precipitación (CHIRPS v2.0)', border: 'border-sky-500', accent: 'text-sky-700', isRain: true, unit: 'mm/día' }},
        {{ vt: 'rainfall_v3', title: 'Precipitación (CHIRPS v3.0)', border: 'border-teal-500', accent: 'text-teal-700', isRain: true, unit: 'mm/día' }},
        {{ vt: 'tmax', title: 'Temperatura Máxima (Tmax)', border: 'border-amber-500', accent: 'text-amber-700', isRain: false, unit: '°C' }},
        {{ vt: 'tmin', title: 'Temperatura Mínima (Tmin)', border: 'border-violet-500', accent: 'text-violet-700', isRain: false, unit: '°C' }}
      ];
      const cfg = SIMPLE_PROFILES.rain[profileKey];
      const badge = document.getElementById('exec-profile-badge');
      if (badge && cfg) badge.textContent = 'Perfil: ' + cfg.label;

      const grid = document.getElementById('exec-cards-grid');
      if (grid) {{
        grid.innerHTML = varsMeta.map(vm => {{
          const scored = computeSimpleScoredRows(vm.vt, profileKey, vm.isRain);
          if (!scored.length) return '';
          const top3 = scored.filter(d => d.isAdm).slice(0, 3);
          const corrKey = vm.isRain ? 'r_spearman' : 'r';
          const corrLbl = vm.isRain ? 'ρ' : 'r';
          const itemsHtml = top3.map((c, idx) => {{
            const n = idx + 1;
            const pill = n === 1 ? 'bg-emerald-600 text-white' : (n === 2 ? 'bg-indigo-600 text-white' : 'bg-pink-600 text-white');
            return `<div class="py-2 ${{idx > 0 ? 'border-t border-slate-100' : ''}}">
              <div class="flex items-center justify-between gap-1">
                <span class="px-1.5 py-0.5 text-[10px] font-bold rounded ${{pill}}">#${{n}}</span>
                <span class="text-[11px] font-bold text-slate-700">Índice: ${{c.score.toFixed(3)}}</span>
              </div>
              <div class="text-xs font-bold text-slate-900 mt-1 truncate" title="${{c.eid}}">${{c.eid}}</div>
              <div class="text-[11px] text-slate-500">MAE: <b>${{(c.m.mae ?? 0).toFixed(3)}}</b> | RMSE: <b>${{(c.m.rmse ?? 0).toFixed(3)}}</b> | ${{corrLbl}}: <b>${{(c.m[corrKey] ?? 0).toFixed(3)}}</b></div>
            </div>`;
          }}).join('');
          return `<div class="bg-white border-t-4 ${{vm.border}} rounded-xl p-4 shadow-sm border-x border-b border-slate-200">
            <div class="text-xs font-bold ${{vm.accent}} uppercase tracking-wider mb-2">${{vm.title}}</div>
            ${{itemsHtml}}
          </div>`;
        }}).join('');
      }}

      const execMetricEl = document.getElementById('exec-metric-select');
      const selMetric = execMetricEl ? execMetricEl.value : 'mae';
      for (const vm of varsMeta) {{
        const plotEl = document.getElementById('exec-plot-' + vm.vt);
        if (!plotEl) continue;
        const scored = computeSimpleScoredRows(vm.vt, profileKey, vm.isRain);
        if (!scored.length) continue;
        const raw = scored.find(d => d.role === 'raw');
        const top3 = scored.filter(d => d.isAdm).slice(0, 3);
        const targetCol = (selMetric === 'corr') ? (vm.isRain ? 'r_spearman' : 'r') : selMetric;
        const chartsForVar = PAYLOADS[vm.vt] || [];
        const metricChart = chartsForVar.find(c => c.col === targetCol) || chartsForVar[0];
        if (!metricChart) continue;

        const traceByExp = {{}};
        for (const t of metricChart.traces) traceByExp[t.exp_id] = t;
        const items = [];
        if (raw && traceByExp[raw.eid]) items.push({{ label: 'Control Crudo', trace: traceByExp[raw.eid], fill: '#cbd5e1', line: '#64748b' }});
        const pCols = [{{ fill: '#6ee7b7', line: '#059669' }}, {{ fill: '#a5b4fc', line: '#4f46e5' }}, {{ fill: '#fbcfe8', line: '#db2777' }}];
        top3.forEach((c, i) => {{
          if (traceByExp[c.eid]) items.push({{ label: '#' + (i + 1) + ' ' + c.eid.replace('EXP_', '').slice(0, 15), trace: traceByExp[c.eid], fill: pCols[i].fill, line: pCols[i].line }});
        }});

        const wMins = [], wMaxs = [];
        const traces = items.map(it => {{
          const arr = (it.trace.y || []).slice().sort((a, b) => a - b);
          if (arr.length) {{
            const q1 = arr[Math.floor(arr.length * 0.25)], q3 = arr[Math.floor(arr.length * 0.75)], iqr = q3 - q1;
            const lows = arr.filter(v => v >= q1 - 1.5 * iqr), highs = arr.filter(v => v <= q3 + 1.5 * iqr);
            wMins.push(lows.length ? lows[0] : q1); wMaxs.push(highs.length ? highs[highs.length - 1] : q3);
          }}
          return {{
            type: 'box', name: it.label, y: it.trace.y, text: it.trace.text, boxpoints: 'outliers',
            fillcolor: it.fill, line: {{ color: it.line, width: 1.5 }}, marker: {{ color: it.line, size: 4, opacity: 0 }},
            hovertemplate: '<b>%{{x}}</b><br>Estación: %{{text}}<br>' + metricChart.title + ': %{{y:.3f}}<extra></extra>'
          }};
        }});
        let yRange = null;
        if (wMins.length && wMaxs.length) {{
          let yMin = Math.min(...wMins), yMax = Math.max(...wMaxs);
          if (metricChart.ref_val !== null && metricChart.ref_val !== undefined) {{ yMin = Math.min(yMin, metricChart.ref_val); yMax = Math.max(yMax, metricChart.ref_val); }}
          const pad = (yMax > yMin) ? (yMax - yMin) * 0.1 : 0.2;
          yRange = [yMin - pad, yMax + pad];
        }}
        const layout = {{
          margin: {{ t: 18, r: 12, b: 55, l: 50 }},
          yaxis: {{ title: metricChart.title + ' (' + metricChart.unit + ')', range: yRange, autorange: !yRange, gridcolor: '#e2e8f0', titlefont: {{ size: 10 }} }},
          xaxis: {{ tickfont: {{ size: 10 }} }}, showlegend: false, plot_bgcolor: '#ffffff', paper_bgcolor: 'rgba(0,0,0,0)',
          shapes: metricChart.ref_val !== null && metricChart.ref_val !== undefined ? [{{ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: metricChart.ref_val, y1: metricChart.ref_val, line: {{ color: '#dc2626', width: 1.2, dash: 'dash' }} }}] : []
        }};
        Plotly.newPlot(plotEl, traces, layout, {{ responsive: true, displaylogo: false }});
      }}
    }}

    function syncSimpleBoxplotColors(vt, top3Ids, isRain) {{
      const charts = PAYLOADS[vt];
      if (!charts) return;
      for (const ch of charts) {{
        const fills = [];
        const lines = [];
        for (const t of ch.traces) {{
          const pos = top3Ids.indexOf(t.exp_id) + 1;
          let fc, lc;
          if (pos === 1) {{ fc = '#6ee7b7'; lc = '#059669'; }}
          else if (pos === 2) {{ fc = '#a5b4fc'; lc = '#4f46e5'; }}
          else if (pos === 3) {{ fc = '#fbcfe8'; lc = '#db2777'; }}
          else if (t.is_raw) {{ fc = '#cbd5e1'; lc = '#64748b'; }}
          else if (isRain) {{ fc = '#bae6fd'; lc = '#0284c7'; }}
          else if (vt === 'tmax') {{ fc = '#fde68a'; lc = '#d97706'; }}
          else {{ fc = '#ddd6fe'; lc = '#7c3aed'; }}
          t.fillcolor = fc;
          t.line = Object.assign({{}}, t.line, {{ color: lc }});
          t.marker = Object.assign({{}}, t.marker, {{ color: lc }});
          fills.push(fc);
          lines.push(lc);
        }}
        if (renderedTabs.has(vt)) {{
          Plotly.restyle(ch.id, {{ fillcolor: fills, 'line.color': lines, 'marker.color': lines }});
        }}
      }}
    }}

    document.addEventListener('DOMContentLoaded', () => {{
      const firstTab = {json.dumps(available_vars[0] if available_vars else 'metodologia')};
      renderTabCharts(firstTab);
    }});
  </script>
</body>
</html>
"""

    out_html = out_dir / "benchmark_report_simple.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"[Métricas Estadísticas] Reporte generado: {out_html}")
    return out_html


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera boxplots y benchmark_report_metrics.html")
    parser.add_argument("--region", default="ca", choices=["ca", "rd"])
    parser.add_argument("--experiments-root", default=None)
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    exp_root = Path(args.experiments_root) if args.experiments_root else (root_dir / "output" / f"experiments_{args.region}")
    out_dir = Path(args.output_dir) if args.output_dir else (root_dir / "output" / f"benchmark_{args.region}")
    generate_metrics_dashboard(exp_root, out_dir, region=args.region)


if __name__ == "__main__":
    main()
