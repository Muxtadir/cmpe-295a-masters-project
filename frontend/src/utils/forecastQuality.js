/**
 * Forecast quality classification from rolling MAE / MAPE / WAPE.
 *
 * NOTE ON METHODOLOGY:
 * The thresholds below (relative error ≤ 0.5 Good, ≤ 1.5 Moderate, > 1.5 Poor) are
 * OPERATOR-FACING HEURISTICS for UI operational badges, NOT academic standard thresholds.
 *
 * In retail operations, unweighted pointwise MAPE is mathematically unstable on intermittent
 * series because days with low or near-zero sales cause division-by-near-zero explosion.
 *
 * Preferred behavior:
 * - For normal, non-intermittent series: allows MAPE and WAPE to contribute to quality rating.
 * - For strongly intermittent series (zero-demand days ≥ 20%) or obviously distorted MAPE (>80%):
 *   the quality badge is based strictly on volume-weighted forecast error (WAPE / Relative MAE),
 *   and an explanatory notice is surfaced.
 * - Poor performance is NOT masked: if WAPE is high (e.g. > 150%), the badge honestly reports Poor.
 */

export function classifyForecastQuality({
  mape,
  mae,
  wape,
  avgDailyDemand,
  zeroDemandDaysPct,
  nWindows,
}) {
  if (!nWindows || nWindows <= 0) {
    return { label: null, tone: "neutral", warning: "Not enough history for a backtest yet." };
  }

  const mVal = mape != null && !Number.isNaN(Number(mape)) ? Number(mape) : null;
  const wVal = wape != null && !Number.isNaN(Number(wape)) ? Number(wape) : null;
  const zeroPct = zeroDemandDaysPct != null && !Number.isNaN(Number(zeroDemandDaysPct))
    ? Number(zeroDemandDaysPct)
    : 0;

  // Intermittent demand / distortion check
  const isIntermittent = zeroPct >= 20.0 || (mVal != null && mVal > 80.0);

  // 1. Classical MAPE classification (only used on non-intermittent series)
  let mapeClass = null;
  if (mVal != null && !isIntermittent) {
    if (mVal <= 30.0) mapeClass = "Good";
    else if (mVal <= 60.0) mapeClass = "Moderate";
    else mapeClass = "Poor";
  }

  // 2. Volume-weighted / Relative error classification (WAPE or MAE / mean(actual))
  let relError = null;
  if (wVal != null) {
    relError = wVal;
  } else if (mae != null && avgDailyDemand != null && Number(avgDailyDemand) > 0) {
    relError = Number(mae) / Number(avgDailyDemand);
  }

  let relClass = null;
  if (relError != null) {
    if (relError <= 0.5) relClass = "Good";
    else if (relError <= 1.5) relClass = "Moderate";
    else relClass = "Poor";
  }

  // Final label determination
  let label = "Moderate";
  let warning = null;

  if (isIntermittent) {
    // Strictly base quality rating on volume-weighted error
    label = relClass || "Moderate";
    warning =
      "Pointwise MAPE is unstable for this intermittent-demand product; quality is rated using volume-weighted forecast error.";
  } else if (relClass && mapeClass) {
    // Non-intermittent: require consensus or prioritize volume-weighted metric
    if (relClass === "Good" && mapeClass === "Good") label = "Good";
    else if (relClass === "Poor" && mapeClass === "Poor") label = "Poor";
    else label = relClass;
    if (mVal != null && mVal > 60.0) {
      warning = "Higher forecast variance observed across backtest windows.";
    }
  } else {
    label = relClass || mapeClass || "Moderate";
  }

  const tone = label === "Good" ? "success" : label === "Moderate" ? "warning" : "danger";

  return { label, tone, warning, isIntermittent, relError };
}
