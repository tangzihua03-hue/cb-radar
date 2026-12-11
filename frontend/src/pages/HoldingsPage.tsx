import React, { useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  Briefcase,
  Download,
  Edit2,
  ExternalLink,
  Flame,
  Lock,
  Plus,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import {
  BondRow,
  CalendarNote,
  fmtNum,
  fmtPct,
  KillPremiumAlert,
  pctColor,
  RallyNewsItem,
} from '../api/client'
import {
  exportHoldingsCsv,
  HoldingItem,
  parseHoldingsText,
  removeHolding,
  saveHoldings,
  upsertHolding,
} from '../utils/holdingsStore'

interface Props {
  holdings: HoldingItem[]
  onHoldingsChange: (next: HoldingItem[]) => void
  allBonds: BondRow[]
  clauses?: {
    kill_premium_alerts?: KillPremiumAlert[]
    calendar_notes?: CalendarNote[]
  }
  rallyNews?: RallyNewsItem[]
}

const SAMPLE_IMPORT = `111004 124.5 50 140 118 波段底仓
圣泉转债 131.2 30 150 122 PCB方向
111024 120.8 40`

export const HoldingsPage: React.FC<Props> = ({
  holdings,
  onHoldingsChange,
  allBonds,
  clauses,
  rallyNews = [],
}) => {
  const [importOpen, setImportOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [editing, setEditing] = useState<HoldingItem | null>(null)

  const bondMap = useMemo(() => {
    const m = new Map<string, BondRow>()
    for (const b of allBonds || []) m.set(b.bond_id, b)
    return m
  }, [allBonds])

  const clauseMap = useMemo(() => {
    const m = new Map<string, KillPremiumAlert>()
    for (const c of clauses?.kill_premium_alerts || []) m.set(c.bond_id, c)
    return m
  }, [clauses])

  const calendarMap = useMemo(() => {
    const m = new Map<string, CalendarNote>()
    for (const c of clauses?.calendar_notes || []) m.set(c.bond_id, c)
    return m
  }, [clauses])

  const rallyMap = useMemo(() => {
    const m = new Map<string, RallyNewsItem>()
    for (const r of rallyNews || []) m.set(r.bond_id, r)
    return m
  }, [rallyNews])

  const enriched = useMemo(() => {
    return holdings.map((h) => {
      const bond = bondMap.get(h.bond_id) || null
      const clause = clauseMap.get(h.bond_id) || null
      const cal = calendarMap.get(h.bond_id) || null
      const rally = rallyMap.get(h.bond_id) || null

      const price = bond?.price ?? null
      const qty = h.quantity ?? null
      const cost = h.cost_price ?? null

      const marketValue = price !== null && qty !== null ? price * qty : null
      const costValue = cost !== null && qty !== null ? cost * qty : null
      const pnl = marketValue !== null && costValue !== null ? marketValue - costValue : null
      const pnlPct =
        price !== null && cost !== null && cost > 0 ? ((price - cost) / cost) * 100 : null

      // 当日预估盈亏 = 市值 - 市值 / (1 + 涨跌幅)
      let todayPnl: number | null = null
      if (marketValue !== null && bond?.increase_rt !== null && bond?.increase_rt !== undefined) {
        const prev = marketValue / (1 + bond.increase_rt / 100)
        todayPnl = marketValue - prev
      }

      const tpHit = price !== null && h.take_profit !== null && price >= h.take_profit
      const slHit = price !== null && h.stop_loss !== null && price <= h.stop_loss
      const hasRisk = Boolean(
        (clause && clause.risk_level === 'high') ||
          slHit ||
          (cal && (cal.last_trade_dt || (cal.year_left !== null && cal.year_left <= 0.3)))
      )

      return {
        ...h,
        bond,
        clause,
        cal,
        rally,
        marketValue,
        costValue,
        pnl,
        pnlPct,
        todayPnl,
        tpHit,
        slHit,
        hasRisk,
      }
    })
  }, [holdings, bondMap, clauseMap, calendarMap, rallyMap])

  const summary = useMemo(() => {
    let totalMv = 0
    let totalCost = 0
    let totalTodayPnl = 0
    let hasMvCount = 0
    let hasCostCount = 0
    let riskCount = 0
    let premSum = 0
    let premCnt = 0

    for (const item of enriched) {
      if (item.marketValue !== null) {
        totalMv += item.marketValue
        hasMvCount++
      }
      if (item.costValue !== null && item.marketValue !== null) {
        totalCost += item.costValue
        hasCostCount++
      }
      if (item.todayPnl !== null) {
        totalTodayPnl += item.todayPnl
      }
      if (item.hasRisk) riskCount++
      if (item.bond?.premium_rt !== null && item.bond?.premium_rt !== undefined) {
        premSum += item.bond.premium_rt
        premCnt++
      }
    }

    const totalPnl = hasCostCount > 0 ? totalMv - totalCost : null
    const totalPnlPct = totalPnl !== null && totalCost > 0 ? (totalPnl / totalCost) * 100 : null

    return {
      totalMv: hasMvCount > 0 ? totalMv : null,
      totalCost: hasCostCount > 0 ? totalCost : null,
      totalPnl,
      totalPnlPct,
      totalTodayPnl: hasMvCount > 0 ? totalTodayPnl : null,
      riskCount,
      avgPrem: premCnt > 0 ? premSum / premCnt : null,
    }
  }, [enriched])

  const handleDelete = (bondId: string, name: string) => {
    if (!confirm(`确定从持仓中移除「${name} (${bondId})」吗？`)) return
    onHoldingsChange(removeHolding(bondId))
  }

  const handleExport = () => {
    const csv = '\uFEFF' + exportHoldingsCsv(holdings)
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `cb-radar-holdings-${new Date().toISOString().slice(0, 10)}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-5">
      {/* 顶部标题与操作栏 */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Briefcase className="h-5 w-5 text-brand" />
              <h2 className="text-base font-semibold text-ink">我的持仓关注 ({holdings.length})</h2>
            </div>
            <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
              <Lock className="h-3.5 w-3.5 text-fall" />
              持仓数据仅保存在你当前设备浏览器本地，绝不上传至公开仓库；支持随时导入/导出备份。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {holdings.length > 0 && (
              <button
                onClick={handleExport}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Download className="h-3.5 w-3.5" />
                导出 CSV
              </button>
            )}
            <button
              onClick={() => setImportOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-medium text-brand hover:bg-blue-100"
            >
              <Upload className="h-3.5 w-3.5" />
              批量导入持仓
            </button>
            <button
              onClick={() => {
                setEditing(null)
                setEditOpen(true)
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-xs font-medium text-white hover:bg-blue-900"
            >
              <Plus className="h-3.5 w-3.5" />
              新增持仓
            </button>
          </div>
        </div>
      </div>

      {/* 持仓总览 KPI */}
      {holdings.length > 0 && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs text-slate-500">持仓总市值 (元)</div>
            <div className="mt-1 text-lg font-bold text-ink tabular-nums">
              {summary.totalMv !== null ? summary.totalMv.toLocaleString('zh-CN', { maximumFractionDigits: 0 }) : '—'}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-400">
              共 {holdings.length} 只 · 均溢价 {fmtPct(summary.avgPrem)}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs text-slate-500">累计浮动盈亏</div>
            <div className={`mt-1 text-lg font-bold tabular-nums ${pctColor(summary.totalPnl)}`}>
              {summary.totalPnl !== null
                ? `${summary.totalPnl >= 0 ? '+' : ''}${summary.totalPnl.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`
                : '—'}
            </div>
            <div className={`mt-0.5 text-[11px] tabular-nums ${pctColor(summary.totalPnlPct)}`}>
              {summary.totalPnlPct !== null ? `收益率 ${fmtPct(summary.totalPnlPct, 2, true)}` : '填写成本价与张数后自动核算'}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs text-slate-500">当日估算盈亏</div>
            <div className={`mt-1 text-lg font-bold tabular-nums ${pctColor(summary.totalTodayPnl)}`}>
              {summary.totalTodayPnl !== null
                ? `${summary.totalTodayPnl >= 0 ? '+' : ''}${summary.totalTodayPnl.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`
                : '—'}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-400">按集思录最新涨跌幅估算</div>
          </div>

          <div
            className={`rounded-xl border p-4 shadow-sm ${
              summary.riskCount > 0 ? 'border-red-200 bg-red-50/40' : 'border-slate-200 bg-white'
            }`}
          >
            <div className="text-xs text-slate-500">持仓风控雷达</div>
            <div className={`mt-1 text-lg font-bold tabular-nums ${summary.riskCount > 0 ? 'text-rise' : 'text-fall'}`}>
              {summary.riskCount > 0 ? `${summary.riskCount} 项预警` : '全部正常'}
            </div>
            <div className="mt-0.5 text-[11px] text-slate-500">自动扫描强赎杀溢价 / 临期 / 防守价</div>
          </div>
        </div>
      )}

      {/* 空状态引导 */}
      {holdings.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-brand">
            <Briefcase className="h-6 w-6" />
          </div>
          <h3 className="text-base font-semibold text-ink">还没有导入持仓可转债</h3>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-slate-500">
            你可以直接从券商/Excel 复制持仓粘贴进来，或上传 CSV 文件，甚至只输入代码和简称。
            系统会自动联动集思录行情计算盈亏，并实时盯着你持仓里的强赎杀溢价、A 股热点和大涨归因。
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            <button
              onClick={() => setImportOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900"
            >
              <Upload className="h-4 w-4" />
              批量导入我的持仓
            </button>
            <button
              onClick={() => {
                setEditing(null)
                setEditOpen(true)
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-4 w-4" />
              手动添加一只
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {enriched.map((item) => {
            const concepts = (item.bond?.concepts || '').split(',').filter(Boolean)
            return (
              <article
                key={item.bond_id}
                className={`rounded-xl border p-4 shadow-sm transition ${
                  item.hasRisk
                    ? 'border-red-200 bg-red-50/30'
                    : item.tpHit
                      ? 'border-emerald-200 bg-emerald-50/30'
                      : 'border-slate-200 bg-white'
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  {/* 左侧基础信息与标签 */}
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-bold text-ink">{item.bond_nm}</span>
                      <span className="font-mono text-xs text-slate-500">
                        {item.bond_id} {item.bond?.stock_nm ? `· ${item.bond.stock_nm}` : ''}
                      </span>

                      {item.clause?.risk_level === 'high' && (
                        <span className="inline-flex items-center gap-1 rounded bg-rise px-2 py-0.5 text-[11px] font-semibold text-white">
                          <AlertTriangle className="h-3 w-3" /> 高危杀溢价
                        </span>
                      )}
                      {item.clause && item.clause.risk_level !== 'high' && (
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                          强赎观察
                        </span>
                      )}
                      {item.tpHit && (
                        <span className="rounded bg-emerald-600 px-2 py-0.5 text-[11px] font-semibold text-white">
                          ✓ 触及止盈观察价 {item.take_profit}
                        </span>
                      )}
                      {item.slHit && (
                        <span className="rounded bg-rise px-2 py-0.5 text-[11px] font-semibold text-white">
                          ⚠ 跌破防守价 {item.stop_loss}
                        </span>
                      )}
                      {concepts.slice(0, 2).map((c) => (
                        <span
                          key={c}
                          className="inline-flex items-center gap-0.5 rounded bg-red-50 px-2 py-0.5 text-[11px] font-medium text-rise"
                        >
                          <Flame className="h-3 w-3" /> {c}
                        </span>
                      ))}
                    </div>

                    {/* 持仓参数行 */}
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600 tabular-nums">
                      <span>成本价：{item.cost_price !== null ? fmtNum(item.cost_price, 3) : '未填'}</span>
                      <span>数量：{item.quantity !== null ? `${item.quantity} 张` : '未填'}</span>
                      {item.marketValue !== null && (
                        <span>市值：¥{item.marketValue.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}</span>
                      )}
                      {item.take_profit !== null && <span>止盈价：{item.take_profit}</span>}
                      {item.stop_loss !== null && <span>防守价：{item.stop_loss}</span>}
                    </div>

                    {item.notes && <p className="text-xs text-slate-600">备注：{item.notes}</p>}

                    {/* 条款风险 / 日历备忘 */}
                    {item.clause && (
                      <div className="rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
                        <strong>条款提示：</strong>
                        {item.clause.risk_note}
                      </div>
                    )}
                    {item.cal && (item.cal.last_trade_dt || item.cal.last_convert_dt) && (
                      <div className="text-[11px] text-slate-500">
                        📅 日历备忘：最后交易日 {item.cal.last_trade_dt || '—'} · 最后转股日 {item.cal.last_convert_dt || '—'} · 到期日 {item.cal.maturity_dt || '—'}
                      </div>
                    )}

                    {/* 正股大涨归因联动 */}
                    {item.rally && (
                      <div className="rounded-lg border border-red-100 bg-red-50/50 px-3 py-2 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-rise">
                            今日正股大涨 {fmtPct(item.rally.stock_pct, 2, true)} · {item.rally.source_name}
                          </span>
                          {item.rally.url && (
                            <a
                              href={item.rally.url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-0.5 text-[11px] font-medium text-brand hover:underline"
                            >
                              原文 <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                        <p className="mt-0.5 text-slate-700">{item.rally.title}</p>
                      </div>
                    )}
                  </div>

                  {/* 右侧行情与盈亏 */}
                  <div className="flex items-start gap-3">
                    {item.bond ? (
                      <div className="text-right tabular-nums">
                        <div className="text-base font-bold text-ink">
                          {fmtNum(item.bond.price, 3)}{' '}
                          <span className={`text-xs font-semibold ${pctColor(item.bond.increase_rt)}`}>
                            {fmtPct(item.bond.increase_rt, 2, true)}
                          </span>
                        </div>
                        <div className="mt-0.5 text-xs text-slate-500">
                          溢价 {fmtPct(item.bond.premium_rt)} · 正股{' '}
                          <span className={pctColor(item.bond.sincrease_rt)}>
                            {fmtPct(item.bond.sincrease_rt, 2, true)}
                          </span>
                        </div>
                        {item.pnl !== null && (
                          <div className={`mt-1 text-xs font-bold ${pctColor(item.pnl)}`}>
                            浮盈 {item.pnl >= 0 ? '+' : ''}
                            {item.pnl.toFixed(0)} 元 ({fmtPct(item.pnlPct, 2, true)})
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="rounded bg-amber-50 px-2 py-1 text-xs text-amber-700">
                        未在当前集思录存续表检出
                      </span>
                    )}

                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => {
                          setEditing(item)
                          setEditOpen(true)
                        }}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand"
                        title="编辑持仓"
                      >
                        <Edit2 className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(item.bond_id, item.bond_nm)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-rise"
                        title="删除持仓"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}

      {/* 批量导入弹窗 */}
      <HoldingsImportModal
        open={importOpen}
        allBonds={allBonds}
        existing={holdings}
        onClose={() => setImportOpen(false)}
        onImport={(next) => {
          saveHoldings(next)
          onHoldingsChange(next)
        }}
      />

      {/* 单只编辑弹窗 */}
      <HoldingEditModal
        open={editOpen}
        initial={editing}
        allBonds={allBonds}
        onClose={() => setEditOpen(false)}
        onSave={(item) => onHoldingsChange(upsertHolding(item))}
      />
    </div>
  )
}

const HoldingsImportModal: React.FC<{
  open: boolean
  allBonds: BondRow[]
  existing: HoldingItem[]
  onClose: () => void
  onImport: (next: HoldingItem[]) => void
}> = ({ open, allBonds, existing, onClose, onImport }) => {
  const [rawText, setRawText] = useState('')
  const [replaceAll, setReplaceAll] = useState(false)
  const fileRef = useRef<HTMLInputElement | null>(null)

  const preview = useMemo(() => parseHoldingsText(rawText, allBonds), [rawText, allBonds])

  if (!open) return null

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => setRawText(String(reader.result || ''))
    reader.readAsText(file, 'utf-8')
    e.target.value = ''
  }

  const handleConfirm = () => {
    if (preview.length === 0) return
    if (replaceAll) {
      onImport(preview)
    } else {
      const map = new Map<string, HoldingItem>()
      for (const item of existing) map.set(item.bond_id, item)
      for (const item of preview) map.set(item.bond_id, item)
      onImport(Array.from(map.values()))
    }
    setRawText('')
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-2xl rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Upload className="h-5 w-5 text-brand" />
            <h3 className="text-base font-semibold text-ink">批量导入我的持仓</h3>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-3 p-5 text-xs">
          <p className="leading-relaxed text-slate-600">
            支持直接粘贴 <strong>Excel / 券商导出的 CSV / Markdown 表格 / 极简文本</strong>，或选择本地文件导入。
            每行格式自由，例如：<code className="rounded bg-slate-100 px-1 py-0.5">代码(或名称) 成本价 持仓张数 [止盈价] [防守价] [备注]</code>（只填代码或转债简称也能导入）。
          </p>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <input
                ref={fileRef}
                type="file"
                accept=".csv,.txt,.md,.json"
                onChange={handleFileChange}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileRef.current?.click()}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                选择本地 CSV / TXT / JSON 文件
              </button>
              <button
                type="button"
                onClick={() => setRawText(SAMPLE_IMPORT)}
                className="text-brand hover:underline"
              >
                填入示例
              </button>
            </div>
            <label className="flex items-center gap-1.5 text-slate-600">
              <input
                type="checkbox"
                checked={replaceAll}
                onChange={(e) => setReplaceAll(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand"
              />
              清空原有持仓并覆盖
            </label>
          </div>

          <textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            rows={8}
            placeholder={SAMPLE_IMPORT}
            className="w-full rounded-lg border border-slate-300 bg-slate-50 p-3 font-mono text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
          />

          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-slate-700">
            实时识别结果：
            {preview.length > 0 ? (
              <span className="font-semibold text-fall">
                已识别 {preview.length} 只持仓（{preview.slice(0, 6).map((x) => `${x.bond_nm}(${x.bond_id})`).join('、')}
                {preview.length > 6 ? ' 等' : ''}）
              </span>
            ) : (
              <span className="text-slate-400">等待输入包含 6 位转债代码或转债简称的内容...</span>
            )}
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-3">
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            取消
          </button>
          <button
            onClick={handleConfirm}
            disabled={preview.length === 0}
            className="rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-50"
          >
            确认导入 ({preview.length})
          </button>
        </div>
      </div>
    </div>
  )
}

const HoldingEditModal: React.FC<{
  open: boolean
  initial: HoldingItem | null
  allBonds: BondRow[]
  onClose: () => void
  onSave: (item: HoldingItem) => void
}> = ({ open, initial, allBonds, onClose, onSave }) => {
  const [query, setQuery] = useState('')
  const [bondId, setBondId] = useState('')
  const [bondNm, setBondNm] = useState('')
  const [cost, setCost] = useState('')
  const [qty, setQty] = useState('')
  const [tp, setTp] = useState('')
  const [sl, setSl] = useState('')
  const [notes, setNotes] = useState('')

  React.useEffect(() => {
    if (open) {
      setQuery('')
      setBondId(initial?.bond_id || '')
      setBondNm(initial?.bond_nm || '')
      setCost(initial?.cost_price !== null && initial?.cost_price !== undefined ? String(initial.cost_price) : '')
      setQty(initial?.quantity !== null && initial?.quantity !== undefined ? String(initial.quantity) : '')
      setTp(initial?.take_profit !== null && initial?.take_profit !== undefined ? String(initial.take_profit) : '')
      setSl(initial?.stop_loss !== null && initial?.stop_loss !== undefined ? String(initial.stop_loss) : '')
      setNotes(initial?.notes || '')
    }
  }, [open, initial])

  const suggestions = useMemo(() => {
    const kw = query.trim().toLowerCase()
    if (!kw) return []
    return (allBonds || [])
      .filter(
        (b) =>
          b.bond_id.includes(kw) ||
          (b.bond_nm || '').toLowerCase().includes(kw) ||
          (b.stock_nm || '').toLowerCase().includes(kw)
      )
      .slice(0, 6)
  }, [query, allBonds])

  if (!open) return null

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!bondId.trim() || !bondNm.trim()) return
    onSave({
      bond_id: bondId.trim(),
      bond_nm: bondNm.trim(),
      cost_price: cost.trim() ? Number(cost) : null,
      quantity: qty.trim() ? Number(qty) : null,
      take_profit: tp.trim() ? Number(tp) : null,
      stop_loss: sl.trim() ? Number(sl) : null,
      notes: notes.trim(),
      updated_at: new Date().toISOString().slice(0, 19),
    })
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <form onSubmit={handleSubmit} className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h3 className="text-base font-semibold text-ink">
            {initial ? `编辑持仓 · ${initial.bond_nm}` : '新增持仓可转债'}
          </h3>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-3 p-5 text-xs">
          {!initial && (
            <div className="relative">
              <label className="mb-1 block font-medium text-slate-600">快速搜索集思录存续转债（可选）</label>
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="输入代码 / 转债名 / 正股名自动补全..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-brand focus:outline-none"
              />
              {suggestions.length > 0 && (
                <div className="absolute z-10 mt-1 w-full rounded-lg border border-slate-200 bg-white shadow-lg">
                  {suggestions.map((b) => (
                    <button
                      type="button"
                      key={b.bond_id}
                      onClick={() => {
                        setBondId(b.bond_id)
                        setBondNm(b.bond_nm)
                        setQuery('')
                      }}
                      className="flex w-full items-center justify-between px-3 py-2 text-left hover:bg-blue-50"
                    >
                      <span className="font-medium text-ink">
                        {b.bond_nm} <span className="font-mono text-slate-400">{b.bond_id}</span>
                      </span>
                      <span className="tabular-nums text-slate-500">
                        现价 {fmtNum(b.price)} · 溢价 {fmtPct(b.premium_rt)}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-slate-600">转债代码 *</label>
              <input
                value={bondId}
                onChange={(e) => setBondId(e.target.value)}
                required
                placeholder="如 111004"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-slate-600">转债名称 *</label>
              <input
                value={bondNm}
                onChange={(e) => setBondNm(e.target.value)}
                required
                placeholder="如 明新转债"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-slate-600">持仓成本价（元/张）</label>
              <input
                type="number"
                step="0.001"
                value={cost}
                onChange={(e) => setCost(e.target.value)}
                placeholder="如 124.5"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-slate-600">持仓数量（张）</label>
              <input
                type="number"
                step="10"
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                placeholder="如 50（10张=1手）"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block font-medium text-slate-600">止盈观察价（可选）</label>
              <input
                type="number"
                step="0.1"
                value={tp}
                onChange={(e) => setTp(e.target.value)}
                placeholder="如 145"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block font-medium text-slate-600">防守/止损观察价（可选）</label>
              <input
                type="number"
                step="0.1"
                value={sl}
                onChange={(e) => setSl(e.target.value)}
                placeholder="如 118"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-medium text-slate-600">持仓逻辑与退出条件备注</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="记录买入逻辑、预期催化与失效退出条件..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-3">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            取消
          </button>
          <button
            type="submit"
            className="rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900"
          >
            保存持仓
          </button>
        </div>
      </form>
    </div>
  )
}
