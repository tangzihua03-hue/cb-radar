import React, { useState } from 'react'
import { Copy, Edit2, ExternalLink, Plus, Trash2, Upload } from 'lucide-react'
import { api, fmtNum, fmtPct, IS_STATIC_MODE, pctColor, REPO_URL, WatchlistEvalItem } from '../api/client'
import { BondQuickWatchModal, WatchDraft } from '../components/BondQuickWatchModal'
import { MarkdownImportModal } from '../components/MarkdownImportModal'

interface Props {
  data: any
  onReload: () => void
}

export const WatchlistPage: React.FC<Props> = ({ data, onReload }) => {
  const [importOpen, setImportOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [draft, setDraft] = useState<WatchDraft | null>(null)
  const [copied, setCopied] = useState(false)

  const triggered: WatchlistEvalItem[] = data?.triggered || []
  const watching: WatchlistEvalItem[] = data?.watching || []
  const missing: WatchlistEvalItem[] = data?.missing || []

  const openEdit = (item?: WatchlistEvalItem) => {
    setDraft(
      item
        ? {
            bond_id: item.bond_id,
            bond_nm: item.bond_nm,
            price_op: item.price_op,
            price_target: item.price_target,
            premium_op: item.premium_op,
            premium_target: item.premium_target,
            change_op: item.change_op,
            change_target: item.change_target,
            tags: item.tags,
            notes: item.notes,
          }
        : null
    )
    setEditOpen(true)
  }

  const handleDelete = async (bondId: string, name: string) => {
    if (!confirm(`确定移除关注标的「${name} (${bondId})」吗？`)) return
    await api.deleteWatch(bondId)
    onReload()
  }

  const handleCopyMarkdown = async () => {
    const all = [...triggered, ...watching, ...missing]
    const lines = [
      '| 转债 | 代码 | 当前有效条件及研究方向 |',
      '|---|---|---|',
      ...all.map((w) => {
        const conds: string[] = []
        if (w.price_op && w.price_target !== null) conds.push(`B${w.price_op === '<=' ? '≤' : '<'}${w.price_target}`)
        if (w.premium_op && w.premium_target !== null) conds.push(`q${w.premium_op}${w.premium_target}%`)
        if (w.change_op && w.change_target !== null) conds.push(`日涨跌幅${w.change_op}${w.change_target}%`)
        const prefix = conds.length > 0 ? conds.join('，') + '；' : ''
        const note = (w.notes || '').replace(/\|/g, '/')
        const finalDesc = note.includes('B≤') || note.includes('B<') || note.includes('q<') ? note : `${prefix}${note}`
        return `| ${w.bond_nm} | ${w.bond_id} | ${finalDesc || '关注观察'} |`
      }),
    ]
    await navigator.clipboard.writeText(lines.join('\n'))
    setCopied(true)
    setTimeout(() => setCopied(false), 2500)
  }

  const renderConditionText = (w: WatchlistEvalItem) => {
    const parts: string[] = []
    if (w.price_op && w.price_target !== null) parts.push(`B ${w.price_op} ${w.price_target}`)
    if (w.premium_op && w.premium_target !== null) parts.push(`q ${w.premium_op} ${w.premium_target}%`)
    if (w.change_op && w.change_target !== null) parts.push(`涨跌 ${w.change_op} ${w.change_target}%`)
    return parts.length > 0 ? parts.join(' | ') : '定性观察（题材/下修/支撑）'
  }

  const renderList = (list: WatchlistEvalItem[], tone: 'red' | 'slate' | 'amber') => (
    <div className="space-y-2.5">
      {list.map((w) => (
        <div
          key={w.bond_id}
          className={`rounded-xl border p-4 transition ${
            tone === 'red'
              ? 'border-red-200 bg-red-50/40'
              : tone === 'amber'
                ? 'border-amber-200 bg-amber-50/30'
                : 'border-slate-200 bg-white'
          }`}
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-base font-semibold text-ink">{w.bond_nm}</span>
                <span className="font-mono text-xs text-slate-500">{w.bond_id}</span>
                <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                  {renderConditionText(w)}
                </span>
                {w.local_only && (
                  <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                    本机试算
                  </span>
                )}
                {w.tags &&
                  w.tags
                    .split(',')
                    .filter(Boolean)
                    .map((t) => (
                      <span key={t} className="rounded bg-blue-50 px-1.5 py-0.5 text-[11px] text-brand">
                        #{t}
                      </span>
                    ))}
              </div>
              {w.notes && <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{w.notes}</p>}
              {w.hit_reasons.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {w.hit_reasons.map((r, idx) => (
                    <span key={idx} className="rounded bg-rise/10 px-2 py-0.5 text-xs font-semibold text-rise">
                      ✓ 已触发：{r}
                    </span>
                  ))}
                </div>
              )}
              {w.cautions?.length > 0 && (
                <p className="mt-1.5 text-xs text-amber-700">⚠ {w.cautions.join('；')}</p>
              )}
            </div>

            <div className="flex items-center gap-4">
              {w.bond ? (
                <div className="text-right tabular-nums">
                  <div className="text-base font-bold text-ink">
                    {fmtNum(w.bond.price)}{' '}
                    <span className={`text-xs font-semibold ${pctColor(w.bond.increase_rt)}`}>
                      {fmtPct(w.bond.increase_rt, 2, true)}
                    </span>
                  </div>
                  <div className="mt-0.5 text-xs text-slate-500">
                    溢价 {fmtPct(w.bond.premium_rt)} · 正股{' '}
                    <span className={pctColor(w.bond.sincrease_rt)}>{fmtPct(w.bond.sincrease_rt, 2, true)}</span>
                  </div>
                  {w.distance_pct !== null && (
                    <div className="mt-0.5 text-[11px] text-slate-500">
                      距目标价 {w.distance_pct > 0 ? `+${w.distance_pct}%` : `${w.distance_pct}%`}
                    </div>
                  )}
                </div>
              ) : (
                <span className="text-xs text-amber-700">当前行情表未检出</span>
              )}

              <div className="flex items-center gap-1">
                <button
                  onClick={() => openEdit(w)}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand"
                  title="编辑"
                >
                  <Edit2 className="h-4 w-4" />
                </button>
                <button
                  onClick={() => handleDelete(w.bond_id, w.bond_nm)}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-rise"
                  title="删除"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <h2 className="text-base font-semibold text-ink">个人关注池监控</h2>
          <p className="text-xs text-slate-500">
            到价代表进入重点研究，不等于自动买入；严格按原值区分 ≤ 与 &lt;。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {IS_STATIC_MODE && (
            <button
              onClick={handleCopyMarkdown}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Copy className="h-3.5 w-3.5" />
              {copied ? '已复制 Markdown ✓' : '复制为 Markdown'}
            </button>
          )}
          {IS_STATIC_MODE && REPO_URL && (
            <a
              href={`${REPO_URL}/edit/main/watchlist.md`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-medium text-brand hover:bg-blue-100"
            >
              去 GitHub 永久编辑 <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
          <button
            onClick={() => setImportOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Upload className="h-3.5 w-3.5" />
            导入 Markdown 规则
          </button>
          <button
            onClick={() => openEdit()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-xs font-medium text-white hover:bg-blue-900"
          >
            <Plus className="h-3.5 w-3.5" />
            新增关注
          </button>
        </div>
      </div>

      {IS_STATIC_MODE && (
        <div className="rounded-lg border border-blue-100 bg-blue-50/60 px-4 py-2.5 text-xs text-slate-700">
          <strong>云端托管提示：</strong>网页上的「新增/编辑」会立即保存在当前设备浏览器中供实时试算；
          如需让云端每日定时推送永久同步你的修改，请点「复制为 Markdown」并粘贴到 GitHub 仓库的{' '}
          <code className="rounded bg-white px-1 py-0.5 font-mono">watchlist.md</code>（提交后自动更新全端）。
        </div>
      )}

      <section className="space-y-2.5">
        <h3 className="text-sm font-semibold text-rise">一、已触发条件（{triggered.length} 只）</h3>
        {triggered.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-500">暂无已触发标的。</div>
        ) : (
          renderList(triggered, 'red')
        )}
      </section>

      <section className="space-y-2.5">
        <h3 className="text-sm font-semibold text-ink">二、持续观察中（{watching.length} 只，按距目标价从近到远）</h3>
        {watching.length === 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-500">
            还没有添加关注标的，可点击右上角「导入 Markdown 规则」一键导入你现有的关注池。
          </div>
        ) : (
          renderList(watching, 'slate')
        )}
      </section>

      {missing.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="text-sm font-semibold text-amber-700">三、不在当前快照表内 / 需核实退市或强赎（{missing.length} 只）</h3>
          {renderList(missing, 'amber')}
        </section>
      )}

      <MarkdownImportModal open={importOpen} onClose={() => setImportOpen(false)} onImported={onReload} />
      <BondQuickWatchModal open={editOpen} initial={draft} onClose={() => setEditOpen(false)} onSaved={onReload} />
    </div>
  )
}
