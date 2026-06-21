import { useMemo } from 'react'

/**
 * DistributionStrip: the signature visual of Golden Eye.
 *
 * Plots every historical analogue's outcome as a tick mark along a
 * horizontal axis centered on zero. This is deliberately NOT a smoothed
 * bell curve -- it shows the actual, individual historical data points,
 * because the whole point of this tool is "here's what really happened
 * N times," not a fitted statistical fiction.
 */
export default function DistributionStrip({ outcomesPct, worstPct, medianPct, bestPct }) {
  const { ticks, axisMin, axisMax } = useMemo(() => {
    if (!outcomesPct || outcomesPct.length === 0) {
      return { ticks: [], axisMin: -1, axisMax: 1 }
    }
    const maxAbs = Math.max(...outcomesPct.map((v) => Math.abs(v)), 1)
    const pad = maxAbs * 0.15
    return {
      ticks: outcomesPct,
      axisMin: -(maxAbs + pad),
      axisMax: maxAbs + pad,
    }
  }, [outcomesPct])

  const toX = (val) => {
    const pct = (val - axisMin) / (axisMax - axisMin)
    return 4 + pct * 92 // leave 4% margin each side
  }

  return (
    <div className="dist-strip">
      <div className="dist-strip__rail">
        <div className="dist-strip__zero" style={{ left: `${toX(0)}%` }} />
        {ticks.map((v, i) => (
          <div
            key={i}
            className={`dist-strip__tick ${v >= 0 ? 'dist-strip__tick--up' : 'dist-strip__tick--down'}`}
            style={{ left: `${toX(v)}%` }}
            title={`${v >= 0 ? '+' : ''}${v.toFixed(2)}%`}
          />
        ))}
        <Marker label="worst" value={worstPct} x={toX(worstPct)} tone="down" />
        <Marker label="median" value={medianPct} x={toX(medianPct)} tone="neutral" />
        <Marker label="best" value={bestPct} x={toX(bestPct)} tone="up" />
      </div>
      <div className="dist-strip__axis-labels">
        <span>{axisMin.toFixed(1)}%</span>
        <span className="dist-strip__axis-zero-label">0%</span>
        <span>{axisMax.toFixed(1)}%</span>
      </div>
      <p className="dist-strip__caption">
        Each mark is one historical analogue. {ticks.length} found.
      </p>
    </div>
  )
}

function Marker({ label, value, x, tone }) {
  if (value === undefined || value === null) return null
  return (
    <div className={`dist-strip__marker dist-strip__marker--${tone}`} style={{ left: `${x}%` }}>
      <div className="dist-strip__marker-line" />
      <div className="dist-strip__marker-label">
        <span className="dist-strip__marker-tag">{label}</span>
        <span className="dist-strip__marker-value">{value >= 0 ? '+' : ''}{value.toFixed(2)}%</span>
      </div>
    </div>
  )
}
