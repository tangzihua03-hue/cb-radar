import React, { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  Briefcase,
  Flame,
  LayoutDashboard,
  RefreshCw,
  Settings,
  SlidersHorizontal,
  Target,
  TrendingUp,
} from 'lucide-react'
import { api, IS_STATIC_MODE, REPO_URL, SnapshotInfo } from './api/client'
import { DashboardPage } from './pages/DashboardPage'
import { HoldingsPage } from './pages/HoldingsPage'
import { WatchlistPage } from './pages/WatchlistPage'
import { ScreenerPage } from './pages/ScreenerPage'
import { ClausesPage } from './pages/ClausesPage'
import { HotspotsPage } from './pages/HotspotsPage'
import { RallyPage } from './pages/RallyPage'
import { SettingsPage } from './pages/SettingsPage'
import { HoldingItem, loadHoldings } from './utils/holdingsStore'

type NavKey = 'dashboard' | 'holdings' | 'watchlist' | 'hotspots' | 'screener' | 'clauses' | 'rally' | 'settings'

const NAV_ITEMS: Array<{ key: NavKey; label: string; short: string; icon: React.FC<{ className?: string }> }> = [
  { key: 'dashboard', label: '每日总览', short: '总览', icon: LayoutDashboard },
  { key: 'holdings', label: '我的持仓', short: '持仓', icon: Briefcase },
  { key: 'watchlist', label: '个人关注池', short: '关注', icon: Target },
  { key: 'hotspots', label: 'A股热点转债', short: '热点', icon: Flame },
  { key: 'screener', label: '分层选券', short: '选券', icon: SlidersHorizontal },
  { key: 'clauses', label: '强赎与下修', short: '条款', icon: AlertTriangle },
  { key: 'rally', label: '异动与资讯', short: '资讯', icon: TrendingUp },
  { key: 'settings', label: '采集与推送', short: '设置', icon: Settings },
]

export const App: React.FC = () => {
  const [nav, setNav] = useState<NavKey>('dashboard')
  const [snapshots, setSnapshots] = useState<SnapshotInfo[]>([])
  const [selectedSnap, setSelectedSnap] = useState<number | undefined>(undefined)
  const [dashData, setDashData] = useState<any>(null)
  const [holdings, setHoldings] = useState<HoldingItem[]>(() => loadHoldings())
  const [collecting, setCollecting] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const loadAll = useCallback(async (snapId?: number) => {
    const [snapsRes, dRes] = await Promise.all([api.snapshots(), api.dashboard(snapId)])
    setSnapshots(snapsRes.snapshots || [])
    setDashData(dRes)
    setCollecting(Boolean(dRes.pipeline_running))
  }, [])

  useEffect(() => {
    loadAll(selectedSnap)
  }, [selectedSnap, loadAll])

  const handleCollect = async () => {
    if (IS_STATIC_MODE) {
      api.clearStaticCache()
      await loadAll(undefined)
      if (REPO_URL) {
        setToast('已重新加载云端最新快照；如需立刻手动抓取最新数据，请点「采集与推送」前往 GitHub Actions 运行一次。')
      } else {
        setToast('已刷新云端快照数据（16:00 主收盘结算 + 每小时 7×24 资讯刷新）。')
      }
      setTimeout(() => setToast(null), 4000)
      return
    }
    setCollecting(true)
    setToast('已触发全市场采集（集思录 + A股热点映射 + 正股大涨归因），请稍候...')
    try {
      const res = await api.runCollect(false, false)
      if (!res.ok) {
        setToast(res.message || '采集任务已在运行中')
      }
      const timer = setInterval(async () => {
        try {
          const h = await api.health()
          if (!h.pipeline_running) {
            clearInterval(timer)
            setCollecting(false)
            setSelectedSnap(undefined)
            await loadAll(undefined)
            setToast('最新数据采集完成！')
            setTimeout(() => setToast(null), 3500)
          }
        } catch {
          clearInterval(timer)
          setCollecting(false)
        }
      }, 2500)
    } catch (e: any) {
      setCollecting(false)
      setToast(`触发失败：${e?.message || e}`)
    }
  }

  return (
    <div className="min-h-screen bg-canvas text-ink pb-20 md:pb-0">
      {/* 顶部栏 */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-white font-bold text-sm">
              CB
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-ink">CB Radar · 可转债每日投研站</div>
              <div className="hidden text-[11px] text-slate-500 sm:block">
                集思录唯一转债口径 · 16:00 收盘结算 · 每小时资讯更新
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {snapshots.length > 0 && (
              <select
                value={selectedSnap ?? snapshots[0]?.id ?? ''}
                onChange={(e) => setSelectedSnap(Number(e.target.value) || undefined)}
                className="max-w-[160px] rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700"
              >
                {snapshots.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.trade_date} ({s.captured_at.slice(11, 16)})
                  </option>
                ))}
              </select>
            )}

            <button
              onClick={handleCollect}
              disabled={collecting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-medium text-white shadow-sm hover:bg-blue-900 disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${collecting ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">
                {IS_STATIC_MODE ? '刷新数据' : collecting ? '采集中...' : '立即采集'}
              </span>
            </button>
          </div>
        </div>
      </header>

      {toast && (
        <div className="mx-auto max-w-7xl px-4 pt-3">
          <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-2 text-xs text-brand">{toast}</div>
        </div>
      )}

      {/* 主体：桌面侧边栏 + 内容区 */}
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-5">
        <aside className="hidden w-52 shrink-0 md:block">
          <nav className="sticky top-20 space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon
              const active = nav === item.key
              return (
                <button
                  key={item.key}
                  onClick={() => setNav(item.key)}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    active ? 'bg-brand text-white shadow-sm' : 'text-slate-700 hover:bg-white hover:text-brand'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                  {item.key === 'holdings' && holdings.length > 0 && (
                    <span
                      className={`ml-auto rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                        active ? 'bg-white/20 text-white' : 'bg-blue-100 text-brand'
                      }`}
                    >
                      {holdings.length}
                    </span>
                  )}
                  {item.key === 'watchlist' && (dashData?.watchlist?.counts?.triggered || 0) > 0 && (
                    <span
                      className={`ml-auto rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                        active ? 'bg-white/20 text-white' : 'bg-red-100 text-rise'
                      }`}
                    >
                      {dashData.watchlist.counts.triggered}
                    </span>
                  )}
                </button>
              )
            })}
          </nav>
        </aside>

        <main className="min-w-0 flex-1">
          {nav === 'dashboard' && (
            <DashboardPage
              data={dashData}
              onNavigate={(t) => setNav(t as NavKey)}
              onCollect={handleCollect}
              collecting={collecting}
            />
          )}
          {nav === 'holdings' && (
            <HoldingsPage
              holdings={holdings}
              onHoldingsChange={setHoldings}
              allBonds={dashData?.all_bonds || []}
              clauses={dashData?.clauses}
              rallyNews={dashData?.rally_news || []}
            />
          )}
          {nav === 'watchlist' && <WatchlistPage data={dashData?.watchlist} onReload={() => loadAll(selectedSnap)} />}
          {nav === 'screener' && <ScreenerPage snapshotId={selectedSnap} onWatchChanged={() => loadAll(selectedSnap)} />}
          {nav === 'clauses' && <ClausesPage data={dashData?.clauses} />}
          {nav === 'hotspots' && (
            <HotspotsPage themes={dashData?.hot_themes || []} onWatchChanged={() => loadAll(selectedSnap)} />
          )}
          {nav === 'rally' && (
            <RallyPage
              items={dashData?.rally_news || []}
              marketNews={dashData?.market_news || []}
              newsUpdatedAt={dashData?.news_updated_at}
            />
          )}
          {nav === 'settings' && <SettingsPage />}

          <footer className="mt-8 border-t border-slate-200 pt-4 text-center text-[11px] text-slate-400">
            CB Radar · 转债数据唯一以集思录为准，资讯来自公开财经接口，仅供个人投研参考，不构成任何投资建议。
          </footer>
        </main>
      </div>

      {/* 手机端底部导航 */}
      <nav className="fixed bottom-0 left-0 right-0 z-30 flex border-t border-slate-200 bg-white md:hidden">
        {NAV_ITEMS.slice(0, 5).map((item) => {
          const Icon = item.icon
          const active = nav === item.key
          return (
            <button
              key={item.key}
              onClick={() => setNav(item.key)}
              className={`flex flex-1 flex-col items-center justify-center py-2 text-[10px] font-medium ${
                active ? 'text-brand' : 'text-slate-500'
              }`}
            >
              <Icon className="mb-0.5 h-4 w-4" />
              {item.short}
            </button>
          )
        })}
        <button
          onClick={() => setNav(nav === 'clauses' ? 'rally' : nav === 'rally' ? 'settings' : 'clauses')}
          className={`flex flex-1 flex-col items-center justify-center py-2 text-[10px] font-medium ${
            nav === 'clauses' || nav === 'rally' || nav === 'settings' ? 'text-brand' : 'text-slate-500'
          }`}
        >
          <Settings className="mb-0.5 h-4 w-4" />
          更多
        </button>
      </nav>
    </div>
  )
}
