import React from 'react'
import { AlertTriangle, ExternalLink, Flame, RefreshCw, Sparkles, Target, TrendingUp } from 'lucide-react'
import { fmtNum, fmtPct, IS_STATIC_MODE, pctColor, REPO_URL } from '../api/client'

interface Props {
  data: any
  onNavigate: (tab: string) => void
  onCollect: () => void
  collecting: boolean
}

export const DashboardPage: React.FC<Props> = ({ data, onNavigate, onCollect, collecting }) => {
  if (!data || !data.has_data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-brand">
          <Sparkles className="h-6 w-6" />
        </div>
        <h2 className="text-lg font-semibold text-ink">还没有每日可转债数据快照</h2>
        <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
          点击下方按钮立即自动采集全市场可转债、当日 A 股热点板块关联转债，以及正股大涨(&gt;5%)异动归因。
        </p>
        <button
          onClick={onCollect}
          disabled={collecting}
          className="mt-5 inline-flex items-center gap-2 rounded-lg bg-brand px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-blue-900 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${collecting ? 'animate-spin' : ''}`} />
          {collecting ? '正在采集全市场数据...' : '立即采集今日数据'}
        </button>
      </div>
    )
  }

  const temp = data.temperature || {}
  const triggered = data.watchlist?.triggered || []
  const highRiskClauses = (data.clauses?.kill_premium_alerts || []).filter((x: any) => x.risk_level === 'high')
  const hotThemes = data.hot_themes || []
  const rallyNews = data.rally_news || []

  return (
    <div className="space-y-6">
      {data.snapshot?.is_complete === 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <div>
            <strong>当前为集思录未登录样本（仅 {data.snapshot?.total_bonds} 只）：</strong>
            为保证口径纯粹、不混入退市债，本系统唯一采用集思录转债数据。配置 <code className="rounded bg-white px-1 py-0.5 font-mono">JISILU_COOKIE</code> 后即可自动解锁全市场 450+ 只存续转债及完整强赎/下修/纯债价值。
          </div>
          {IS_STATIC_MODE && REPO_URL ? (
            <a
              href={`${REPO_URL}/settings/secrets/actions`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-700"
            >
              去配置 JISILU_COOKIE <ExternalLink className="h-3.5 w-3.5" />
            </a>
          ) : (
            <button
              onClick={() => onNavigate('settings')}
              className="shrink-0 rounded-lg bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-700"
            >
              前往设置 Cookie
            </button>
          )}
        </div>
      )}

      {/* 全市场温度卡片 */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-ink">全市场温度计</h2>
            <p className="text-xs text-slate-500">
              交易日 {data.snapshot?.trade_date} · 数据源：{data.snapshot?.source}
            </p>
          </div>
          <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-semibold text-brand">
            {temp.temperature_label || '中性'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <KpiBox label="中位数价格" value={fmtNum(temp.median_price)} sub={`均价 ${fmtNum(temp.avg_price)}`} />
          <KpiBox label="中位数溢价率" value={fmtPct(temp.median_premium)} sub={`双低中位 ${fmtNum(temp.median_double_low)}`} />
          <KpiBox
            label="涨跌家数"
            value={
              <span>
                <span className="text-rise">{temp.up_count}</span>
                <span className="mx-1 text-slate-300">/</span>
                <span className="text-fall">{temp.down_count}</span>
              </span>
            }
            sub={`共 ${temp.total_count} 只`}
          />
          <KpiBox label="折价券 (q<0%)" value={`${temp.discount_count} 只`} sub="现价低于转股价值" highlight />
          <KpiBox label="正股大涨 ≥5%" value={`${temp.stock_rally_count} 只`} sub="已自动抓取归因" />
          <KpiBox label="市场总成交" value={`${fmtNum(temp.total_volume_yi, 1)} 亿`} sub={`<110元 ${temp.low_price_count} 只`} />
        </div>
      </section>

      {/* 两列核心情报区：个人关注池触发 + 强赎高危杀溢价 */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Target className="h-4 w-4 text-rise" />
              <h3 className="text-sm font-semibold text-ink">个人关注池·今日触发 ({triggered.length})</h3>
            </div>
            <button onClick={() => onNavigate('watchlist')} className="text-xs font-medium text-brand hover:underline">
              管理关注池 →
            </button>
          </div>

          {triggered.length === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-xs text-slate-500">
              今日暂无量化条件触发（当前监控 {data.watchlist?.counts?.watching || 0} 只）。
            </div>
          ) : (
            <div className="space-y-2.5">
              {triggered.slice(0, 6).map((item: any) => (
                <div key={item.bond_id} className="rounded-lg border border-red-100 bg-red-50/50 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-medium text-ink text-sm">
                      {item.bond_nm} <span className="font-mono text-xs text-slate-500">{item.bond_id}</span>
                    </div>
                    <div className="flex items-center gap-2 tabular-nums text-xs">
                      <span className="font-semibold text-ink">{fmtNum(item.bond?.price)}</span>
                      <span className={pctColor(item.bond?.increase_rt)}>{fmtPct(item.bond?.increase_rt, 2, true)}</span>
                      <span className="rounded bg-white px-1.5 py-0.5 text-slate-600 border border-slate-200">
                        溢价 {fmtPct(item.bond?.premium_rt)}
                      </span>
                    </div>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {item.hit_reasons.map((r: string, i: number) => (
                      <span key={i} className="rounded bg-rise/10 px-2 py-0.5 text-[11px] font-medium text-rise">
                        ✓ {r}
                      </span>
                    ))}
                  </div>
                  {item.cautions?.length > 0 && (
                    <p className="mt-1 text-[11px] text-amber-700">⚠ {item.cautions.join('；')}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              <h3 className="text-sm font-semibold text-ink">强赎杀溢价高危预警 ({highRiskClauses.length})</h3>
            </div>
            <button onClick={() => onNavigate('clauses')} className="text-xs font-medium text-brand hover:underline">
              查看全部条款 →
            </button>
          </div>

          {highRiskClauses.length === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-xs text-slate-500">
              当前快照暂无高溢价强赎高危预警（配置集思录 Cookie 可获取最完整的强赎计数与公告状态）。
            </div>
          ) : (
            <div className="space-y-2.5">
              {highRiskClauses.slice(0, 5).map((c: any) => (
                <div key={c.bond_id} className="rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-medium text-ink">
                      {c.bond_nm} <span className="font-mono text-xs text-slate-500">{c.bond_id}</span>
                    </span>
                    <span className="tabular-nums text-xs font-semibold text-rise">
                      现价 {fmtNum(c.price)} · 溢价 {fmtPct(c.premium_rt)}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-700">{c.risk_note}</p>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* 两列热点与异动速览 */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Flame className="h-4 w-4 text-rise" />
              <h3 className="text-sm font-semibold text-ink">今日 A 股领涨热点 & 关联转债</h3>
            </div>
            <button onClick={() => onNavigate('hotspots')} className="text-xs font-medium text-brand hover:underline">
              查看 12 大热点 →
            </button>
          </div>
          <div className="space-y-2.5">
            {hotThemes.slice(0, 5).map((th: any) => (
              <div key={th.theme_code} className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-ink">
                    #{th.rank_no} {th.theme_name}
                  </span>
                  <span className={`tabular-nums text-xs font-semibold ${pctColor(th.change_pct)}`}>
                    {fmtPct(th.change_pct, 2, true)}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {(th.matched_bonds || []).slice(0, 4).map((b: any) => (
                    <span
                      key={b.bond_id}
                      className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-700 tabular-nums"
                    >
                      {b.bond_nm} <span className={pctColor(b.increase_rt)}>{fmtPct(b.increase_rt, 1, true)}</span> · 溢价{fmtPct(b.premium_rt, 1)}
                    </span>
                  ))}
                  {(!th.matched_bonds || th.matched_bonds.length === 0) && (
                    <span className="text-[11px] text-slate-400">暂无匹配可转债</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-rise" />
              <h3 className="text-sm font-semibold text-ink">正股大涨 (&gt;5%) 异动归因</h3>
            </div>
            <button onClick={() => onNavigate('rally')} className="text-xs font-medium text-brand hover:underline">
              查看全部归因 →
            </button>
          </div>
          {rallyNews.length === 0 ? (
            <div className="rounded-lg bg-slate-50 p-4 text-xs text-slate-500">当日暂无正股大涨 &gt;5% 的转债标的。</div>
          ) : (
            <div className="space-y-2.5">
              {rallyNews.slice(0, 5).map((r: any) => (
                <div key={r.bond_id} className="rounded-lg border border-slate-100 bg-slate-50/70 p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-ink">
                      {r.bond_nm} <span className="text-slate-500">/ {r.stock_nm}</span>
                    </span>
                    <span className="tabular-nums font-semibold text-rise">
                      正股 {fmtPct(r.stock_pct, 2, true)} · 债 {fmtPct(r.bond_pct, 2, true)}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-600">{r.title}</p>
                  {r.url && (
                    <a
                      href={r.url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-block text-[11px] text-brand hover:underline"
                    >
                      [{r.source_name}] 查看原文 ↗
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}

const KpiBox: React.FC<{ label: string; value: React.ReactNode; sub: string; highlight?: boolean }> = ({
  label,
  value,
  sub,
  highlight,
}) => (
  <div className={`rounded-lg border p-3 ${highlight ? 'border-blue-200 bg-blue-50/40' : 'border-slate-200 bg-slate-50/50'}`}>
    <div className="text-[11px] font-medium text-slate-500">{label}</div>
    <div className="mt-1 text-lg font-bold tracking-tight text-ink tabular-nums">{value}</div>
    <div className="mt-0.5 text-[11px] text-slate-500 tabular-nums">{sub}</div>
  </div>
)
