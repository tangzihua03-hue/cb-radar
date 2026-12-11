import { BondRow } from '../api/client'

export interface HoldingItem {
  bond_id: string
  bond_nm: string
  cost_price: number | null // 持仓成本价（元/张）
  quantity: number | null // 持仓数量（张）
  take_profit: number | null // 止盈观察价
  stop_loss: number | null // 防守/止损观察价
  notes: string
  updated_at: string
}

const HOLDINGS_STORAGE_KEY = 'cb_radar_personal_holdings_v1'

export function loadHoldings(): HoldingItem[] {
  try {
    const raw = localStorage.getItem(HOLDINGS_STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function saveHoldings(items: HoldingItem[]): void {
  try {
    localStorage.setItem(HOLDINGS_STORAGE_KEY, JSON.stringify(items))
  } catch {
    // ignore storage quota errors
  }
}

export function upsertHolding(item: HoldingItem): HoldingItem[] {
  const list = loadHoldings()
  const idx = list.findIndex((x) => x.bond_id === item.bond_id)
  const clean: HoldingItem = {
    ...item,
    bond_id: item.bond_id.trim(),
    bond_nm: item.bond_id.trim() === '111024' ? '澳弘转债' : item.bond_nm.trim(),
    updated_at: new Date().toISOString().slice(0, 19),
  }
  if (idx >= 0) {
    list[idx] = clean
  } else {
    list.push(clean)
  }
  saveHoldings(list)
  return list
}

export function removeHolding(bondId: string): HoldingItem[] {
  const next = loadHoldings().filter((x) => x.bond_id !== bondId)
  saveHoldings(next)
  return next
}

function toNum(v: string | undefined): number | null {
  if (!v) return null
  const clean = v.replace(/[元张手,%￥$]/g, '').trim()
  if (!clean) return null
  const n = Number(clean)
  return Number.isFinite(n) ? n : null
}

/**
 * 智能多格式持仓导入解析器，支持：
 * 1. JSON 备份数组
 * 2. CSV / Excel 制表符（Tab）复制文本（自动跳过表头）
 * 3. Markdown 表格
 * 4. 极简行文本：如「111004 126.5 50」、「明新转债 126.5 50 140 118 备注」、「111024」
 * 自动与集思录 allBonds 匹配补全代码/简称。
 */
export function parseHoldingsText(text: string, allBonds: BondRow[]): HoldingItem[] {
  const trimmed = text.trim()
  if (!trimmed) return []

  const byId = new Map<string, BondRow>()
  const byName = new Map<string, BondRow>()
  for (const b of allBonds || []) {
    byId.set(b.bond_id, b)
    if (b.bond_nm) {
      byName.set(b.bond_nm.replace(/\s+/g, ''), b)
      // 兼容简写，如「明新」匹配「明新转债」
      const shortNm = b.bond_nm.replace(/转债$|转\d+$/, '')
      if (shortNm.length >= 2 && !byName.has(shortNm)) {
        byName.set(shortNm, b)
      }
    }
  }

  // 1. 尝试 JSON 格式
  if (trimmed.startsWith('[') || trimmed.startsWith('{')) {
    try {
      const obj = JSON.parse(trimmed)
      const arr = Array.isArray(obj) ? obj : obj.holdings || obj.items || []
      if (Array.isArray(arr) && arr.length > 0) {
        return arr
          .filter((x) => x && (x.bond_id || x.bond_nm))
          .map((x) => {
            const matched = (x.bond_id && byId.get(String(x.bond_id))) || (x.bond_nm && byName.get(String(x.bond_nm)))
            return {
              bond_id: String(x.bond_id || matched?.bond_id || '').trim(),
              bond_nm: String(x.bond_nm || matched?.bond_nm || x.bond_id || '').trim(),
              cost_price: x.cost_price !== undefined && x.cost_price !== null ? Number(x.cost_price) : null,
              quantity: x.quantity !== undefined && x.quantity !== null ? Number(x.quantity) : null,
              take_profit: x.take_profit !== undefined && x.take_profit !== null ? Number(x.take_profit) : null,
              stop_loss: x.stop_loss !== undefined && x.stop_loss !== null ? Number(x.stop_loss) : null,
              notes: String(x.notes || ''),
              updated_at: new Date().toISOString().slice(0, 19),
            }
          })
          .filter((x) => x.bond_id)
      }
    } catch {
      // fall through to line-by-line parser
    }
  }

  const parsedMap = new Map<string, HoldingItem>()
  const nowStr = new Date().toISOString().slice(0, 19)

  for (const rawLine of trimmed.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || /^\|[\s\-|]+\|$/.test(line)) continue

    // 拆列：支持 Markdown |、Tab、中英文逗号、空格
    let cols: string[] = []
    if (line.includes('|')) {
      cols = line.replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
    } else if (line.includes('\t')) {
      cols = line.split('\t').map((c) => c.trim())
    } else if (line.includes(',') || line.includes('，')) {
      cols = line.split(/[,，]/).map((c) => c.trim())
    } else {
      cols = line.split(/\s+/).map((c) => c.trim())
    }

    cols = cols.filter((c) => c !== '')
    if (cols.length === 0) continue

    // 跳过表头行
    if (/代码|证券|名称|转债|成本|持仓/.test(cols[0]) && !/\d{6}/.test(line)) {
      continue
    }

    // 定位 6 位债券代码或债券简称
    let bondId = ''
    let bondNm = ''
    const restTokens: string[] = []

    for (const tok of cols) {
      const cleanTok = tok.replace(/^(sh|sz)/i, '').trim()
      if (!bondId && /^\d{6}$/.test(cleanTok)) {
        bondId = cleanTok
        continue
      }
      if (!bondNm && /[\u4e00-\u9fa5]/.test(tok)) {
        const hit = byName.get(tok.replace(/\s+/g, ''))
        if (hit) {
          bondNm = hit.bond_nm
          if (!bondId) bondId = hit.bond_id
          continue
        }
        if (restTokens.length === 0 && tok.length <= 10) {
          bondNm = tok
          continue
        }
      }
      restTokens.push(tok)
    }

    if (!bondId && bondNm) {
      const hit = byName.get(bondNm.replace(/\s+/g, ''))
      if (hit) {
        bondId = hit.bond_id
        bondNm = hit.bond_nm
      }
    }

    if (!bondId) continue
    const matched = byId.get(bondId)
    if (!bondNm) bondNm = matched?.bond_nm || bondId
    if (bondId === '111024') bondNm = '澳弘转债'

    // 从剩余列依次提取数字：成本价、数量(张)、止盈价、防守价，以及非数字备注
    const nums: number[] = []
    const noteParts: string[] = []
    for (const tok of restTokens) {
      const n = toNum(tok)
      if (n !== null && !/[\u4e00-\u9fa5]{2,}/.test(tok)) {
        nums.push(n)
      } else {
        noteParts.push(tok)
      }
    }

    const cost_price = nums[0] ?? null
    const quantity = nums[1] ?? null
    const take_profit = nums[2] ?? null
    const stop_loss = nums[3] ?? null

    parsedMap.set(bondId, {
      bond_id: bondId,
      bond_nm: bondNm,
      cost_price,
      quantity,
      take_profit,
      stop_loss,
      notes: noteParts.join(' '),
      updated_at: nowStr,
    })
  }

  return Array.from(parsedMap.values())
}

export function exportHoldingsCsv(items: HoldingItem[]): string {
  const header = '转债代码,转债名称,成本价,持仓张数,止盈观察价,防守价,备注'
  const rows = items.map((x) =>
    [
      x.bond_id,
      x.bond_nm,
      x.cost_price ?? '',
      x.quantity ?? '',
      x.take_profit ?? '',
      x.stop_loss ?? '',
      (x.notes || '').replace(/,/g, '，'),
    ].join(',')
  )
  return [header, ...rows].join('\n')
}
