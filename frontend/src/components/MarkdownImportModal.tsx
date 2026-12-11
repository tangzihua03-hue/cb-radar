import React, { useState } from 'react'
import { Upload, X } from 'lucide-react'
import { api } from '../api/client'

interface Props {
  open: boolean
  onClose: () => void
  onImported: () => void
}

const SAMPLE_MD = `| 转债 | 代码 | 当前有效条件及研究方向 |
|---|---|---|
| 明新转债 | 111004 | B≤125进入布局观察 |
| 起帆转债 | 111000 | 保留严格B<130加仓研究条件 |
| 澳弘转债 | 111024 | 保留严格q<0折价布局观察 |
| 微导转债 | 118058 | 保留严格q<2%提醒；严格q<0提升为折价布局观察 |`

export const MarkdownImportModal: React.FC<Props> = ({ open, onClose, onImported }) => {
  const [markdown, setMarkdown] = useState('')
  const [overwrite, setOverwrite] = useState(true)
  const [loading, setLoading] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  if (!open) return null

  const handleImport = async () => {
    setErr(null)
    setMsg(null)
    if (!markdown.trim()) {
      setErr('请粘贴包含 6 位债券代码的 Markdown 规则表格')
      return
    }
    setLoading(true)
    try {
      const res = await api.importWatchMarkdown(markdown, overwrite)
      setMsg(`成功解析并导入 ${res.imported} 条个人关注规则！`)
      onImported()
      setTimeout(() => {
        onClose()
        setMsg(null)
      }, 900)
    } catch (e: any) {
      setErr(e?.message || '导入失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-2xl rounded-xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Upload className="h-5 w-5 text-brand" />
            <h3 className="text-base font-semibold text-ink">从 Markdown 批量导入关注规则</h3>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-3 p-5">
          <p className="text-xs leading-relaxed text-slate-600">
            直接粘贴你的 <code className="rounded bg-slate-100 px-1 py-0.5">可转债个人关注规则.md</code> 全文或表格段落，系统会自动识别
            <code className="mx-1 rounded bg-slate-100 px-1 py-0.5">B≤ / B&lt;</code>、
            <code className="mx-1 rounded bg-slate-100 px-1 py-0.5">q&lt;0% / q&lt;2%</code>、
            <code className="mx-1 rounded bg-slate-100 px-1 py-0.5">涨跌幅&lt;-5%</code> 以及题材标签与研究备注。
          </p>

          <textarea
            value={markdown}
            onChange={(e) => setMarkdown(e.target.value)}
            rows={10}
            placeholder={SAMPLE_MD}
            className="w-full rounded-lg border border-slate-300 bg-slate-50 p-3 font-mono text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
          />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={overwrite}
                onChange={(e) => setOverwrite(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand"
              />
              覆盖同代码的已有关注条件
            </label>
            <button
              type="button"
              onClick={() => setMarkdown(SAMPLE_MD)}
              className="text-xs text-brand hover:underline"
            >
              填入示例格式
            </button>
          </div>

          {err && <div className="rounded-lg bg-red-50 px-3 py-2 text-xs text-rise">{err}</div>}
          {msg && <div className="rounded-lg bg-emerald-50 px-3 py-2 text-xs text-fall">{msg}</div>}
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-3">
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            取消
          </button>
          <button
            onClick={handleImport}
            disabled={loading}
            className="rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-50"
          >
            {loading ? '解析导入中...' : '确认导入'}
          </button>
        </div>
      </div>
    </div>
  )
}
