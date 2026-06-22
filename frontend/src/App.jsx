import { useState, useCallback } from 'react'
import DistributionStrip from './DistributionStrip.jsx'
import TrendChart from './TrendChart.jsx'
import { runScan, runSimulate, uploadCsv, getHistory, getTrend } from './api.js'
import './app.css'

const DEFAULT_PARAMS = { windowSize: 20, horizon: 10, kNeighbors: 50 }

export default function App() {
  const [asset, setAsset] = useState('SYNTHETIC-DEMO')
  const [params, setParams] = useState(DEFAULT_PARAMS)
  const [useCachedData, setUseCachedData] = useState(false)

  const [scanResult, setScanResult] = useState(null)
  const [scanLoading, setScanLoading] = useState(false)
  const [scanError, setScanError] = useState(null)

  const [dollarAmount, setDollarAmount] = useState('20')
  const [simResult, setSimResult] = useState(null)
  const [simLoading, setSimLoading] = useState(false)
  const [simError, setSimError] = useState(null)

  const [uploadStatus, setUploadStatus] = useState(null)
  const [uploading, setUploading] = useState(false)

  const [history, setHistory] = useState(null)
  const [historyLoading, setHistoryLoading] = useState(false)
  const [showHistory, setShowHistory] = useState(false)

  const [trend, setTrend] = useState(null)
  const [trendLoading, setTrendLoading] = useState(false)
  const [showTrend, setShowTrend] = useState(false)

  const handleScan = useCallback(async () => {
    setScanLoading(true)
    setScanError(null)
    setSimResult(null)
    try {
      const result = await runScan({
        asset,
        windowSize: params.windowSize,
        horizon: params.horizon,
        kNeighbors: params.kNeighbors,
        runValidation: true,
        useCachedData,
      })
      setScanResult(result)
    } catch (e) {
      setScanError(e.message)
      setScanResult(null)
    } finally {
      setScanLoading(false)
    }
  }, [asset, params, useCachedData])

  const handleSimulate = useCallback(async () => {
    const amount = parseFloat(dollarAmount)
    if (!amount || amount <= 0) {
      setSimError('Enter a position size greater than 0.')
      return
    }
    setSimLoading(true)
    setSimError(null)
    try {
      const result = await runSimulate({
        asset,
        windowSize: params.windowSize,
        horizon: params.horizon,
        kNeighbors: params.kNeighbors,
        dollarAmount: amount,
        leverage: 1.0,
      })
      setSimResult(result.simulation)
    } catch (e) {
      setSimError(e.message)
      setSimResult(null)
    } finally {
      setSimLoading(false)
    }
  }, [asset, params, dollarAmount])

  const handleUpload = useCallback(async (file) => {
    if (!file) return
    setUploading(true)
    setUploadStatus(null)
    try {
      const result = await uploadCsv(asset, file)
      setUploadStatus({ ok: true, ...result })
      setUseCachedData(true)
    } catch (e) {
      setUploadStatus({ ok: false, message: e.message })
    } finally {
      setUploading(false)
    }
  }, [asset])

  const handleToggleHistory = useCallback(async () => {
    if (!showHistory) {
      setHistoryLoading(true)
      try {
        const result = await getHistory(asset)
        setHistory(result.records)
      } catch (e) {
        setHistory([])
      } finally {
        setHistoryLoading(false)
      }
    }
    setShowHistory((s) => !s)
  }, [asset, showHistory])

  const handleToggleTrend = useCallback(async () => {
    if (!showTrend) {
      setTrendLoading(true)
      try {
        const result = await getTrend(asset)
        setTrend(result.points)
      } catch (e) {
        setTrend([])
      } finally {
        setTrendLoading(false)
      }
    }
    setShowTrend((s) => !s)
  }, [asset, showTrend])

  const reading = scanResult?.reading
  const validation = scanResult?.validation

  return (
    <div className="shell">
      <header className="masthead">
        <div className="masthead__eyebrow">PATTERN INSTRUMENT — NOT A FORECAST</div>
        <h1 className="masthead__title">Golden Eye</h1>
        <p className="masthead__sub">
          Finds historically similar price shapes and reports what actually happened next.
          No system, including this one, knows the future — every number below is a
          measurement of the past, not a promise about tomorrow.
        </p>
      </header>

      <main className="panel-grid">
        {/* ---- Controls ---- */}
        <section className="panel panel--controls">
          <h2 className="panel__title">01 — Set up the read</h2>

          <label className="field">
            <span className="field__label">Asset identifier</span>
            <input
              className="field__input"
              value={asset}
              onChange={(e) => setAsset(e.target.value)}
              placeholder="e.g. BTCUSD, AAPL, SYNTHETIC-DEMO"
            />
          </label>

          <div className="field-row">
            <label className="field">
              <span className="field__label">Window</span>
              <input
                type="number" className="field__input field__input--num"
                value={params.windowSize}
                onChange={(e) => setParams((p) => ({ ...p, windowSize: Number(e.target.value) }))}
              />
            </label>
            <label className="field">
              <span className="field__label">Horizon</span>
              <input
                type="number" className="field__input field__input--num"
                value={params.horizon}
                onChange={(e) => setParams((p) => ({ ...p, horizon: Number(e.target.value) }))}
              />
            </label>
            <label className="field">
              <span className="field__label">K-neighbors</span>
              <input
                type="number" className="field__input field__input--num"
                value={params.kNeighbors}
                onChange={(e) => setParams((p) => ({ ...p, kNeighbors: Number(e.target.value) }))}
              />
            </label>
          </div>

          <div className="upload-row">
            <label className="upload-button">
              {uploading ? 'Uploading…' : 'Upload OHLCV CSV'}
              <input
                type="file" accept=".csv" hidden
                onChange={(e) => handleUpload(e.target.files?.[0])}
              />
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={useCachedData}
                onChange={(e) => setUseCachedData(e.target.checked)}
              />
              <span>Use saved data for this asset</span>
            </label>
          </div>
          {uploadStatus && (
            <p className={`upload-status ${uploadStatus.ok ? 'upload-status--ok' : 'upload-status--err'}`}>
              {uploadStatus.ok
                ? `Saved ${uploadStatus.rows_saved} candles (${uploadStatus.date_range[0]} to ${uploadStatus.date_range[1]})`
                : uploadStatus.message}
            </p>
          )}
          {!useCachedData && (
            <p className="hint">No CSV uploaded — will run on synthetic demo data, which proves nothing about real markets.</p>
          )}

          <button className="btn btn--primary" onClick={handleScan} disabled={scanLoading}>
            {scanLoading ? 'Reading the pattern…' : 'Run pattern scan'}
          </button>
          {scanError && <p className="error-text">{scanError}</p>}
        </section>

        {/* ---- Validation ---- */}
        {validation && (
          <section className={`panel panel--validation verdict--${validation.verdict?.toLowerCase()}`}>
            <h2 className="panel__title">02 — Honesty check</h2>
            <div className="verdict-row">
              <div className="verdict-accuracy">
                {validation.accuracy !== null ? `${(validation.accuracy * 100).toFixed(1)}%` : '—'}
              </div>
              <div className="verdict-detail">
                <div className="verdict-label">{verdictLabel(validation.verdict)}</div>
                <div className="verdict-sub">
                  {validation.n_tests} out-of-sample tests, no lookahead. 50% = coin flip.
                </div>
              </div>
            </div>
            {validation.verdict === 'LIKELY_NOISE' && (
              <p className="warning-text">
                This is at or near coin-flip accuracy. Treat the read below with real skepticism —
                the pattern-matching has not found a dependable edge at these settings.
              </p>
            )}
          </section>
        )}

        {/* ---- Reading ---- */}
        {reading && (
          <section className="panel panel--reading">
            <h2 className="panel__title">03 — Current pattern read</h2>
            <div className="reading-stats">
              <Stat label="Probability up" value={`${(reading.probability_up * 100).toFixed(1)}%`} />
              <Stat label="Expected move" value={fmtPct(reading.expected_move_pct)} tone={toneOf(reading.expected_move_pct)} />
              <Stat label="Sample size" value={reading.confidence_sample_size} />
              <Stat label="Horizon" value={`${reading.horizon_candles} candles`} />
            </div>

            {reading.is_low_confidence && (
              <p className="warning-text">Low sample size — treat this read with skepticism.</p>
            )}

            <DistributionStrip
              outcomesPct={reading.raw_outcomes_pct}
              worstPct={reading.worst_case_pct}
              medianPct={reading.median_move_pct}
              bestPct={reading.best_case_pct}
            />
          </section>
        )}

        {/* ---- Simulator ---- */}
        {reading && (
          <section className="panel panel--simulate">
            <h2 className="panel__title">04 — Simulate a position</h2>
            <p className="hint">
              See what this exact dollar amount would have returned across every historical
              analogue above — not a single confident number, the real spread.
            </p>
            <div className="sim-input-row">
              <span className="sim-dollar">$</span>
              <input
                type="number" className="field__input field__input--num sim-input"
                value={dollarAmount}
                onChange={(e) => setDollarAmount(e.target.value)}
              />
              <button className="btn btn--secondary" onClick={handleSimulate} disabled={simLoading}>
                {simLoading ? 'Calculating…' : 'Simulate'}
              </button>
            </div>
            {simError && <p className="error-text">{simError}</p>}

            {simResult && (
              <div className="sim-results">
                <Stat label="Win rate" value={`${simResult.historical_win_rate}%`} />
                <Stat label="Avg profit if win" value={`$${simResult.avg_profit_if_win_usd.toFixed(2)}`} tone="up" />
                <Stat label="Avg loss if lose" value={`$${simResult.avg_loss_if_lose_usd.toFixed(2)}`} tone="down" />
                <Stat label="Best case" value={`$${simResult.best_case_usd.toFixed(2)}`} tone="up" />
                <Stat label="Worst case" value={`$${simResult.worst_case_usd.toFixed(2)}`} tone="down" />
                <Stat
                  label="Expected value"
                  value={`$${simResult.expected_value_usd.toFixed(2)}`}
                  tone={toneOf(simResult.expected_value_usd)}
                  highlight
                />
                <p className="disclaimer-text">
                  Historical distribution from {simResult.num_historical_analogues} analogues.
                  Not a guarantee — past patterns do not assure future results.
                </p>
              </div>
            )}
          </section>
        )}

        {/* ---- Trend ---- */}
        <section className="panel panel--trend">
          <button className="btn btn--ghost" onClick={handleToggleTrend}>
            {showTrend ? 'Hide accuracy trend' : 'Show accuracy trend'}
          </button>
          {showTrend && (
            <div className="trend-wrap">
              {trendLoading && <p className="hint">Loading…</p>}
              {!trendLoading && trend && (
                <>
                  <p className="hint" style={{ marginTop: 16 }}>
                    Validation accuracy across every logged check for this asset, over time.
                    A flat line near 50% for a long stretch is itself the honest result — it
                    means no dependable edge has been found yet, not that the system is broken.
                  </p>
                  <TrendChart points={trend} minAccuracy={0.55} />
                </>
              )}
            </div>
          )}
        </section>

        {/* ---- History ---- */}
        <section className="panel panel--history">
          <button className="btn btn--ghost" onClick={handleToggleHistory}>
            {showHistory ? 'Hide scan history' : 'Show scan history'}
          </button>
          {showHistory && (
            <div className="history-list">
              {historyLoading && <p className="hint">Loading…</p>}
              {!historyLoading && history?.length === 0 && (
                <p className="hint">No scans logged yet for this asset.</p>
              )}
              {!historyLoading && history?.map((row) => (
                <div key={row.id} className="history-row">
                  <div className="history-row__time">{row.timestamp?.slice(0, 19).replace('T', ' ')}</div>
                  <div className="history-row__body">
                    <span>w={row.window_size} h={row.horizon} k={row.k_neighbors}</span>
                    <span>prob_up={(row.probability_up * 100).toFixed(1)}%</span>
                    <span>move={fmtPct(row.expected_move_pct)}</span>
                    {row.validation_verdict && <span className={`tag tag--${row.validation_verdict.toLowerCase()}`}>{row.validation_verdict}</span>}
                    {row.simulated_amount_usd != null && (
                      <span>${row.simulated_amount_usd.toFixed(0)} → ${row.simulated_expected_value?.toFixed(2)}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>

      <footer className="footer">
        Golden Eye is a research tool, not financial advice. It does not guarantee profit.
        Trading carries real risk of loss.
      </footer>
    </div>
  )
}

function Stat({ label, value, tone, highlight }) {
  return (
    <div className={`stat ${highlight ? 'stat--highlight' : ''}`}>
      <div className="stat__label">{label}</div>
      <div className={`stat__value ${tone ? `stat__value--${tone}` : ''}`}>{value}</div>
    </div>
  )
}

function fmtPct(v) {
  if (v === null || v === undefined) return '—'
  return `${v >= 0 ? '+' : ''}${v.toFixed(2)}%`
}

function toneOf(v) {
  if (v === null || v === undefined) return undefined
  return v >= 0 ? 'up' : 'down'
}

function verdictLabel(verdict) {
  switch (verdict) {
    case 'POSSIBLE_EDGE': return 'Possible edge'
    case 'LIKELY_NOISE': return 'Likely noise'
    case 'INSUFFICIENT_DATA': return 'Insufficient data'
    default: return verdict || '—'
  }
}
