import React, { useState } from 'react'
import { BookmarkPlus, ExternalLink, Flame } from 'lucide-react'
import { fmtNum, fmtPct, HotThemeItem, pctColor } from '../api/client'
import { BondQuickWatchModal, WatchDraft } from '../components/BondQuickWatchModal'

interface Props {
  themes: HotThemeItem[]
  onWatchChanged: () => void
}

export const HotspotsPage: React.FC<Props> = ({ themes, onWatchChanged }) => {
  const [watchDraft, setWatchDraft] = useState<WatchDraft | null>(null)

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <Flame className="h-5 w-5 text-rise" />
          <h2 className="text-base font-semibold text-ink">每日 A 股热点分析 & 自动匹配可转债</h2>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          自动抓取当日 A 股领涨概念板块（已过滤连板/ST/微盘等交易噪音），精准映射成分股对应的可转债，并按<strong>波段弹性适配度（低溢价 + 换手 + 股债联动）</strong>排序。
          入池前请核查公司真实主营与收入占比，避免概念错配。
        </p>
      </div>

      {themes.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          暂无热点板块数据，请点击右上角「立即采集」。
        </div>
      ) : (
        <div className="space-y-4">
          {themes.map((th) => (
            <section key={th.theme_code} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-brand text-xs font-bold text-white">
                    {th.rank_no}
                  </span>
                  <h3 className="text-base font-semibold text-ink">{th.theme_name}</h3>
                  <span className={`tabular-nums text-sm font-bold ${pctColor(th.change_pct)}`}>
                    {fmtPct(th.change_pct, 2, true)}
                  </span>
                  <span className="text-xs text-slate-500">
                    成交 {fmtNum(th.turnover_yi, 1)}亿 · 涨/跌 {th.up_count}/{th.down_count} · 领涨 {th.lead_stock_nm} ({fmtPct(th.lead_stock_pct, 2, true)})
                  </span>
                </div>
                {th.source_url && (
                  <a
                    href={th.source_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-brand hover:underline"
                  >
                    东财板块行情 <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>

              {th.matched_bonds.length === 0 ? (
                <p className="mt-3 text-xs text-slate-400">该热点板块成分股中暂未匹配到存续可转债。</p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full min-w-[660px] text-left text-xs">
                    <thead className="text-slate-500">
                      <tr className="border-b border-slate-100">
                        <th className="py-2 pr-3 font-medium">关联转债 / 正股</th>
                        <th className="px-2 py-2 text-right font-medium">现价</th>
                        <th className="px-2 py-2 text-right font-medium">债涨跌</th>
                        <th className="px-2 py-2 text-right font-medium">正股涨跌</th>
                        <th className="px-2 py-2 text-right font-medium">溢价率</th>
                        <th className="px-2 py-2 text-right font-medium">换手率</th>
                        <th className="px-2 py-2 text-right font-medium">规模(亿)</th>
                        <th className="px-2 py-2 text-right font-medium">弹性适配</th>
                        <th className="py-2 pl-2 text-center font-medium">关注</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 tabular-nums">
                      {th.matched_bonds.map((b) => (
                        <tr key={b.bond_id} className="hover:bg-slate-50">
                          <td className="py-2 pr-3">
                            <span className="font-semibold text-ink">{b.bond_nm}</span>{' '}
                            <span className="font-mono text-[11px] text-slate-400">
                              {b.bond_id} · {b.stock_nm}
                            </span>
                          </td>
                          <td className="px-2 py-2 text-right font-semibold">{fmtNum(b.price)}</td>
                          <td className={`px-2 py-2 text-right font-medium ${pctColor(b.increase_rt)}`}>
                            {fmtPct(b.increase_rt, 2, true)}
                          </td>
                          <td className={`px-2 py-2 text-right ${pctColor(b.sincrease_rt)}`}>
                            {fmtPct(b.sincrease_rt, 2, true)}
                          </td>
                          <td className={`px-2 py-2 text-right ${(b.premium_rt ?? 0) < 0 ? 'font-bold text-brand' : ''}`}>
                            {fmtPct(b.premium_rt)}
                          </td>
                          <td className="px-2 py-2 text-right text-slate-600">{fmtPct(b.turnover_rt)}</td>
                          <td className="px-2 py-2 text-right text-slate-600">{fmtNum(b.curr_iss_amt, 2)}</td>
                          <td className="px-2 py-2 text-right">
                            <span className="rounded bg-blue-50 px-1.5 py-0.5 font-semibold text-brand">
                              {fmtNum(b.fit_score, 0)}
                            </span>
                          </td>
                          <td className="py-2 pl-2 text-center">
                            <button
                              onClick={() =>
                                setWatchDraft({
                                  bond_id: b.bond_id,
                                  bond_nm: b.bond_nm,
                                  price_op: '<=',
                                  price_target: b.price ? Math.floor(b.price) : null,
                                  tags: th.theme_name,
                                  notes: `A股热点【${th.theme_name}】自动映射候选，须核查真实主营占比与股债联动。`,
                                })
                              }
                              className="rounded p-1 text-slate-400 hover:bg-blue-50 hover:text-brand"
                              title="加入个人关注池"
                            >
                              <BookmarkPlus className="h-4 w-4" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          ))}
        </div>
      )}

      <BondQuickWatchModal
        open={Boolean(watchDraft)}
        initial={watchDraft}
        onClose={() => setWatchDraft(null)}
        onSaved={onWatchChanged}
      />
    </div>
  )
}
