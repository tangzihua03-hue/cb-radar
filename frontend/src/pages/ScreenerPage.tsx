import React, { useEffect, useState } from 'react'
import { BookmarkPlus, Search } from 'lucide-react'
import { api, BondRow, fmtNum, fmtPct, pctColor } from '../api/client'
import { BondQuickWatchModal, WatchDraft } from '../components/BondQuickWatchModal'

interface Props {
  snapshotId?: number
  onWatchChanged: () => void
}

type TabKey = 'offensive' | 'defensive' | 'discount' | 'double_low' | 'all'

export const ScreenerPage: React.FC<Props> = ({ snapshotId, onWatchChanged }) => {
  const [tab, setTab] = useState<TabKey>('offensive')
  const [q, setQ] = useState('')
  const [maxPrice, setMaxPrice] = useState('')
  const [maxPrem, setMaxPrem] = useState('')
  const [minTurn, setMinTurn] = useState('')
  const [res, setRes] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [watchDraft, setWatchDraft] = useState<WatchDraft | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const data = await api.screener({ snapshotId, q, maxPrice, maxPrem, minTurn })
      setRes(data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [snapshotId])

  const rows: BondRow[] =
    tab === 'all' ? res?.all_bonds || [] : res?.groups?.[tab] || []

  const tabs: Array<{ key: TabKey; label: string; desc: string }> = [
    { key: 'offensive', label: '波段弹性进攻池', desc: '剔除银行债与临期现金替代债，优选成交活跃、溢价可控与正股驱动标的' },
    { key: 'defensive', label: '强债底防守池', desc: '单独分列：低价强债底保护，不与进攻候选混淆' },
    { key: 'discount', label: '折价榜 (q<0%)', desc: '折价唯一定义：转股溢价率 < 0%（转债现价低于转股价值）' },
    { key: 'double_low', label: '活跃双低榜', desc: '剔除银行债与极低换手死水债，按现价+溢价率升序' },
    { key: 'all', label: '全市场筛选', desc: '按代码/名称/行业/概念及价格、溢价率、换手率自由过滤' },
  ]

  const currentTabInfo = tabs.find((t) => t.key === tab)

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap gap-2">
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                tab === t.key ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
        <p className="mt-2.5 text-xs text-slate-500">{currentTabInfo?.desc}</p>

        {tab === 'all' && (
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="代码/名称/行业/概念"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-brand focus:outline-none"
            />
            <input
              type="number"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="最高现价 (如 130)"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="number"
              value={maxPrem}
              onChange={(e) => setMaxPrem(e.target.value)}
              placeholder="最高溢价% (如 25)"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="number"
              value={minTurn}
              onChange={(e) => setMinTurn(e.target.value)}
              placeholder="最低换手% (如 3)"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              onClick={load}
              className="inline-flex items-center justify-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-900"
            >
              <Search className="h-3.5 w-3.5" />
              筛选
            </button>
          </div>
        )}
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
              <tr>
                <th className="px-4 py-3 font-medium">转债 / 代码</th>
                <th className="px-3 py-3 font-medium text-right">现价</th>
                <th className="px-3 py-3 font-medium text-right">债涨跌</th>
                <th className="px-3 py-3 font-medium text-right">正股涨跌</th>
                <th className="px-3 py-3 font-medium text-right">溢价率</th>
                <th className="px-3 py-3 font-medium text-right">双低</th>
                <th className="px-3 py-3 font-medium text-right">换手(集思录口径)</th>
                <th className="px-3 py-3 font-medium text-right">规模(亿)</th>
                <th className="px-3 py-3 font-medium text-right">剩余年限</th>
                <th className="px-3 py-3 font-medium">行业/热点</th>
                <th className="px-3 py-3 font-medium text-center">关注</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums">
              {loading ? (
                <tr>
                  <td colSpan={11} className="px-4 py-8 text-center text-slate-400">
                    加载中...
                  </td>
                </tr>
              ) : rows.length === 0 ? (
                <tr>
                  <td colSpan={11} className="px-4 py-8 text-center text-slate-400">
                    暂无符合条件的标的
                  </td>
                </tr>
              ) : (
                rows.map((b) => (
                  <tr key={b.bond_id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-2.5">
                      <div className="font-semibold text-ink">{b.bond_nm}</div>
                      <div className="font-mono text-[11px] text-slate-400">
                        {b.bond_id} · {b.stock_nm}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-right font-semibold text-ink">{fmtNum(b.price)}</td>
                    <td className={`px-3 py-2.5 text-right font-medium ${pctColor(b.increase_rt)}`}>
                      {fmtPct(b.increase_rt, 2, true)}
                    </td>
                    <td className={`px-3 py-2.5 text-right ${pctColor(b.sincrease_rt)}`}>
                      {fmtPct(b.sincrease_rt, 2, true)}
                    </td>
                    <td className={`px-3 py-2.5 text-right font-medium ${(b.premium_rt ?? 0) < 0 ? 'text-brand font-bold' : 'text-slate-700'}`}>
                      {fmtPct(b.premium_rt)}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-700">{fmtNum(b.double_low, 1)}</td>
                    <td className="px-3 py-2.5 text-right text-slate-700">{fmtPct(b.turnover_rt)}</td>
                    <td className="px-3 py-2.5 text-right text-slate-600">{fmtNum(b.curr_iss_amt, 2)}</td>
                    <td className="px-3 py-2.5 text-right text-slate-600">{fmtNum(b.year_left, 2)}</td>
                    <td className="px-3 py-2.5 text-slate-600 max-w-[160px] truncate" title={b.concepts || b.industry}>
                      {b.concepts ? b.concepts.split(',').slice(0, 2).join(' / ') : b.industry || '—'}
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      <button
                        onClick={() =>
                          setWatchDraft({
                            bond_id: b.bond_id,
                            bond_nm: b.bond_nm,
                            price_op: '<=',
                            price_target: b.price ? Math.floor(b.price) : null,
                            tags: b.concepts ? b.concepts.split(',').slice(0, 2).join(',') : b.industry || '',
                          })
                        }
                        className="rounded p-1 text-slate-400 hover:bg-blue-50 hover:text-brand"
                        title="加入个人关注池"
                      >
                        <BookmarkPlus className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <BondQuickWatchModal
        open={Boolean(watchDraft)}
        initial={watchDraft}
        onClose={() => setWatchDraft(null)}
        onSaved={onWatchChanged}
      />
    </div>
  )
}
