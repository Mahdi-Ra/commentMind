'use client'

import { useEffect, useState } from 'react'
import { Bot, Clock3, Gauge, RefreshCw, Save, UsersRound } from 'lucide-react'
import { toast } from 'sonner'

import { authApi, businessImpactApi } from '@/lib/api'
import { useAuthStore } from '@/store/auth'
import { PageHeader } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input, Label, Select } from '@/components/ui/input'
import { Spinner } from '@/components/ui/spinner'

type Impact = {
  period: { days: number; has_sufficient_data: boolean }
  assumption: { manual_comment_handling_seconds: number; formula: string }
  metrics: { total_comments_processed: number; replies_generated: number; replies_published: number; replies_approved: number; replies_automatically_published: number; comments_requiring_human_review: number; comments_resolved: number; reply_eligible_comments: number; automatically_handled_comments: number; automation_rate: number | null; automation_failure_rate: number | null; escalation_rate: number | null; leads_detected: number; leads_by_priority: Record<string, number>; leads_by_status: Record<string, number>; knowledge_gaps_identified: number; estimated_time_saved_minutes: number }
  comparison: { total_comments_processed_change: number | null }
}

const percentage = (value: number | null) => value === null ? 'Not enough data' : `${value}%`

export default function BusinessImpactPage() {
  const { setUser } = useAuthStore()
  const [days, setDays] = useState<7 | 30 | 90>(30)
  const [impact, setImpact] = useState<Impact | null>(null)
  const [loading, setLoading] = useState(true)
  const [manualSeconds, setManualSeconds] = useState(180)
  const [savingAssumption, setSavingAssumption] = useState(false)

  const load = async () => {
    setLoading(true)
    try { const response = await businessImpactApi.get(days); setImpact(response.data); setManualSeconds(response.data.assumption.manual_comment_handling_seconds) } catch { toast.error('Could not load business impact') } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [days])

  const saveAssumption = async () => {
    if (manualSeconds < 30 || manualSeconds > 1800) { toast.error('Use a value between 30 seconds and 30 minutes'); return }
    setSavingAssumption(true)
    try { const response = await authApi.updateProfile({ manual_comment_handling_seconds: manualSeconds }); setUser(response.data); toast.success('Time-saving assumption updated'); await load() } catch { toast.error('Could not update the assumption') } finally { setSavingAssumption(false) }
  }

  if (loading && !impact) return <Spinner label="Calculating business impact…" />
  if (!impact) return null
  const { metrics } = impact
  const hours = Math.floor(metrics.estimated_time_saved_minutes / 60)
  const minutes = metrics.estimated_time_saved_minutes % 60

  return <>
    <PageHeader title="Business impact" description="Measured automation activity and transparent workload estimates from your own comment data." />
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-slate-500">No revenue attribution is shown unless you record it elsewhere.</p><div className="flex items-center gap-2"><Select value={days} onChange={(event) => setDays(Number(event.target.value) as 7 | 30 | 90)} className="w-32"><option value={7}>Last 7 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option></Select><Button variant="outline" size="sm" loading={loading} onClick={load} aria-label="Refresh business impact"><RefreshCw className="h-4 w-4" /></Button></div></div>
      {!impact.period.has_sufficient_data && <div className="mb-6 rounded-md border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">There is limited data in this period. Automation and impact rates become more meaningful after at least three processed comments.</div>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"><Metric icon={<Bot className="h-4 w-4" />} label="Automatically handled" value={metrics.automatically_handled_comments} note="AI-approved, spam-filtered, or auto-replied comments" tone="violet" /><Metric icon={<Clock3 className="h-4 w-4" />} label="Estimated time saved" value={hours ? `${hours}h ${minutes}m` : `${minutes}m`} note="Estimate, not measured time" tone="emerald" /><Metric icon={<Gauge className="h-4 w-4" />} label="Automation rate" value={percentage(metrics.automation_rate)} note={`${metrics.replies_automatically_published} auto-published of ${metrics.reply_eligible_comments} eligible replies`} tone="sky" /><Metric icon={<UsersRound className="h-4 w-4" />} label="Leads detected" value={metrics.leads_detected} note="No revenue attribution included" tone="amber" /></div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.1fr_.9fr]"><Card><h2 className="text-base font-semibold text-slate-900">Automation and reply handling</h2><p className="mt-1 text-sm text-slate-500">Only replies confirmed by the connected platform count as published.</p><dl className="mt-5 divide-y divide-slate-100 text-sm">{[
        ['Comments processed', metrics.total_comments_processed], ['Replies generated', metrics.replies_generated], ['Replies published', metrics.replies_published], ['Replies approved by a human', metrics.replies_approved], ['Auto-published replies', metrics.replies_automatically_published], ['Require human review', metrics.comments_requiring_human_review], ['Resolved comments', metrics.comments_resolved], ['Automation failure rate', percentage(metrics.automation_failure_rate)], ['Escalation rate', percentage(metrics.escalation_rate)],
      ].map(([label, value]) => <div key={String(label)} className="flex items-center justify-between py-3"><dt className="text-slate-600">{label}</dt><dd className="font-medium text-slate-900">{value}</dd></div>)}</dl></Card>
      <Card><div className="flex items-start gap-3"><span className="flex h-9 w-9 items-center justify-center rounded-md bg-emerald-100 text-emerald-700"><Clock3 className="h-4 w-4" /></span><div><h2 className="text-base font-semibold text-slate-900">Time-saving assumption</h2><p className="mt-1 text-sm text-slate-500">Used only for the estimated time saved figure.</p></div></div><div className="mt-5"><Label htmlFor="manual-seconds">Average manual handling time (seconds)</Label><Input id="manual-seconds" type="number" min="30" max="1800" value={manualSeconds} onChange={(event) => setManualSeconds(Number(event.target.value))} /><p className="mt-2 text-xs leading-5 text-slate-500">Formula: {impact.assumption.formula}. Automatically handled comments: {metrics.automatically_handled_comments}.</p><Button className="mt-4" onClick={saveAssumption} loading={savingAssumption}><Save className="h-4 w-4" />Save assumption</Button></div></Card></div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3"><Card><h2 className="text-base font-semibold text-slate-900">Lead outcomes</h2><div className="mt-4 space-y-3">{Object.keys(metrics.leads_by_status).length ? Object.entries(metrics.leads_by_status).map(([status, count]) => <Row key={status} label={status.replace('_', ' ')} value={count} />) : <Empty label="No leads detected in this period." />}</div></Card><Card><h2 className="text-base font-semibold text-slate-900">Lead priority</h2><div className="mt-4 space-y-3">{Object.keys(metrics.leads_by_priority).length ? Object.entries(metrics.leads_by_priority).map(([priority, count]) => <div key={priority} className="flex items-center justify-between"><span className="capitalize text-sm text-slate-600">{priority}</span><Badge variant={priority === 'high' ? 'danger' : priority === 'medium' ? 'warning' : 'neutral'}>{count}</Badge></div>) : <Empty label="No lead priority data in this period." />}</div></Card><Card><h2 className="text-base font-semibold text-slate-900">Workload signals</h2><div className="mt-4 space-y-3"><Row label="Knowledge gaps identified" value={metrics.knowledge_gaps_identified} /><Row label="Human review queue" value={metrics.comments_requiring_human_review} /><Row label="Comments resolved" value={metrics.comments_resolved} /></div></Card></div>
      <p className="mt-6 text-xs text-slate-400">Comparison: comment volume {impact.comparison.total_comments_processed_change === null ? 'is unavailable because the previous period has no data.' : `${impact.comparison.total_comments_processed_change > 0 ? '+' : ''}${impact.comparison.total_comments_processed_change}% versus the previous equivalent period.`}</p>
    </div>
  </>
}

function Metric({ icon, label, value, note, tone }: { icon: React.ReactNode; label: string; value: string | number; note: string; tone: 'violet' | 'emerald' | 'sky' | 'amber' }) { const tones = { violet: 'bg-violet-100 text-violet-700', emerald: 'bg-emerald-100 text-emerald-700', sky: 'bg-sky-100 text-sky-700', amber: 'bg-amber-100 text-amber-700' }; return <Card padding className="!p-4"><span className={`flex h-8 w-8 items-center justify-center rounded-md ${tones[tone]}`}>{icon}</span><p className="mt-4 text-2xl font-semibold text-slate-900">{value}</p><p className="mt-1 text-sm font-medium text-slate-700">{label}</p><p className="mt-1 text-xs leading-5 text-slate-500">{note}</p></Card> }
function Row({ label, value }: { label: string; value: number }) { return <div className="flex items-center justify-between text-sm"><span className="capitalize text-slate-600">{label}</span><span className="font-medium text-slate-900">{value}</span></div> }
function Empty({ label }: { label: string }) { return <p className="py-4 text-sm text-slate-500">{label}</p> }
