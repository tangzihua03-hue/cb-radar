export const IS_STATIC_MODE = import.meta.env.VITE_STATIC_MODE === 'true'
export const REPO_URL: string = (import.meta.env.VITE_REPO_URL || '').replace(/\/+$/, '')

export interface SnapshotInfo {
  id: number
  trade_date: string
  captured_at: string
  source: string
  is_complete: number
  total_bonds: number
  file?: string
  summary?: MarketTemperature
}

export interface MarketTemperature {
  total_count: number
  avg_price: number | null
  median_price: number | null
  median_premium: number | null
  median_double_low: number | null
  up_count: number
  down_count: number
  flat_count: number
  discount_count: number
  low_price_count: number
  high_price_count: number
  stock_rally_count: number
  total_volume_yi: number
  temperature_label: string
}

export interface BondRow {
  bond_id: string
  bond_nm: string
  stock_id?: string
  stock_nm?: string
  price: number | null
  increase_rt: number | null
  sprice: number | null
  sincrease_rt: number | null
  convert_price: number | null
  convert_value: number | null
  premium_rt: number | null
  bond_value: number | null
  bond_premium_rt: number | null
  double_low: number | null
  curr_iss_amt: number | null
  volume: number | null
  turnover_rt: number | null
  year_left: number | null
  ytm_rt: number | null
  rating_cd?: string
  force_redeem_price?: number | null
  redeem_status?: string
  adjust_status?: string
  maturity_dt?: string
  last_trade_dt?: string
  last_convert_dt?: string
  industry?: string
  concepts?: string
  stock_float_mv?: number | null
  elasticity_score?: number
}

export interface WatchlistEvalItem {
  id?: number
  bond_id: string
  bond_nm: string
  price_op: string
  price_target: number | null
  premium_op: string
  premium_target: number | null
  change_op: string
  change_target: number | null
  watch_type: string
  tags: string
  notes: string
  enabled: number
  status: 'triggered' | 'watching' | 'missing'
  hit_reasons: string[]
  cautions: string[]
  distance_pct: number | null
  bond: BondRow | null
  local_only?: boolean
}

export interface KillPremiumAlert {
  bond_id: string
  bond_nm: string
  stock_nm?: string
  price: number | null
  premium_rt: number | null
  sprice: number | null
  force_redeem_price: number | null
  curr_iss_amt: number | null
  dilution_pct: number | null
  redeem_status: string
  risk_level: 'high' | 'medium' | 'low'
  risk_note: string
}

export interface AdjustWatch {
  bond_id: string
  bond_nm: string
  stock_nm?: string
  price: number | null
  premium_rt: number | null
  sprice: number | null
  convert_price: number | null
  stage: string
  adjust_status: string
}

export interface CalendarNote {
  bond_id: string
  bond_nm: string
  price: number | null
  premium_rt: number | null
  last_trade_dt: string
  last_convert_dt: string
  maturity_dt: string
  year_left: number | null
  note: string
}

export interface HotThemeItem {
  id?: number
  rank_no: number
  theme_code: string
  theme_name: string
  change_pct: number
  turnover_yi: number
  up_count: number
  down_count: number
  lead_stock_nm: string
  lead_stock_pct: number
  summary: string
  source_url: string
  matched_bonds: Array<{
    bond_id: string
    bond_nm: string
    stock_id?: string
    stock_nm?: string
    price: number | null
    increase_rt: number | null
    sincrease_rt: number | null
    premium_rt: number | null
    double_low: number | null
    turnover_rt: number | null
    curr_iss_amt: number | null
    redeem_status: string
    fit_score: number
  }>
}

export interface RallyNewsItem {
  id?: number
  bond_id: string
  bond_nm: string
  stock_id?: string
  stock_nm?: string
  stock_pct: number | null
  bond_pct: number | null
  price: number | null
  premium_rt: number | null
  source_category: '1_intraday' | '2_sector' | '3_old_clue' | '4_unverified'
  source_name: string
  title: string
  summary: string
  url: string
  published_at: string
}

export interface MarketNewsItem {
  id: string
  source: string
  title: string
  summary: string
  published_at: string
  url: string
  tags: string[]
  is_cb_related: boolean
}

const LOCAL_WATCH_KEY = 'cb_radar_local_watchlist_v1'
const staticCache = new Map<string, any>()

function readLocalWatch(): Record<string, any> {
  try {
    return JSON.parse(localStorage.getItem(LOCAL_WATCH_KEY) || '{}')
  } catch {
    return {}
  }
}

function writeLocalWatch(map: Record<string, any>) {
  try {
    localStorage.setItem(LOCAL_WATCH_KEY, JSON.stringify(map))
  } catch {
    // ignore storage quota errors
  }
}

function compareVal(val: number | null | undefined, op: string, target: number | null | undefined): boolean {
  if (val === null || val === undefined || target === null || target === undefined || !op) return false
  if (op === '<=') return val <= target
  if (op === '<') return val < target
  if (op === '>=') return val >= target
  if (op === '>') return val > target
  return false
}

function mergeLocalWatchlist(baseWatchlist: any, allBonds: BondRow[]) {
  const localMap = readLocalWatch()
  const localKeys = Object.keys(localMap)
  if (localKeys.length === 0) return baseWatchlist

  const bondMap = new Map<string, BondRow>()
  for (const b of allBonds || []) bondMap.set(b.bond_id, b)

  const combined = new Map<string, any>()
  for (const group of ['triggered', 'watching', 'missing']) {
    for (const item of baseWatchlist?.[group] || []) {
      combined.set(item.bond_id, item)
    }
  }

  for (const code of localKeys) {
    const entry = localMap[code]
    if (entry?.__deleted) {
      combined.delete(code)
      continue
    }
    const b = bondMap.get(code) || null
    const hit_reasons: string[] = []
    if (b) {
      if (compareVal(b.price, entry.price_op, entry.price_target)) {
        hit_reasons.push(`现价 ${Number(b.price).toFixed(3)} ${entry.price_op} ${entry.price_target}`)
      }
      if (compareVal(b.premium_rt, entry.premium_op, entry.premium_target)) {
        hit_reasons.push(`溢价率 ${Number(b.premium_rt).toFixed(2)}% ${entry.premium_op} ${entry.premium_target}%`)
      }
      if (compareVal(b.increase_rt, entry.change_op, entry.change_target)) {
        hit_reasons.push(`日涨跌幅 ${Number(b.increase_rt).toFixed(2)}% ${entry.change_op} ${entry.change_target}%`)
      }
    }
    const distance_pct =
      b?.price && entry.price_target ? Number((((b.price - entry.price_target) / entry.price_target) * 100).toFixed(2)) : null
    const cautions: string[] = []
    if (b?.premium_rt !== null && b?.premium_rt !== undefined && b.premium_rt >= 45) {
      cautions.push(`高溢价(${b.premium_rt.toFixed(1)}%)，到价须核实溢价压缩空间`)
    }
    combined.set(code, {
      ...entry,
      local_only: true,
      status: !b ? 'missing' : hit_reasons.length > 0 ? 'triggered' : 'watching',
      hit_reasons,
      cautions,
      distance_pct,
      bond: b,
    })
  }

  const triggered: any[] = []
  const watching: any[] = []
  const missing: any[] = []
  for (const item of combined.values()) {
    if (item.status === 'triggered') triggered.push(item)
    else if (item.status === 'missing') missing.push(item)
    else watching.push(item)
  }
  watching.sort((a, b) => (a.distance_pct ?? 9999) - (b.distance_pct ?? 9999))
  return {
    triggered,
    watching,
    missing,
    counts: { triggered: triggered.length, watching: watching.length, missing: missing.length },
  }
}

async function fetchStaticJson(path: string, bustCache = false) {
  const key = path
  if (!bustCache && staticCache.has(key)) return staticCache.get(key)
  // 永远附带时间戳并禁用浏览器/CDN缓存，避免 GitHub Pages 10分钟缓存导致看到旧快照
  const sep = path.includes('?') ? '&' : '?'
  const url = `${path}${sep}t=${Date.now()}`
  const res = await fetch(url, { cache: 'no-store' })
  if (!res.ok) return null
  const data = await res.json()
  staticCache.set(key, data)
  return data
}

async function loadStaticSnapshot(snapshotId?: number) {
  let file = './data/latest.json'
  if (snapshotId) {
    const hist = await fetchStaticJson('./data/history.json')
    const found = (hist?.snapshots || []).find((s: SnapshotInfo) => s.id === snapshotId)
    if (found?.file) {
      file = `./data/${found.file}`
    }
  }
  const data = await fetchStaticJson(file)
  if (!data) {
    return {
      has_data: false,
      snapshot: null,
      temperature: null,
      watchlist: { triggered: [], watching: [], missing: [], counts: { triggered: 0, watching: 0, missing: 0 } },
      clauses: { kill_premium_alerts: [], adjust_watches: [], calendar_notes: [] },
      hot_themes: [],
      rally_news: [],
      groups: {},
      all_bonds: [],
      pipeline_running: false,
    }
  }
  return {
    ...data,
    watchlist: mergeLocalWatchlist(data.watchlist, data.all_bonds || []),
    pipeline_running: false,
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  clearStaticCache: () => staticCache.clear(),

  health: async () => {
    if (IS_STATIC_MODE) {
      return { status: 'static', pipeline_running: false, next_run_time: '交易日 15:20 (GitHub Actions)' }
    }
    return request<{ status: string; pipeline_running: boolean; next_run_time: string | null }>('/api/health')
  },

  snapshots: async () => {
    if (IS_STATIC_MODE) {
      const hist = await fetchStaticJson('./data/history.json', true)
      return { snapshots: hist?.snapshots || [] }
    }
    return request<{ snapshots: SnapshotInfo[] }>('/api/snapshots')
  },

  runCollect: async (sync = false, notify = false) => {
    if (IS_STATIC_MODE) {
      staticCache.clear()
      return {
        ok: true,
        message: '静态云端版已刷新缓存。如需立刻拉取最新盘中数据，请前往 GitHub Actions 点击 Run workflow。',
      }
    }
    return request<{ ok: boolean; message?: string; snapshot_id?: number }>(
      `/api/collect/run?sync=${sync}&notify=${notify}`,
      { method: 'POST' }
    )
  },

  dashboard: async (snapshotId?: number) => {
    if (IS_STATIC_MODE) {
      return loadStaticSnapshot(snapshotId)
    }
    return request<any>(snapshotId ? `/api/dashboard?snapshot_id=${snapshotId}` : '/api/dashboard')
  },

  screener: async (params: { snapshotId?: number; q?: string; maxPrice?: string; maxPrem?: string; minTurn?: string }) => {
    if (IS_STATIC_MODE) {
      const snap = await loadStaticSnapshot(params.snapshotId)
      if (!snap.has_data) return { has_data: false, snapshot: null, groups: {}, all_bonds: [] }
      let filtered: BondRow[] = snap.all_bonds || []
      const kw = (params.q || '').trim().toLowerCase()
      if (kw) {
        filtered = filtered.filter(
          (b) =>
            (b.bond_id || '').toLowerCase().includes(kw) ||
            (b.bond_nm || '').toLowerCase().includes(kw) ||
            (b.stock_nm || '').toLowerCase().includes(kw) ||
            (b.industry || '').toLowerCase().includes(kw) ||
            (b.concepts || '').toLowerCase().includes(kw)
        )
      }
      if (params.maxPrice) {
        const mp = Number(params.maxPrice)
        filtered = filtered.filter((b) => b.price !== null && b.price <= mp)
      }
      if (params.maxPrem) {
        const mq = Number(params.maxPrem)
        filtered = filtered.filter((b) => b.premium_rt !== null && b.premium_rt <= mq)
      }
      if (params.minTurn) {
        const mt = Number(params.minTurn)
        filtered = filtered.filter((b) => b.turnover_rt !== null && b.turnover_rt >= mt)
      }
      return {
        has_data: true,
        snapshot: snap.snapshot,
        groups: snap.groups || {},
        all_bonds: filtered.slice(0, 200),
      }
    }
    const sp = new URLSearchParams()
    if (params.snapshotId) sp.set('snapshot_id', String(params.snapshotId))
    if (params.q) sp.set('q', params.q)
    if (params.maxPrice) sp.set('max_price', params.maxPrice)
    if (params.maxPrem) sp.set('max_premium', params.maxPrem)
    if (params.minTurn) sp.set('min_turnover', params.minTurn)
    return request<any>(`/api/screener?${sp.toString()}`)
  },

  upsertWatch: async (payload: any) => {
    if (IS_STATIC_MODE) {
      const map = readLocalWatch()
      map[payload.bond_id] = { ...payload, enabled: 1 }
      writeLocalWatch(map)
      return { ok: true }
    }
    return request<{ ok: boolean }>('/api/watchlist', { method: 'POST', body: JSON.stringify(payload) })
  },

  deleteWatch: async (bondId: string) => {
    if (IS_STATIC_MODE) {
      const map = readLocalWatch()
      map[bondId] = { __deleted: true }
      writeLocalWatch(map)
      return { ok: true }
    }
    return request<{ ok: boolean }>(`/api/watchlist/${bondId}`, { method: 'DELETE' })
  },

  importWatchMarkdown: async (markdown: string, overwriteExisting = true) => {
    if (IS_STATIC_MODE) {
      // 浏览器端轻量解析 Markdown 表格并写入本地试算缓存
      const map = overwriteExisting ? {} : readLocalWatch()
      let count = 0
      for (const rawLine of markdown.split('\n')) {
        const line = rawLine.trim()
        if (!line.startsWith('|') || line.startsWith('|---') || line.startsWith('| ---')) continue
        const cols = line.replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
        if (cols.length < 3) continue
        const isCol1Code = /^\d{6}$/.test(cols[1])
        const isCol0Code = /^\d{6}$/.test(cols[0])
        if (!isCol1Code && !isCol0Code) continue
        const code = isCol1Code ? cols[1] : cols[0]
        const name = code === '111024' ? '澳弘转债' : (isCol1Code ? cols[0] : cols[1]).replace(/（.*?）|\(.*?\)/g, '').trim()
        const desc = cols.slice(2).join(' | ').replace(/\*\*/g, '')
        const pm = desc.match(/B\s*(<=|≤|<)\s*(\d+(?:\.\d+)?)/i)
        const qm = desc.match(/(?:q|溢价率)\s*(<=|≤|<)\s*(-?\d+(?:\.\d+)?)\s*%?/i)
        const cm = desc.match(/(?:涨跌幅|跌幅)\s*(?:严格)?\s*(<=|≤|<)\s*(-?\d+(?:\.\d+)?)\s*%/)
        if (!map[code] || overwriteExisting) {
          map[code] = {
            bond_id: code,
            bond_nm: name || code,
            price_op: pm ? (pm[1] === '<' ? '<' : '<=') : '',
            price_target: pm ? Number(pm[2]) : null,
            premium_op: qm ? (qm[1] === '<' ? '<' : '<=') : '',
            premium_target: qm ? Number(qm[2]) : null,
            change_op: cm ? (cm[1] === '<' ? '<' : '<=') : '',
            change_target: cm ? Number(cm[2]) : null,
            watch_type: pm ? 'price' : qm ? 'premium' : 'theme',
            tags: '',
            notes: desc.slice(0, 300),
            enabled: 1,
          }
          count++
        }
      }
      if (count === 0) throw new Error('未解析到包含 6 位债券代码的 Markdown 表格行')
      writeLocalWatch(map)
      return { ok: true, imported: count }
    }
    return request<{ ok: boolean; imported: number }>('/api/watchlist/import-markdown', {
      method: 'POST',
      body: JSON.stringify({ markdown, overwrite_existing: overwriteExisting }),
    })
  },

  getSettings: async () => {
    if (IS_STATIC_MODE) {
      return { settings: {}, next_run_time: '交易日 15:20 (北京时间 · GitHub Actions)' }
    }
    return request<{ settings: Record<string, any>; next_run_time: string | null }>('/api/settings')
  },

  updateSettings: (settings: Record<string, any>) =>
    request<{ ok: boolean; settings: Record<string, any>; next_run_time: string | null }>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify({ settings }),
    }),

  testNotify: (channel = 'all') =>
    request<any>('/api/settings/test-notify', { method: 'POST', body: JSON.stringify({ channel }) }),

  logs: async () => {
    if (IS_STATIC_MODE) return { logs: [] }
    return request<{ logs: any[] }>('/api/logs')
  },
}

export function fmtNum(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return `${Number(v).toFixed(digits)}${suffix}`
}

export function fmtPct(v: number | null | undefined, digits = 2, withSign = false): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const n = Number(v)
  const sign = withSign && n > 0 ? '+' : ''
  return `${sign}${n.toFixed(digits)}%`
}

export function pctColor(v: number | null | undefined): string {
  if (v === null || v === undefined) return 'text-slate-600'
  if (v > 0) return 'text-rise'
  if (v < 0) return 'text-fall'
  return 'text-slate-600'
}
