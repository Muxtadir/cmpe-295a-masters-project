import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertBanner } from "../components/AlertBanner.jsx";
import { BusinessMetricCard } from "../components/BusinessMetricCard.jsx";
import { ChartContainer } from "../components/ChartContainer.jsx";
import { DataTable } from "../components/DataTable.jsx";
import { EmptyState } from "../components/EmptyState.jsx";
import { LoadingSkeleton } from "../components/LoadingSkeleton.jsx";
import { PageHeader } from "../components/PageHeader.jsx";
import { ProductSelector } from "../components/ProductSelector.jsx";
import { StatusBadge } from "../components/StatusBadge.jsx";
import { useForecastDimensions } from "../hooks/useForecastDimensions.js";
import { getAggregateAssociationBenchmark, getAssociationComparison, getEvaluationWindowed } from "../services/api.js";
import { displayOrDash, fmtNumber, fmtPct } from "../utils/format.js";

function MetricCompare({ label, standard, basket, deltaPct, lowerIsBetter = true }) {
  const improved = deltaPct != null && (lowerIsBetter ? deltaPct < 0 : deltaPct > 0);
  const worse = deltaPct != null && (lowerIsBetter ? deltaPct > 0 : deltaPct < 0);
  return (
    <div className="card">
      <div className="muted" style={{ fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.04em" }}>
        {label}
      </div>
      <div className="kpi-grid" style={{ marginTop: "0.55rem" }}>
        <div>
          <div className="muted" style={{ fontSize: "0.75rem" }}>
            Standard Baseline
          </div>
          <strong style={{ fontSize: "1.15rem" }}>{displayOrDash(standard)}</strong>
        </div>
        <div>
          <div className="muted" style={{ fontSize: "0.75rem" }}>
            Basket-Enhanced
          </div>
          <strong style={{ fontSize: "1.15rem" }}>{displayOrDash(basket)}</strong>
        </div>
        <div>
          <div className="muted" style={{ fontSize: "0.75rem" }}>
            Change
          </div>
          <strong
            style={{
              fontSize: "1.15rem",
              color: improved ? "var(--success)" : worse ? "var(--danger)" : "var(--muted)",
            }}
          >
            {deltaPct == null ? "—" : `${deltaPct > 0 ? "+" : ""}${Number(deltaPct).toFixed(1)}%`}
          </strong>
        </div>
      </div>
    </div>
  );
}

export function EvaluationPage() {
  const { sku, setSku, skuOptions, bootstrapping, bootstrapError } = useForecastDimensions();
  const [windowDays, setWindowDays] = useState(7);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [cmp, setCmp] = useState(null);
  const [cmpLoading, setCmpLoading] = useState(false);
  const [cmpError, setCmpError] = useState(null);

  // Aggregate multi-SKU benchmark state
  const [aggBenchmark, setAggBenchmark] = useState(null);
  const [aggLoading, setAggLoading] = useState(false);
  const [aggError, setAggError] = useState(null);

  // Load aggregate benchmark once
  const loadAggregateBenchmark = async (forceRefresh = false) => {
    setAggLoading(true);
    setAggError(null);
    try {
      const res = await getAggregateAssociationBenchmark({
        limit: 15,
        window_days: windowDays,
        train_window: 30,
        refresh: forceRefresh,
      });
      setAggBenchmark(res);
    } catch (e) {
      setAggError(e?.response?.data?.detail || e.message || "Failed to load aggregate benchmark");
    } finally {
      setAggLoading(false);
    }
  };

  useEffect(() => {
    loadAggregateBenchmark(false);
  }, [windowDays]);

  // Per-SKU evaluations
  useEffect(() => {
    if (!sku) {
      setData(null);
      return;
    }
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await getEvaluationWindowed(sku, { window_days: windowDays, train_window: 30 });
        if (!cancelled) setData(res ?? null);
      } catch (e) {
        if (!cancelled) setError(e?.response?.data?.detail || e?.message || "Failed to load evaluation");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sku, windowDays]);

  useEffect(() => {
    if (!sku) {
      setCmp(null);
      return;
    }
    let cancelled = false;
    (async () => {
      setCmpLoading(true);
      setCmpError(null);
      try {
        const res = await getAssociationComparison(sku, { window_days: windowDays, train_window: 30 });
        if (!cancelled) setCmp(res);
      } catch (e) {
        if (!cancelled) setCmpError(e?.response?.data?.detail || e.message || "Comparison failed");
      } finally {
        if (!cancelled) setCmpLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [sku, windowDays]);

  const series = useMemo(() => {
    const raw = Array.isArray(data?.actual_vs_forecast_last_n_days) ? data.actual_vs_forecast_last_n_days : [];
    return raw.map((r) => ({
      ds: r?.ds ?? "",
      forecast: Number(r?.yhat ?? 0),
      actual: Number(r?.yhat_lower ?? 0),
    }));
  }, [data]);

  const maeDelta = cmp?.improvement_pct?.mae_pct;
  const summary =
    cmp == null
      ? null
      : !cmp.associations_available
        ? "Basket-enhanced forecasting could not be compared for this product because no association signals were available — both sides match the baseline."
        : maeDelta == null
          ? "Comparison completed, but improvement percentage could not be computed."
          : maeDelta < 0
            ? `For this product, basket-enhanced forecasting improved MAE by ${Math.abs(maeDelta).toFixed(1)}%.`
            : maeDelta > 0
              ? `For this product, basket-enhanced forecasting did not improve MAE (error increased by ${maeDelta.toFixed(1)}%).`
              : "For this product, no MAE improvement was observed.";

  const aggColumns = useMemo(
    () => [
      {
        header: "Product / StockCode",
        accessor: "sku",
        cell: (row) => (
          <div>
            <strong style={{ cursor: "pointer", color: "var(--accent)" }} onClick={() => setSku(row.sku)}>
              {row.sku}
            </strong>
            {row.description && (
              <span className="muted" style={{ display: "block", fontSize: "0.75rem" }}>
                {row.description}
              </span>
            )}
          </div>
        ),
      },
      {
        header: "Standard MAE",
        accessor: "baseline_mae",
        cell: (row) => fmtNumber(row.baseline_mae, 2),
      },
      {
        header: "Basket MAE",
        accessor: "basket_mae",
        cell: (row) => fmtNumber(row.basket_mae, 2),
      },
      {
        header: "MAE Change",
        accessor: "mae_change_pct",
        cell: (row) => (
          <span
            style={{
              fontWeight: 600,
              color:
                row.mae_change_pct < -0.1
                  ? "var(--success)"
                  : row.mae_change_pct > 0.1
                    ? "var(--danger)"
                    : "var(--muted)",
            }}
          >
            {row.mae_change_pct > 0 ? "+" : ""}
            {row.mae_change_pct.toFixed(1)}%
          </span>
        ),
      },
      {
        header: "WAPE (Std / Bsk)",
        accessor: "wape",
        cell: (row) =>
          row.baseline_wape != null && row.basket_wape != null
            ? `${fmtPct(row.baseline_wape * 100, 0)} / ${fmtPct(row.basket_wape * 100, 0)}`
            : "—",
      },
      {
        header: "Standard RMSE",
        accessor: "baseline_rmse",
        cell: (row) => fmtNumber(row.baseline_rmse, 2),
      },
      {
        header: "Basket RMSE",
        accessor: "basket_rmse",
        cell: (row) => fmtNumber(row.basket_rmse, 2),
      },
      {
        header: "Stockout (Std / Bsk)",
        accessor: "stockout",
        cell: (row) => `${fmtPct(row.baseline_stockout_rate, 0)} / ${fmtPct(row.basket_stockout_rate, 0)}`,
      },
      {
        header: "Outcome",
        accessor: "status",
        cell: (row) => (
          <StatusBadge
            label={row.status === "improved" ? "Improved" : row.status === "worsened" ? "Worsened" : "Tied"}
            tone={row.status === "improved" ? "success" : row.status === "worsened" ? "danger" : "neutral"}
          />
        ),
      },
    ],
    [setSku],
  );

  return (
    <div>
      <PageHeader
        title="Does Basket Information Improve Forecasting?"
        lead="Empirical research evaluation: Standard time-series forecasting versus basket-enhanced forecasting with zero future leakage."
        actions={
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => loadAggregateBenchmark(true)}
            disabled={aggLoading}
          >
            {aggLoading ? "Benchmarking…" : "Rerun Batch Benchmark"}
          </button>
        }
      />

      {/* Academic Disclaimer Alert */}
      <AlertBanner tone="info">
        <strong>Research Methodology Note:</strong> Demand series and market basket co-occurrences are observed
        from UCI Online Retail II transactions (UK 2009–2011). Inventory positions, lead times, safety stocks, and
        replenishment outcomes are simulated under policy evaluation. All rolling backtests strictly enforce zero
        future-regressor leakage and zero temporal MBA leakage.
      </AlertBanner>

      {/* AGGREGATE COHORT BENCHMARK SECTION */}
      <section className="section" style={{ marginTop: "1rem" }}>
        <div className="section-head">
          <div>
            <h2>Cohort Benchmark Across Evaluated SKUs</h2>
            <p className="muted" style={{ margin: 0, fontSize: "0.85rem" }}>
              Batch evaluation across {aggBenchmark?.cohort_size ?? "—"} products with active association rules.
            </p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <label className="field" style={{ margin: 0, flexDirection: "row", alignItems: "center", gap: "0.4rem" }}>
              <span className="muted" style={{ fontSize: "0.8rem" }}>Fold Window:</span>
              <select
                className="select"
                value={windowDays}
                onChange={(e) => setWindowDays(Number(e.target.value))}
                style={{ minWidth: 90, padding: "0.25rem 0.5rem" }}
              >
                {[7, 14, 30].map((w) => (
                  <option key={w} value={w}>
                    {w} days
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {aggLoading && <LoadingSkeleton label="Computing multi-SKU benchmark across cohort…" />}
        {aggError && <AlertBanner tone="danger">{aggError}</AlertBanner>}

        {!aggLoading && aggBenchmark && (
          <>
            <div className="kpi-grid" style={{ marginBottom: "1rem" }}>
              <BusinessMetricCard
                label="Evaluated Cohort"
                value={`${aggBenchmark.cohort_size ?? 0} SKUs`}
                tooltip="Products meeting minimum history requirements (≥30 sale days) with active basket association signals."
              />
              <BusinessMetricCard
                label="Basket-Enhanced Wins"
                value={`${aggBenchmark.improved_pct ?? 0}%`}
                hint={`${aggBenchmark.improved_count ?? 0} of ${aggBenchmark.cohort_size ?? 0} SKUs`}
                tooltip="Percentage of SKUs where basket-enhanced forecasting achieved lower MAE than baseline."
              />
              <BusinessMetricCard
                label="Baseline Wins"
                value={`${aggBenchmark.worsened_pct ?? 0}%`}
                hint={`${aggBenchmark.worsened_count ?? 0} of ${aggBenchmark.cohort_size ?? 0} SKUs`}
                tooltip="Percentage of SKUs where standard time-series baseline achieved lower MAE."
              />
              <BusinessMetricCard
                label="Median MAE Change"
                value={
                  aggBenchmark.median_mae_change_pct != null
                    ? `${aggBenchmark.median_mae_change_pct > 0 ? "+" : ""}${aggBenchmark.median_mae_change_pct}%`
                    : "0%"
                }
                hint={
                  (aggBenchmark.median_mae_change_pct ?? 0) < 0
                    ? "Median error reduction"
                    : "Median error change"
                }
                tooltip="Median percentage change in Mean Absolute Error across all evaluated SKUs. Negative indicates improvement."
              />
              <BusinessMetricCard
                label="Median WAPE Change"
                value={
                  aggBenchmark.median_wape_change_pct != null
                    ? `${aggBenchmark.median_wape_change_pct > 0 ? "+" : ""}${aggBenchmark.median_wape_change_pct}%`
                    : "0%"
                }
                hint={
                  (aggBenchmark.median_wape_change_pct ?? 0) < 0
                    ? "Median WAPE reduction"
                    : "Median WAPE change"
                }
                tooltip="Median percentage change in Weighted Absolute Percentage Error across all evaluated SKUs. Negative indicates improvement."
              />
              <BusinessMetricCard
                label="Wilcoxon Signed-Rank"
                value={
                  aggBenchmark.statistical_test?.p_value != null
                    ? `p = ${aggBenchmark.statistical_test.p_value}`
                    : "N/A"
                }
                hint={
                  aggBenchmark.statistical_test?.significant_at_05
                    ? "Significant (p < 0.05)"
                    : "Not significant (p ≥ 0.05)"
                }
                tooltip="Paired non-parametric Wilcoxon signed-rank test across baseline vs basket-enhanced MAE values."
              />
            </div>

            <div className="card">
              <h3 className="card-title" style={{ marginBottom: "0.5rem" }}>
                Per-Product Benchmark Results (Click a row to inspect in detail)
              </h3>
              <DataTable columns={aggColumns} data={aggBenchmark.sku_results || []} />
            </div>
          </>
        )}
      </section>

      {/* INDIVIDUAL PRODUCT DRILLDOWN SECTION */}
      <section className="section" style={{ marginTop: "2rem" }}>
        <div className="section-head">
          <h2>Product-Level Detailed Evaluation</h2>
        </div>

        {bootstrapping && <LoadingSkeleton label="Loading product catalog…" />}
        {bootstrapError && <AlertBanner tone="danger">{bootstrapError}</AlertBanner>}

        {!bootstrapping && (
          <div className="control-row">
            <ProductSelector options={skuOptions} value={sku} onChange={setSku} label="Select Product to Drill Down" />
          </div>
        )}

        {!bootstrapping && !sku && (
          <EmptyState title="No product selected" description="Choose a StockCode above or click a product in the benchmark table." />
        )}

        {loading && sku && <LoadingSkeleton label="Running rolling backtest…" variant="chart" />}
        {error && <AlertBanner tone="danger">{error}</AlertBanner>}

        {cmpLoading && <LoadingSkeleton label="Comparing standard vs basket-enhanced forecasts…" />}
        {cmpError && <AlertBanner tone="warning">{String(cmpError)}</AlertBanner>}

        {!cmpLoading && cmp && (
          <div style={{ marginTop: "1rem" }}>
            <div className="section-head">
              <h3>Detailed Metrics for {sku}</h3>
              <StatusBadge
                label={cmp.associations_available ? "Association signals used" : "No association signals"}
                tone={cmp.associations_available ? "info" : "neutral"}
              />
            </div>

            {summary && <AlertBanner tone={maeDelta != null && maeDelta < 0 ? "info" : "muted"}>{summary}</AlertBanner>}

            {/* Observed Forecast Error */}
            <h4 style={{ margin: "1rem 0 0.5rem", fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.04em", color: "var(--muted)" }}>
              1. Observed Forecast Error (Backtest Against Actual Demand)
            </h4>
            {data?.metrics?.calendar_days != null && (
              <p className="muted" style={{ fontSize: "0.85rem", margin: "0.25rem 0 0.75rem" }}>
                <strong>Series Completeness:</strong> {data.metrics.calendar_days} calendar days · {data.metrics.sales_days} sales days ·{" "}
                {data.metrics.zero_demand_days} zero-demand days ({data.metrics.zero_demand_days_pct}%) · Calendar mean:{" "}
                {fmtNumber(data.metrics.avg_daily_demand, 2)} units/day (vs {fmtNumber(data.metrics.tx_avg_daily_demand, 2)} on sales-only days).
              </p>
            )}
            <div className="compare-grid">
              <MetricCompare
                label="MAE"
                standard={cmp.baseline?.n_windows > 0 ? fmtNumber(cmp.baseline.mae, 2) : null}
                basket={cmp.association_aware?.n_windows > 0 ? fmtNumber(cmp.association_aware.mae, 2) : null}
                deltaPct={cmp.improvement_pct?.mae_pct}
              />
              <MetricCompare
                label="RMSE"
                standard={cmp.baseline?.n_windows > 0 ? fmtNumber(cmp.baseline.rmse, 2) : null}
                basket={cmp.association_aware?.n_windows > 0 ? fmtNumber(cmp.association_aware.rmse, 2) : null}
                deltaPct={cmp.improvement_pct?.rmse_pct}
              />
              <MetricCompare
                label="WAPE"
                standard={cmp.baseline?.wape != null ? fmtPct(cmp.baseline.wape * 100, 1) : null}
                basket={cmp.association_aware?.wape != null ? fmtPct(cmp.association_aware.wape * 100, 1) : null}
                deltaPct={cmp.improvement_pct?.wape_pct}
              />
              <MetricCompare
                label="MAPE"
                standard={cmp.baseline?.n_windows > 0 && cmp.baseline.mape != null ? fmtPct(cmp.baseline.mape, 1) : null}
                basket={cmp.association_aware?.n_windows > 0 && cmp.association_aware.mape != null ? fmtPct(cmp.association_aware.mape, 1) : null}
                deltaPct={cmp.improvement_pct?.mape_pct}
              />
            </div>

            {/* Simulated Policy Outcomes */}
            <h4 style={{ margin: "1.2rem 0 0.5rem", fontSize: "0.9rem", textTransform: "uppercase", letterSpacing: "0.04em", color: "var(--muted)" }}>
              2. Policy Simulation (Simulated Inventory Outcomes Driven by Each Forecast)
            </h4>
            <div className="compare-grid">
              <MetricCompare
                label="Stockout Rate (Sim.)"
                standard={cmp.baseline?.stockout_rate != null ? fmtPct(cmp.baseline.stockout_rate, 1) : null}
                basket={cmp.association_aware?.stockout_rate != null ? fmtPct(cmp.association_aware.stockout_rate, 1) : null}
                deltaPct={cmp.improvement_pct?.stockout_rate_pct}
              />
              <MetricCompare
                label="Overstock Rate (Sim.)"
                standard={cmp.baseline?.overstock_percentage != null ? fmtPct(cmp.baseline.overstock_percentage, 1) : null}
                basket={cmp.association_aware?.overstock_percentage != null ? fmtPct(cmp.association_aware.overstock_percentage, 1) : null}
                deltaPct={cmp.improvement_pct?.overstock_percentage_pct}
              />
              <MetricCompare
                label="Avg Order Quantity"
                standard={cmp.baseline?.avg_order_qty != null ? fmtNumber(cmp.baseline.avg_order_qty, 1) : null}
                basket={cmp.association_aware?.avg_order_qty != null ? fmtNumber(cmp.association_aware.avg_order_qty, 1) : null}
                deltaPct={_pct_change(cmp.baseline?.avg_order_qty || 0, cmp.association_aware?.avg_order_qty || 0)}
              />
            </div>

            {Array.isArray(cmp.related_skus_used) && cmp.related_skus_used.length > 0 ? (
              <div className="card" style={{ marginTop: "1rem" }}>
                <h4 className="card-title" style={{ fontSize: "0.95rem" }}>
                  Temporally-Valid Associated SKUs Used as Regressors
                </h4>
                <ul style={{ margin: 0, paddingLeft: "1.1rem", color: "var(--muted)" }}>
                  {cmp.related_skus_used.map((r) => (
                    <li key={r.sku || r.regressor}>
                      <strong>{r.sku}</strong>
                      {r.lift != null ? ` · Lift ${Number(r.lift).toFixed(2)}×` : ""}
                      {r.confidence != null ? ` · Confidence ${fmtPct(Number(r.confidence) * 100, 0)}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        )}

        {!loading && !error && data && (
          <div style={{ marginTop: "1rem" }}>
            <div className="section-head">
              <h3>Rolling Backtest Trajectory</h3>
            </div>
            {series.length > 0 ? (
              <ChartContainer title="Actual vs Aligned Backtest Forecast" meta="Strict walk-forward predictions with no future regressor leakage.">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={series}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="ds" tick={{ fill: "var(--muted)", fontSize: 11 }} />
                    <YAxis tick={{ fill: "var(--muted)", fontSize: 11 }} />
                    <Tooltip contentStyle={{ background: "#0f161e", border: "1px solid var(--border)" }} />
                    <Legend />
                    <Line type="monotone" dataKey="actual" stroke="#d4a017" dot={false} name="Actual Demand" />
                    <Line type="monotone" dataKey="forecast" stroke="#5b9fd4" dot={false} name="Forecast" />
                  </LineChart>
                </ResponsiveContainer>
              </ChartContainer>
            ) : (
              <EmptyState
                title="Evaluation requires additional historical observations"
                description="Pick a StockCode with enough distinct sale days for a rolling backtest."
              />
            )}
          </div>
        )}
      </section>
    </div>
  );
}

function _pct_change(base, enh) {
  if (base === 0) return null;
  return ((enh - base) / Math.abs(base)) * 100.0;
}
