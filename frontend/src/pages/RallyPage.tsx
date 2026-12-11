import React, { useState } from 'react'
import { ExternalLink, Newspaper, TrendingUp } from 'lucide-react'
import { fmtNum, fmtPct, MarketNewsItem, pctColor, RallyNewsItem } from '../api/client'

interface Props {
  items: RallyNewsItem[]
  marketNews?: MarketNewsItem[]
  newsUpdatedAt?: string
}

const CAT_BADGE: Record<string, { label: string; cls: string }> = {
  '1_intraday': { label: '① 当日异动解析/新公告', cls: 'bg-red-50 text-rise border-red-200' },
  '2_sector': { label: '② 当日热点板块联动', cls: 'bg-blue-50 text-brand border-blue-200' },
  '3_old_clue': { label: '③ 旧线索（当日无新催化）', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  '4_unverified': { label: '④ 原因待核实', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
}

export const RallyPage: React.FC<Props> = ({ items, marketNews = [], newsUpdatedAt }) => {
  const [subTab, setSubTab] = useState<'rally' | 'news'>('rally')
  const [cbOnly, setCbOnly] = useState(false)

  const filteredNews = cbOnly ? marketNews.filter((n) => n.is_cb_related) : marketNews
  const cbNewsCount = marketNews.filter((n) => n.is_cb_related).length

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setSubTab('rally')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                subTab === 'rally' ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <TrendingUp className="h-3.5 w-3.5" />
              正股大涨 (&gt;5%) 归因 ({items.length})
            </button>
            <button
              onClick={() => setSubTab('news')}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                subTab === 'news' ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <Newspaper className="h-3.5 w-3.5" />
              每小时 7×24 财经快讯 ({marketNews.length})
            </button>
          </div>
          {newsUpdatedAt && (
            <span className="text-[11px] text-slate-400">资讯最新采集：{newsUpdatedAt}</span>
          )}
        </div>

        <p className="mt-2.5 text-xs text-slate-500">
          {subTab === 'rally'
            ? '交易日 16:00 收盘后自动采集，17:00～21:00 每小时补录晚间正式公告；韭研公社优先 → 东财公告 → 财联社电报 → 新浪新闻，附真实原文链接。'
            : '交易日 10:00～21:00 每小时自动滚动采集财联社电报与新浪 7×24 财经快讯，自动高亮涉及存续可转债/强赎/下修的条目。'}
        </p>

        {subTab === 'news' && (
          <div className="mt-3 flex items-center gap-2">
            <button
              onClick={() => setCbOnly(false)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                !cbOnly ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              全部快讯 ({marketNews.length})
            </button>
            <button
              onClick={() => setCbOnly(true)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                cbOnly ? 'bg-rise text-white' : 'bg-red-50 text-rise hover:bg-red-100'
              }`}
            >
              仅看转债相关 ({cbNewsCount})
            </button>
          </div>
        )}
      </div>

      {subTab === 'rally' ? (
        items.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
            当日暂无正股涨幅超过阈值的集思录存续可转债标的。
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
        )
      ) : filteredNews.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
          暂无匹配的财经快讯。
        </div>
      ) : (
        <div className="space-y-2.5">
          {filteredNews.map((n) => (
            <article
              key={n.id}
              className={`rounded-xl border p-4 shadow-sm ${
                n.is_cb_related ? 'border-red-200 bg-red-50/30' : 'border-slate-200 bg-white'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                    {n.source}
                  </span>
                  {n.is_cb_related && (
                    <span className="rounded bg-rise/10 px-2 py-0.5 text-[11px] font-semibold text-rise">
                      转债相关
                    </span>
                  )}
                  {(n.tags || []).map((t) => (
                    <span key={t} className="rounded bg-blue-50 px-1.5 py-0.5 text-[11px] text-brand">
                      #{t}
                    </span>
                  ))}
                </div>
                <span className="font-mono text-[11px] text-slate-400">{n.published_at}</span>
              </div>
              <h3 className="mt-2 text-sm font-semibold text-ink">{n.title}</h3>
              {n.summary && n.summary !== n.title && (
                <p className="mt-1 text-xs leading-relaxed text-slate-600">{n.summary}</p>
              )}
              {n.url && (
                <div className="mt-2 text-right">
                  <a
                    href={n.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-brand hover:underline"
                  >
                    阅读原文 <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  )
}
