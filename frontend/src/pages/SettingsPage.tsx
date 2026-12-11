import React, { useEffect, useState } from 'react'
import { Bell, CheckCircle2, Clock, Cloud, Database, ExternalLink, Save, Send } from 'lucide-react'
import { api, IS_STATIC_MODE, REPO_URL } from '../api/client'

const GITHUB_SECRETS_LIST = [
  { key: 'JISILU_COOKIE', desc: '集思录登录 Cookie（推荐配置，用于抓取全市场完整强赎/下修/纯债价值字段；不填自动以东财补齐）' },
  { key: 'NOTIFY_PUSHPLUS_TOKEN', desc: 'PushPlus Token（个人微信免费接收每日日报，pushplus.plus 获取）' },
  { key: 'NOTIFY_SERVERCHAN_KEY', desc: 'Server酱 SendKey（个人微信接收推送，sct.ftqq.com 获取）' },
  { key: 'NOTIFY_FEISHU_WEBHOOK', desc: '飞书自定义机器人 Webhook 地址' },
  { key: 'NOTIFY_WECOM_WEBHOOK', desc: '企业微信群机器人 Webhook 地址' },
  { key: 'NOTIFY_DINGTALK_WEBHOOK', desc: '钉钉群机器人 Webhook 地址' },
  { key: 'NOTIFY_SMTP_HOST / PORT / USER / PASS / TO', desc: 'SMTP 邮件推送（如 smtp.qq.com + 465 + QQ邮箱授权码）' },
  { key: 'RALLY_THRESHOLD_PCT', desc: '可选：正股大涨归因阈值（默认 5.0）' },
]

export const SettingsPage: React.FC = () => {
  const [form, setForm] = useState<Record<string, any>>({})
  const [nextRun, setNextRun] = useState<string | null>(null)
  const [logs, setLogs] = useState<any[]>([])
  const [saving, setSaving] = useState(false)
  const [testing, setTesting] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)

  const load = async () => {
    const [sRes, lRes] = await Promise.all([api.getSettings(), api.logs()])
    setForm(sRes.settings || {})
    setNextRun(sRes.next_run_time)
    setLogs(lRes.logs || [])
  }

  useEffect(() => {
    if (!IS_STATIC_MODE) {
      load()
    }
  }, [])

  if (IS_STATIC_MODE) {
    return (
      <div className="space-y-5">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Cloud className="h-5 w-5 text-brand" />
              <h2 className="text-base font-semibold text-ink">GitHub 免费云端定时版 · 运行配置</h2>
            </div>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-fall">
              0 成本云端托管运行中
            </span>
          </div>
          <p className="text-xs leading-relaxed text-slate-600">
            当前网站运行在 <strong>GitHub Actions + 免费静态托管</strong> 模式下：无需开机、无需云服务器。
            调度策略：每个交易日北京时间 <strong>16:00</strong> 执行主收盘结算、正股大涨(&gt;5%)归因并自动发送每日推送；
            <strong>17:00～21:00 每小时</strong>静默补抓盘后正式公告与韭研解析；<strong>10:00～15:00 每小时</strong>静默刷新 7×24 财经与转债快讯。
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            {REPO_URL && (
              <>
                <a
                  href={`${REPO_URL}/actions/workflows/daily-update.yml`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-900"
                >
                  打开 GitHub Actions（可随时手动触发采集） <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <a
                  href={`${REPO_URL}/settings/secrets/actions`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  配置 GitHub Secrets（Cookie 与推送密钥） <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <a
                  href={`${REPO_URL}/edit/main/watchlist.md`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  编辑 watchlist.md 个人关注池 <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </>
            )}
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center gap-2">
            <Bell className="h-4 w-4 text-brand" />
            <h3 className="text-sm font-semibold text-ink">GitHub Secrets 密钥配置清单（绝不暴露在公开网页中）</h3>
          </div>
          <p className="text-xs text-slate-500">
            进入你的 GitHub 仓库 → <strong>Settings → Secrets and variables → Actions → New repository secret</strong>，按需添加以下任意项：
          </p>
          <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {GITHUB_SECRETS_LIST.map((item) => (
              <div key={item.key} className="flex flex-col gap-1 px-4 py-2.5 sm:flex-row sm:items-center sm:justify-between">
                <code className="font-mono text-xs font-semibold text-brand">{item.key}</code>
                <span className="text-xs text-slate-600">{item.desc}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    )
  }

  const setVal = (k: string, v: any) => setForm((prev) => ({ ...prev, [k]: v }))

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setFeedback(null)
    try {
      const res = await api.updateSettings(form)
      setNextRun(res.next_run_time)
      setFeedback('设置已保存，定时调度已刷新生效。')
    } catch (err: any) {
      setFeedback(`保存失败：${err?.message || err}`)
    } finally {
      setSaving(false)
    }
  }

  const handleTestNotify = async () => {
    setTesting(true)
    setFeedback(null)
    try {
      const res = await api.testNotify('all')
      setFeedback(`推送测试结果：${JSON.stringify(res)}`)
    } catch (err: any) {
      setFeedback(`测试失败：${err?.message || err}`)
    } finally {
      setTesting(false)
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleSave} className="space-y-5">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-brand" />
            <h2 className="text-sm font-semibold text-ink">数据源与每日自动采集调度</h2>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              集思录 Cookie（推荐配置，用于获取全市场 450+ 完整字段、强赎/下修计数与纯债价值）
            </label>
            <textarea
              rows={2}
              value={form.jisilu_cookie || ''}
              onChange={(e) => setVal('jisilu_cookie', e.target.value)}
              placeholder="登录 jisilu.cn 后按 F12 -> Network -> 复制请求头中的 Cookie 粘贴到此处；留空则自动使用集思录公开样本+东财全量补齐"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs focus:border-brand focus:outline-none"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">定时 Cron（北京时间）</label>
              <input
                value={form.schedule_cron || '15 15 * * 1-5'}
                onChange={(e) => setVal('schedule_cron', e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs"
              />
              <p className="mt-1 text-[11px] text-slate-400">默认 `15 15 * * 1-5`（工作日 15:15）</p>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">正股大涨归因阈值 (%)</label>
              <input
                type="number"
                step="0.5"
                value={form.rally_threshold_pct ?? 5}
                onChange={(e) => setVal('rally_threshold_pct', Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div className="flex flex-col justify-center gap-2 pt-2">
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={Boolean(form.schedule_enabled)}
                  onChange={(e) => setVal('schedule_enabled', e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-brand"
                />
                启用每日自动定时采集
              </label>
              <div className="flex items-center gap-1 text-[11px] text-slate-500">
                <Clock className="h-3.5 w-3.5" />
                下次执行：{nextRun ? nextRun.replace('T', ' ').slice(0, 19) : '未启用'}
              </div>
            </div>
          </div>
        </section>

        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-brand" />
              <h2 className="text-sm font-semibold text-ink">多渠道消息推送（微信 / 飞书 / 企微 / 钉钉 / 邮件）</h2>
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={Boolean(form.notify_on_daily_run)}
                onChange={(e) => setVal('notify_on_daily_run', e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand"
              />
              每日采集完成后自动推送摘要
            </label>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <InputField label="飞书机器人 Webhook" value={form.notify_feishu_webhook || ''} onChange={(v) => setVal('notify_feishu_webhook', v)} placeholder="https://open.feishu.cn/open-apis/bot/v2/hook/..." />
            <InputField label="企业微信机器人 Webhook" value={form.notify_wecom_webhook || ''} onChange={(v) => setVal('notify_wecom_webhook', v)} placeholder="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=..." />
            <InputField label="PushPlus Token（个人微信推送）" value={form.notify_pushplus_token || ''} onChange={(v) => setVal('notify_pushplus_token', v)} placeholder="在 pushplus.plus 获取的 token" />
            <InputField label="Server酱 SendKey（个人微信推送）" value={form.notify_serverchan_key || ''} onChange={(v) => setVal('notify_serverchan_key', v)} placeholder="SCT..." />
            <InputField label="钉钉机器人 Webhook" value={form.notify_dingtalk_webhook || ''} onChange={(v) => setVal('notify_dingtalk_webhook', v)} placeholder="https://oapi.dingtalk.com/robot/send?access_token=..." />
            <InputField label="自定义 Webhook" value={form.notify_custom_webhook || ''} onChange={(v) => setVal('notify_custom_webhook', v)} placeholder="POST JSON {title, content}" />
          </div>

          <div className="border-t border-slate-100 pt-3">
            <div className="mb-2 text-xs font-medium text-slate-600">SMTP 邮件推送（可选）</div>
            <div className="grid gap-3 sm:grid-cols-3">
              <InputField label="SMTP 主机" value={form.notify_smtp_host || ''} onChange={(v) => setVal('notify_smtp_host', v)} placeholder="如 smtp.qq.com" />
              <InputField label="SMTP 端口" value={String(form.notify_smtp_port || 465)} onChange={(v) => setVal('notify_smtp_port', Number(v) || 465)} placeholder="465" />
              <InputField label="发件邮箱" value={form.notify_smtp_user || ''} onChange={(v) => setVal('notify_smtp_user', v)} placeholder="your@qq.com" />
              <InputField label="邮箱授权码" type="password" value={form.notify_smtp_pass || ''} onChange={(v) => setVal('notify_smtp_pass', v)} placeholder="授权码" />
              <InputField label="收件人邮箱（逗号分隔）" value={form.notify_smtp_to || ''} onChange={(v) => setVal('notify_smtp_to', v)} placeholder="target@example.com" />
            </div>
          </div>

          {feedback && (
            <div className="flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-xs text-brand">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span className="break-all">{feedback}</span>
            </div>
          )}

          <div className="flex flex-wrap justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={handleTestNotify}
              disabled={testing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              {testing ? '发送中...' : '发送测试通知'}
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-medium text-white hover:bg-blue-900 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              {saving ? '保存中...' : '保存配置'}
            </button>
          </div>
        </section>
      </form>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="mb-3 text-sm font-semibold text-ink">最近采集任务日志</h3>
        {logs.length === 0 ? (
          <p className="text-xs text-slate-400">暂无任务执行记录。</p>
        ) : (
          <div className="space-y-2 text-xs">
            {logs.map((l) => (
              <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                      l.status === 'success'
                        ? 'bg-emerald-50 text-fall'
                        : l.status === 'failed'
                          ? 'bg-red-50 text-rise'
                          : 'bg-blue-50 text-brand'
                    }`}
                  >
                    {l.status}
                  </span>
                  <span className="text-slate-700">{l.message}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-400">
                  {l.started_at?.replace('T', ' ')} ({l.trigger_type})
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

const InputField: React.FC<{
  label: string
  value: string
  onChange: (v: string) => void
  placeholder?: string
  type?: string
}> = ({ label, value, onChange, placeholder, type = 'text' }) => (
  <div>
    <label className="mb-1 block text-xs font-medium text-slate-600">{label}</label>
    <input
      type={type}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      placeholder={placeholder}
      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-brand focus:outline-none"
    />
  </div>
)
