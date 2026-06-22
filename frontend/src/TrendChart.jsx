import { useMemo } from 'react'

const CHART_WIDTH = 100   // percent-based viewBox, scales responsively
const CHART_HEIGHT = 240
const PADDING = { top: 20, right: 16, bottom: 28, left: 16 }

/**
 * TrendChart: plots validation accuracy over time as a line, with a
 * dashed reference line at 50% (coin flip) and the signal threshold.
 * Points that cleared the bar (is_signal) are marked distinctly.
 *
 * Deliberately shows EVERY check, not just signal days -- a flat line
 * hovering near 50% for weeks is itself the honest, important result.
 */
export default function TrendChart({ points, minAccuracy = 0.55 }) {
  const { pathD, dots, yTicks, xLabels } = useMemo(() => {
    if (!points || points.length === 0) {
      return { pathD: '', dots: [], yTicks: [], xLabels: [] }
    }

    const innerW = CHART_WIDTH - PADDING.left - PADDING.right
    const innerH = CHART_HEIGHT - PADDING.top - PADDING.bottom

    const accuracies = points.map((p) => p.accuracy)
    const minY = Math.min(0.3, ...accuracies) - 0.05
    const maxY = Math.max(0.7, ...accuracies) + 0.05

    const toX = (i) => PADDING.left + (points.length === 1 ? innerW / 2 : (i / (points.length - 1)) * innerW)
    const toY = (acc) => PADDING.top + innerH - ((acc - minY) / (maxY - minY)) * innerH

    const pathD = points
      .map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i).toFixed(2)} ${toY(p.accuracy).toFixed(2)}`)
      .join(' ')

    const dots = points.map((p, i) => ({
      x: toX(i), y: toY(p.accuracy), isSignal: p.is_signal, accuracy: p.accuracy,
      timestamp: p.timestamp, asset: p.asset,
    }))

    const yTicks = [0.4, 0.5, 0.6, 0.7].filter((v) => v >= minY && v <= maxY)
      .map((v) => ({ value: v, y: toY(v) }))

    const xLabels = points.length > 1
      ? [points[0], points[points.length - 1]].map((p, idx) => ({
          x: idx === 0 ? toX(0) : toX(points.length - 1),
          label: p.timestamp?.slice(0, 10),
        }))
      : []

    return { pathD, dots, yTicks, xLabels, minY, maxY,
      thresholdY: PADDING.top + innerH - ((minAccuracy - minY) / (maxY - minY)) * innerH,
      coinFlipY: PADDING.top + innerH - ((0.5 - minY) / (maxY - minY)) * innerH }
  }, [points, minAccuracy])

  if (!points || points.length === 0) {
    return <p className="hint">No validated checks logged yet for this asset.</p>
  }

  const innerH = CHART_HEIGHT - PADDING.top - PADDING.bottom
  const minY = Math.min(0.3, ...points.map((p) => p.accuracy)) - 0.05
  const maxY = Math.max(0.7, ...points.map((p) => p.accuracy)) + 0.05
  const toY = (acc) => PADDING.top + innerH - ((acc - minY) / (maxY - minY)) * innerH

  return (
    <div className="trend-chart">
      <svg viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} preserveAspectRatio="none" className="trend-chart__svg">
        {/* Reference lines */}
        <line x1={PADDING.left} x2={CHART_WIDTH - PADDING.right} y1={toY(0.5)} y2={toY(0.5)}
              className="trend-chart__refline trend-chart__refline--coinflip" />
        <line x1={PADDING.left} x2={CHART_WIDTH - PADDING.right} y1={toY(minAccuracy)} y2={toY(minAccuracy)}
              className="trend-chart__refline trend-chart__refline--threshold" />

        {/* Y-axis ticks */}
        {yTicks.map((t) => (
          <text key={t.value} x={PADDING.left - 2} y={t.y + 3} className="trend-chart__ytick" textAnchor="start">
            {(t.value * 100).toFixed(0)}
          </text>
        ))}

        {/* The line */}
        <path d={pathD} className="trend-chart__line" fill="none" />

        {/* Points */}
        {dots.map((d, i) => (
          <circle key={i} cx={d.x} cy={d.y} r={d.isSignal ? 1.8 : 1.1}
                  className={`trend-chart__dot ${d.isSignal ? 'trend-chart__dot--signal' : ''}`}>
            <title>{`${d.asset} — ${(d.accuracy * 100).toFixed(1)}% — ${d.timestamp?.slice(0, 16).replace('T', ' ')}`}</title>
          </circle>
        ))}
      </svg>
      <div className="trend-chart__xlabels">
        {xLabels.map((l, i) => <span key={i}>{l.label}</span>)}
      </div>
      <div className="trend-chart__legend">
        <span><i className="trend-chart__legend-dot trend-chart__legend-dot--signal" /> cleared threshold</span>
        <span><i className="trend-chart__legend-dot" /> checked, no signal</span>
        <span className="trend-chart__legend-line">— 50% (coin flip)</span>
        <span className="trend-chart__legend-line trend-chart__legend-line--threshold">— {(minAccuracy * 100).toFixed(0)}% (signal threshold)</span>
      </div>
    </div>
  )
}
