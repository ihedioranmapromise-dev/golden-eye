const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

async function handle(res) {
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch (_) {}
    throw new Error(detail)
  }
  return res.json()
}

export async function getAssets() {
  const res = await fetch(`${API_BASE}/assets`)
  return handle(res)
}

export async function uploadCsv(asset, file) {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch(`${API_BASE}/upload-csv?asset=${encodeURIComponent(asset)}`, {
    method: 'POST',
    body: formData,
  })
  return handle(res)
}

export async function runScan({ asset, windowSize, horizon, kNeighbors, runValidation, useCachedData }) {
  const res = await fetch(`${API_BASE}/scan`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      asset,
      window_size: windowSize,
      horizon,
      k_neighbors: kNeighbors,
      run_validation: runValidation,
      use_cached_data: useCachedData,
      save: true,
    }),
  })
  return handle(res)
}

export async function runSimulate({ asset, windowSize, horizon, kNeighbors, dollarAmount, leverage }) {
  const res = await fetch(`${API_BASE}/simulate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      asset,
      window_size: windowSize,
      horizon,
      k_neighbors: kNeighbors,
      dollar_amount: dollarAmount,
      leverage,
    }),
  })
  return handle(res)
}

export async function getHistory(asset, limit = 50) {
  const params = new URLSearchParams({ limit })
  if (asset) params.set('asset', asset)
  const res = await fetch(`${API_BASE}/history?${params.toString()}`)
  return handle(res)
}

export async function getTrend(asset, limit = 200) {
  const params = new URLSearchParams({ limit })
  if (asset) params.set('asset', asset)
  const res = await fetch(`${API_BASE}/trend?${params.toString()}`)
  return handle(res)
}
