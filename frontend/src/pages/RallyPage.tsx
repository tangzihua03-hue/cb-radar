import React from 'react'
import { ExternalLink, TrendingUp } from 'lucide-react'
import { fmtNum, fmtPct, pctColor, RallyNewsItem } from '../api/client'

interface Props {
  items: RallyNewsItem[]
}

const CAT_BADGE: Record<string, { label: string; cls: string }> = {
  '1_intraday': { label: '① 当日异动解析/新公告', cls: 'bg-red-50 text-rise border-red-200' },
  '2_sector': { label: '② 当日热点板块联动', cls: 'bg-blue-50 text-brand border-blue-200' },
  '3_old_clue': { label: '③ 旧线索（当日无新催化）', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  '4_unverified': { label: '④ 原因待核实', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
}

export const RallyPage: React.FC<Props> = ({ items }) => {
  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2">
          <TrendingUp className="h-5 w-5 text-rise" />
          <h2 className="text-base font-semibold text-ink">正股大涨 (&gt;5%) 异动归因与新闻 ({items.length})</h2>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          按「韭研公社当日异动解析优先 → 东财正式公告 → 当日热点联动 → 待核实」严格分级，所有条目均附真实可跳转原文链接。
        </p>
      </div>

      {items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          当日暂无正股涨幅超过阈值的可转债标的。
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => {
            const badge = CAT_BADGE[item.source_category] || CAT_BADGE['4_unverified']
            return (
              <article key={item.bond_id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`rounded border px-2 py-0.5 text-[11px] font-medium ${badge.cls}`}>{badge.label}</span>
                    <span className="text-sm font-semibold text-ink">
                      {item.bond_nm} <span className="font-mono text-xs text-slate-500">{item.bond_id}</span>
                    </span>
                    <span className="text-xs text-slate-500">
                      正股 {item.stock_nm} ({item.stock_id})
                    </span>
                  </div>
                  <div className="flex items-center gap-3 tabular-nums text-xs">
                    <span className={`font-bold ${pctColor(item.stock_pct)}`}>正股 {fmtPct(item.stock_pct, 2, true)}</span>
                    <span className={`font-semibold ${pctColor(item.bond_pct)}`}>转债 {fmtPct(item.bond_pct, 2, true)}</span>
                    <span className="text-slate-600">现价 {fmtNum(item.price)} · 溢价 {fmtPct(item.premium_rt)}</span>
                  </div>
                </div>

                <h3 className="mt-2.5 text-sm font-medium text-ink">{item.title}</h3>
                {item.summary && <p className="mt-1 text-xs leading-relaxed text-slate-600">{item.summary}</p>}

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                  <span>
                    来源：{item.source_name} · 日期：{item.published_at || '—'}
                  </span>
                  {item.url && (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
                    >
                      查看原文链接 <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
