import React, { useState } from 'react'
import { AlertTriangle, Calendar, Scale } from 'lucide-react'
import { AdjustWatch, CalendarNote, fmtNum, fmtPct, KillPremiumAlert } from '../api/client'

interface Props {
  data: any
}

export const ClausesPage: React.FC<Props> = ({ data }) => {
  const [subTab, setSubTab] = useState<'redeem' | 'adjust' | 'calendar'>('redeem')

  const alerts: KillPremiumAlert[] = data?.kill_premium_alerts || []
  const adjusts: AdjustWatch[] = data?.adjust_watches || []
  const calendars: CalendarNote[] = data?.calendar_notes || []

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setSubTab('redeem')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
              subTab === 'redeem' ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <AlertTriangle className="h-3.5 w-3.5" />
            强赎与杀溢价预警 ({alerts.length})
          </button>
          <button
            onClick={() => setSubTab('adjust')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
              subTab === 'adjust' ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <Scale className="h-3.5 w-3.5" />
            下修观察区 ({adjusts.length})
          </button>
          <button
            onClick={() => setSubTab('calendar')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
              subTab === 'calendar' ? 'bg-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <Calendar className="h-3.5 w-3.5" />
            退市/到期日历备忘 ({calendars.length})
          </button>
        </div>
        <p className="mt-2.5 text-xs text-slate-500">
          专业视角：强赎核心看<strong>杀溢价回撤</strong>、<strong>剩余规模/流通市值抛压</strong>与<strong>期权赔率退化</strong>；最后交易日/转股日单独作日历备忘。
        </p>
      </div>

      {subTab === 'redeem' && (
        <div className="space-y-2.5">
          {alerts.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-xs text-slate-500">
              当前暂无强赎相关标的。
            </div>
          ) : (
            alerts.map((a) => (
              <div
                key={a.bond_id}
                className={`rounded-xl border p-4 ${
                  a.risk_level === 'high'
                    ? 'border-red-200 bg-red-50/40'
                    : a.risk_level === 'medium'
                      ? 'border-amber-200 bg-amber-50/40'
                      : 'border-slate-200 bg-white'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded px-2 py-0.5 text-[11px] font-semibold ${
                        a.risk_level === 'high'
                          ? 'bg-rise text-white'
                          : a.risk_level === 'medium'
                            ? 'bg-amber-500 text-white'
                            : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {a.risk_level === 'high' ? '高危杀溢价' : a.risk_level === 'medium' ? '中度关注' : '低溢价/赔率退化'}
                    </span>
                    <span className="font-semibold text-ink">{a.bond_nm}</span>
                    <span className="font-mono text-xs text-slate-500">
                      {a.bond_id} · {a.stock_nm}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-3 tabular-nums text-xs">
                    <span>现价 <strong>{fmtNum(a.price)}</strong></span>
                    <span className={a.premium_rt && a.premium_rt > 10 ? 'font-bold text-rise' : 'text-slate-700'}>
                      溢价 {fmtPct(a.premium_rt)}
                    </span>
                    <span>正股/强赎价 {fmtNum(a.sprice)} / {fmtNum(a.force_redeem_price)}</span>
                    {a.dilution_pct !== null && <span>规模/流通市值 {a.dilution_pct}%</span>}
                  </div>
                </div>
                <p className="mt-2 text-xs text-slate-700">{a.risk_note}</p>
                {a.redeem_status && <p className="mt-1 text-[11px] text-slate-500">集思录状态：{a.redeem_status}</p>}
              </div>
            ))
          )}
        </div>
      )}

      {subTab === 'adjust' && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-4 py-3">转债</th>
                  <th className="px-3 py-3 text-right">现价</th>
                  <th className="px-3 py-3 text-right">溢价率</th>
                  <th className="px-3 py-3 text-right">正股 / 转股价</th>
                  <th className="px-3 py-3">当前阶段</th>
                  <th className="px-4 py-3">条款原文提示</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {adjusts.map((w) => (
                  <tr key={w.bond_id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-ink">
                      {w.bond_nm} <span className="font-mono text-[11px] text-slate-400">{w.bond_id}</span>
                    </td>
                    <td className="px-3 py-2.5 text-right font-semibold">{fmtNum(w.price)}</td>
                    <td className="px-3 py-2.5 text-right">{fmtPct(w.premium_rt)}</td>
                    <td className="px-3 py-2.5 text-right">
                      {fmtNum(w.sprice)} / {fmtNum(w.convert_price)}
                    </td>
                    <td className="px-3 py-2.5">
                      <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-brand">{w.stage}</span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">{w.adjust_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === 'calendar' && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-4 py-3">转债</th>
                  <th className="px-3 py-3 text-right">现价 / 溢价</th>
                  <th className="px-3 py-3">最后交易日</th>
                  <th className="px-3 py-3">最后转股日</th>
                  <th className="px-3 py-3">到期日 (剩余年)</th>
                  <th className="px-4 py-3">备忘</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {calendars.map((c) => (
                  <tr key={c.bond_id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-ink">
                      {c.bond_nm} <span className="font-mono text-[11px] text-slate-400">{c.bond_id}</span>
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      {fmtNum(c.price)} / {fmtPct(c.premium_rt)}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-rise">{c.last_trade_dt || '—'}</td>
                    <td className="px-3 py-2.5 font-mono text-slate-700">{c.last_convert_dt || '—'}</td>
                    <td className="px-3 py-2.5 font-mono text-slate-600">
                      {c.maturity_dt || '—'} {c.year_left !== null ? `(${fmtNum(c.year_left, 2)}年)` : ''}
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{c.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
