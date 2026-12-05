'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { ArrowRight, BrainCircuit, CheckCircle2, MessageSquareText, RefreshCw, ShoppingBag, ThumbsUp } from 'lucide-react'
import { toast } from 'sonner'

import { conversationIntelligenceApi } from '@/lib/api'
import { PageHeader } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Select } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'

type Insight = { id: string; category: string; topic: string; summary: string; recommendation: string; supporting_metrics: Record<string, number | string>; status: 'new' | 'viewed' | 'actioned' | 'dismissed' }
type Intelligence = {
  period: { days: number; has_sufficient_data: boolean }
  metrics: { total_comments: number; previous_comments: number; comment_volume_change: number | null; intent_counts: Record<string, number>; sentiment_counts: Record<string, number>; unanswered: number; leads_detected: number; knowledge_gaps: { topic: string; label: string; count: number; priority: string }[] }
  topics: { key: string; label: string; count: number; kind: string }[]
  insights: Insight[]
}

const label = (value: string) => value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())

export default function ConversationIntelligencePage() {
  const [days, setDays] = useState<7 | 30 | 90>(30)
  const [data, setData] = useState<Intelligence | null>(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try { const response = await conversationIntelligenceApi.get(days); setData(response.data) } catch { toast.error('Could not load conversation intelligence') } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [days])

  const updateInsight = async (insight: Insight, status: Insight['status']) => {
    try {
      await conversationIntelligenceApi.update(insight.id, status)
      setData((current) => current ? { ...current, insights: current.insights.map((item) => item.id === insight.id ? { ...item, status } : item) } : current)
      toast.success(status === 'actioned' ? 'Insight marked as actioned' : 'Insight dismissed')
    } catch { toast.error('Could not update insight') }
  }

  if (loading && !data) return <Spinner label="Analyzing conversations…" />
  if (!data) return null
  const { metrics } = data
  const maxIntent = Math.max(1, ...Object.values(metrics.intent_counts))

  return <>
    <PageHeader title="Conversation intelligence" description="What your customers ask, need, and struggle with across every connected site." />
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-slate-500">Metrics are calculated from stored comments, leads, and knowledge gaps.</p><div className="flex items-center gap-2"><Select value={days} onChange={(event) => setDays(Number(event.target.value) as 7 | 30 | 90)} className="w-32"><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></Select><Button variant="outline" size="sm" onClick={load} loading={loading} aria-label="Refresh intelligence"><RefreshCw className="h-4 w-4" /></Button></div></div>
      {!data.period.has_sufficient_data && <div className="mb-6 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">There is limited data in this period. Trends will become more reliable after at least three comments.</div>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Metric icon={<MessageSquareText className="h-4 w-4" />} label="Comment volume" value={metrics.total_comments} note={metrics.comment_volume_change === null ? 'No previous-period comparison' : `${metrics.comment_volume_change > 0 ? '+' : ''}${metrics.comment_volume_change}% vs previous period`} />
        <Metric icon={<ThumbsUp className="h-4 w-4" />} label="Unanswered" value={metrics.unanswered} note="Need a human response or review" tone="amber" />
        <Metric icon={<ShoppingBag className="h-4 w-4" />} label="Leads detected" value={metrics.leads_detected} note="Commercial comments in this period" tone="violet" />
        <Metric icon={<BrainCircuit className="h-4 w-4" />} label="Open knowledge gaps" value={metrics.knowledge_gaps.length} note="Repeated missing information" tone="rose" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.25fr_.75fr]">
        <Card><div className="flex items-center justify-between"><div><h2 className="text-base font-semibold text-slate-900">Actionable insights</h2><p className="mt-1 text-sm text-slate-500">Recommendations grounded in current-period counts.</p></div><Badge variant="neutral">{data.insights.filter((insight) => insight.status !== 'dismissed').length} active</Badge></div>{data.insights.filter((insight) => insight.status !== 'dismissed').length ? <div className="mt-5 space-y-3">{data.insights.filter((insight) => insight.status !== 'dismissed').map((insight) => <div key={insight.id} className="rounded-md border border-slate-200 p-4"><div className="flex flex-wrap items-start justify-between gap-2"><div><Badge variant={insight.category === 'complaint' ? 'danger' : insight.category === 'purchase_intent' ? 'success' : 'warning'}>{label(insight.category)}</Badge><p className="mt-2 text-sm font-medium text-slate-900">{insight.summary}</p></div><Badge variant="neutral">{insight.status}</Badge></div><p className="mt-2 text-sm leading-6 text-slate-600">{insight.recommendation}</p><div className="mt-3 flex flex-wrap gap-2"><Link href={insight.category === 'knowledge_gap' ? '/dashboard/knowledge-gaps' : insight.category === 'purchase_intent' ? '/dashboard/leads' : '/dashboard/inbox'}><Button size="sm" variant="outline">Open relevant workspace <ArrowRight className="h-3.5 w-3.5" /></Button></Link><Button size="sm" onClick={() => updateInsight(insight, 'actioned')}><CheckCircle2 className="h-3.5 w-3.5" />Actioned</Button><Button size="sm" variant="ghost" onClick={() => updateInsight(insight, 'dismissed')}>Dismiss</Button></div></div>)}</div> : <p className="py-12 text-center text-sm text-slate-500">No action items for this period yet.</p>}</Card>
        <div className="space-y-6"><Card><h2 className="text-base font-semibold text-slate-900">Sentiment</h2><div className="mt-4 space-y-3">{(['positive', 'neutral', 'negative', 'mixed'] as const).map((sentiment) => <div key={sentiment} className="flex items-center justify-between text-sm"><span className="capitalize text-slate-600">{sentiment}</span><span className="font-medium text-slate-900">{metrics.sentiment_counts[sentiment] || 0}</span></div>)}</div></Card><Card><h2 className="text-base font-semibold text-slate-900">Knowledge gaps</h2>{metrics.knowledge_gaps.length ? <div className="mt-4 space-y-3">{metrics.knowledge_gaps.slice(0, 4).map((gap) => <div key={gap.topic} className="flex items-start justify-between gap-3 text-sm"><div><p className="font-medium text-slate-800">{gap.label}</p><p className="mt-1 text-xs text-slate-500">{gap.count} occurrences</p></div><Badge variant={gap.priority === 'high' ? 'danger' : 'warning'}>{gap.priority}</Badge></div>)}</div> : <p className="mt-4 text-sm text-slate-500">No repeated knowledge gaps detected.</p>}</Card></div>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2"><Card><h2 className="text-base font-semibold text-slate-900">Frequently discussed topics</h2><p className="mt-1 text-sm text-slate-500">Stable intent categories and repeated knowledge gaps.</p><div className="mt-5 space-y-3">{data.topics.length ? data.topics.map((topic) => <div key={`${topic.kind}-${topic.key}`}><div className="mb-1 flex justify-between text-sm"><span className="text-slate-700">{topic.label}</span><span className="font-medium text-slate-900">{topic.count}</span></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600" style={{ width: `${Math.max(6, Math.round((topic.count / Math.max(1, ...data.topics.map((item) => item.count))) * 100))}%` }} /></div></div>) : <p className="py-8 text-center text-sm text-slate-500">Topics will appear as comments are processed.</p>}</div></Card><Card><h2 className="text-base font-semibold text-slate-900">Intent distribution</h2><p className="mt-1 text-sm text-slate-500">What visitors are trying to do in their comments.</p><div className="mt-5 space-y-3">{Object.entries(metrics.intent_counts).sort(([, a], [, b]) => b - a).slice(0, 8).map(([intent, count]) => <div key={intent}><div className="mb-1 flex justify-between text-sm"><span className="text-slate-700">{label(intent)}</span><span className="font-medium text-slate-900">{count}</span></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-slate-700" style={{ width: `${Math.max(6, Math.round((count / maxIntent) * 100))}%` }} /></div></div>)}</div></Card></div>
    </div>
  </>
}

function Metric({ icon, label, value, note, tone = 'slate' }: { icon: React.ReactNode; label: string; value: number; note: string; tone?: 'slate' | 'amber' | 'violet' | 'rose' }) {
  const colors = { slate: 'bg-slate-100 text-slate-700', amber: 'bg-amber-100 text-amber-700', violet: 'bg-violet-100 text-violet-700', rose: 'bg-rose-100 text-rose-700' }
  return <Card padding className="!p-4"><span className={`flex h-8 w-8 items-center justify-center rounded-md ${colors[tone]}`}>{icon}</span><p className="mt-4 text-2xl font-semibold text-slate-900">{value}</p><p className="mt-1 text-sm font-medium text-slate-700">{label}</p><p className="mt-1 text-xs leading-5 text-slate-500">{note}</p></Card>
}
