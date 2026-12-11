import React, { useEffect, useState } from 'react'
import { BookmarkPlus, X } from 'lucide-react'
import { api } from '../api/client'

export interface WatchDraft {
  bond_id: string
  bond_nm: string
  price_op?: string
  price_target?: number | null
  premium_op?: string
  premium_target?: number | null
  change_op?: string
  change_target?: number | null
  watch_type?: string
  tags?: string
  notes?: string
}

interface Props {
  open: boolean
  initial?: WatchDraft | null
  onClose: () => void
  onSaved: () => void
}

export const BondQuickWatchModal: React.FC<Props> = ({ open, initial, onClose, onSaved }) => {
  const [bondId, setBondId] = useState('')
  const [bondNm, setBondNm] = useState('')
  const [priceOp, setPriceOp] = useState('<=')
  const [priceTarget, setPriceTarget] = useState('')
  const [premOp, setPremOp] = useState('')
  const [premTarget, setPremTarget] = useState('')
  const [chgOp, setChgOp] = useState('')
  const [chgTarget, setChgTarget] = useState('')
  const [tags, setTags] = useState('')
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (open) {
      setErr(null)
      setBondId(initial?.bond_id || '')
      setBondNm(initial?.bond_nm || '')
      setPriceOp(initial?.price_op || '<=')
      setPriceTarget(initial?.price_target !== undefined && initial?.price_target !== null ? String(initial.price_target) : '')
      setPremOp(initial?.premium_op || '')
      setPremTarget(initial?.premium_target !== undefined && initial?.premium_target !== null ? String(initial.premium_target) : '')
      setChgOp(initial?.change_op || '')
      setChgTarget(initial?.change_target !== undefined && initial?.change_target !== null ? String(initial.change_target) : '')
      setTags(initial?.tags || '')
      setNotes(initial?.notes || '')
    }
  }, [open, initial])

  if (!open) return null

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setErr(null)
    if (!bondId.trim() || !bondNm.trim()) {
      setErr('请填写转债代码和转债名称')
      return
    }
    setSaving(true)
    try {
      await api.upsertWatch({
        bond_id: bondId.trim(),
        bond_nm: bondNm.trim(),
        price_op: priceTarget.trim() ? priceOp || '<=' : '',
        price_target: priceTarget.trim() ? Number(priceTarget) : null,
        premium_op: premTarget.trim() ? premOp || '<' : '',
        premium_target: premTarget.trim() ? Number(premTarget) : null,
        change_op: chgTarget.trim() ? chgOp || '<' : '',
        change_target: chgTarget.trim() ? Number(chgTarget) : null,
        watch_type: priceTarget.trim() ? 'price' : premTarget.trim() ? 'premium' : 'theme',
        tags,
        notes,
        enabled: true,
      })
      onSaved()
      onClose()
    } catch (ex: any) {
      setErr(ex?.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <form onSubmit={handleSave} className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <BookmarkPlus className="h-5 w-5 text-brand" />
            <h3 className="text-base font-semibold text-ink">
              {initial?.bond_id ? `编辑关注 · ${initial.bond_nm}` : '新增个人关注标的'}
            </h3>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-4 p-5 text-sm">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">转债代码 *</label>
              <input
                value={bondId}
                onChange={(e) => setBondId(e.target.value)}
                placeholder="如 111004"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">转债简称 *</label>
              <input
                value={bondNm}
                onChange={(e) => setBondNm(e.target.value)}
                placeholder="如 明新转债"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand focus:outline-none"
              />
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 space-y-3">
            <div className="text-xs font-medium text-slate-700">触发条件（可留空做定性观察；严格区分 ≤ 与 &lt;）</div>
            <div className="grid grid-cols-3 gap-2 items-center">
              <span className="text-xs text-slate-600">转债现价 (B)</span>
              <select
                value={priceOp}
                onChange={(e) => setPriceOp(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="<=">≤ (达到或低于)</option>
                <option value="<">&lt; (严格低于)</option>
              </select>
              <input
                type="number"
                step="0.01"
                value={priceTarget}
                onChange={(e) => setPriceTarget(e.target.value)}
                placeholder="如 125"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div className="grid grid-cols-3 gap-2 items-center">
              <span className="text-xs text-slate-600">转股溢价率 (q%)</span>
              <select
                value={premOp}
                onChange={(e) => setPremOp(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="">不设</option>
                <option value="<">&lt; (严格低于)</option>
                <option value="<=">≤ (低于等于)</option>
              </select>
              <input
                type="number"
                step="0.1"
                value={premTarget}
                onChange={(e) => setPremTarget(e.target.value)}
                placeholder="0 表示折价"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>

            <div className="grid grid-cols-3 gap-2 items-center">
              <span className="text-xs text-slate-600">日涨跌幅 (%)</span>
              <select
                value={chgOp}
                onChange={(e) => setChgOp(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
              >
                <option value="">不设</option>
                <option value="<">&lt; (大跌提示)</option>
                <option value=">">&gt; (异动拉升)</option>
              </select>
              <input
                type="number"
                step="0.1"
                value={chgTarget}
                onChange={(e) => setChgTarget(e.target.value)}
                placeholder="如 -5"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">题材/策略标签（逗号分隔）</label>
            <input
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="如 PCB, 固态电池, 下修观察"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-brand focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">研究备注与退出/核查要点</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={3}
              placeholder="到价不等于便宜，记录下行支撑、上行驱动与条款边界..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-brand focus:outline-none"
            />
          </div>

          {err && <div className="rounded-lg bg-red-50 px-3 py-2 text-xs text-rise">{err}</div>}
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
            disabled={saving}
            className="rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-50"
          >
            {saving ? '保存中...' : '保存关注规则'}
          </button>
        </div>
      </form>
    </div>
  )
}
