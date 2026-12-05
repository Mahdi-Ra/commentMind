'use client'

import { useEffect, useState } from 'react'
import { commentsApi } from '@/lib/api'
import { toast } from 'sonner'
import { useParams } from 'next/navigation'
import { MessageSquare, Bot, CheckCircle2, ShieldAlert, Send, ShieldCheck, ThumbsDown, ThumbsUp, Gauge, Tags } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'
import { PageHeader } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { Card } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { EmptyState } from '@/components/ui/empty-state'
import {
  STATUS_LABELS,
  STATUS_VARIANTS,
  INTENT_LABELS,
  INTENT_OPTIONS,
  AUTOMATION_DECISION_LABELS,
  KNOWLEDGE_COVERAGE_LABELS,
  REPLY_SAFETY_LABELS,
  SENTIMENT_LABELS,
  SENTIMENT_OPTIONS,
  URGENCY_LABELS,
} from '@/lib/constants'
import { cn } from '@/lib/cn'

interface Comment {
  id: string
  author_name?: string
  content: string
  post_title?: string
  status: string
  intent?: string
  intent_confidence?: number
  intent_reason?: string
  classifier_version?: string
  spam_score?: number
  moderation_confidence?: number
  moderation_reason?: string
  decision_source: 'ai' | 'manual'
  sentiment?: string
  sentiment_score?: number
  urgency?: string
  detected_entities?: { type: string; value: string }[]
  reply_confidence?: number
  knowledge_coverage?: string
  reply_safety_state?: string
  reply_safety_reason?: string
  evidence_references?: { chunk_id: string; source_name?: string; chunk_index: number; relevance: number }[]
  automation_decision?: string
  automation_rule?: string
  automation_reason?: string
  ai_reply?: string
  reply_sent: boolean
  publication_state?: string
  created_at: string
}

interface Stats {
  total: number
  approved: number
  spam: number
  replied: number
  uncertain: number
  today: number
}

const FILTERS: { id: string; status: string; risk?: 'high'; label: string }[] = [
  { id: 'all', status: '', label: 'All' },
  { id: 'approved', status: 'approved', label: 'Approved' },
  { id: 'replied', status: 'replied', label: 'Replied' },
  { id: 'pending', status: 'pending', label: 'Pending' },
  { id: 'review', status: 'uncertain', label: 'Needs review' },
  { id: 'spam', status: 'spam', label: 'Spam' },
  { id: 'high-risk', status: '', risk: 'high', label: 'High-risk spam' },
]

export default function CommentsPage() {
  const { siteId } = useParams()
  const id = siteId as string

  const [comments, setComments] = useState<Comment[]>([])
  const [status, setStatus] = useState('')
  const [risk, setRisk] = useState<'high' | undefined>()
  const [intent, setIntent] = useState('')
  const [sentiment, setSentiment] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(false)
  const [stats, setStats] = useState<Stats | null>(null)

  useEffect(() => {
    load()
    loadStats()
  }, [id, status, risk, intent, sentiment, page])

  const load = async () => {
    setLoading(true)
    try {
      const res = await commentsApi.list(id, {
        status: status || undefined,
        risk,
        intent: intent || undefined,
        sentiment: sentiment || undefined,
        page,
        limit: 20,
      })
      setComments(res.data)
    } catch {
      toast.error('Failed to load comments')
    } finally {
      setLoading(false)
    }
  }

  const loadStats = async () => {
    try {
      const res = await commentsApi.stats(id)
      setStats(res.data)
    } catch {
      /* ignore */
    }
  }

  const handleModerate = async (commentId: string, action: string, ai_reply?: string) => {
    try {
      const res = await commentsApi.moderate(id, commentId, { action, ai_reply })
      setComments((items) => items.map((item) => (item.id === commentId ? res.data : item)))
      loadStats()
      toast.success('Comment updated')
    } catch {
      toast.error('Could not update comment')
    }
  }

  const handleFeedback = async (commentId: string, rating: number, correctedIntent?: string): Promise<boolean> => {
    try {
      await commentsApi.feedback(id, commentId, { rating, corrected_intent: correctedIntent })
      toast.success('Feedback recorded')
      return true
    } catch {
      toast.error('Could not record feedback')
      return false
    }
  }

  return (
    <>
      <PageHeader
        title="Comments"
        description="Review AI moderation decisions and generated replies."
        backHref="/dashboard"
        backLabel="All sites"
      />

      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 lg:px-8">
        {stats && (
          <div className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              { label: 'Total', value: stats.total, className: 'text-slate-900' },
              { label: 'Approved', value: stats.approved, className: 'text-emerald-600' },
              { label: 'Replied', value: stats.replied, className: 'text-violet-600' },
              { label: 'Spam', value: stats.spam, className: 'text-red-600' },
              { label: 'Today', value: stats.today, className: 'text-slate-700' },
            ].map(({ label, value, className }) => (
              <Card key={label} padding className="!p-4 text-center">
                <p className={cn('text-2xl font-semibold tabular-nums', className)}>{value}</p>
                <p className="mt-1 text-xs font-medium text-slate-500">{label}</p>
              </Card>
            ))}
          </div>
        )}

        <div className="mb-6 flex flex-wrap items-center gap-2">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => {
                setStatus(f.status)
                setRisk(f.risk)
                setPage(1)
              }}
              className={cn(
                'rounded-lg px-3.5 py-2 text-sm font-medium transition',
                status === f.status && risk === f.risk
                  ? 'bg-violet-600 text-white shadow-sm'
                  : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50',
              )}
            >
              {f.label}
            </button>
          ))}
          <label className="ml-auto flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-600">
            <Tags className="h-4 w-4 text-slate-400" />
            <span className="sr-only">Filter by intent</span>
            <select
              value={intent}
              onChange={(event) => { setIntent(event.target.value); setPage(1) }}
              className="min-w-32 bg-transparent text-sm outline-none"
            >
              <option value="">All intents</option>
              {INTENT_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
          <label className="flex h-9 items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-600">
            <span className="sr-only">Filter by sentiment</span>
            <select
              value={sentiment}
              onChange={(event) => { setSentiment(event.target.value); setPage(1) }}
              className="min-w-28 bg-transparent text-sm outline-none"
            >
              <option value="">All sentiment</option>
              {SENTIMENT_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
        </div>

        {loading ? (
          <Spinner label="Loading comments…" />
        ) : comments.length === 0 ? (
          <EmptyState
            icon={MessageSquare}
            title="No comments found"
            description={
              status || intent || sentiment
                ? 'Try a different filter or check back when new comments arrive.'
                : 'Comments will appear here once your site integration sends them.'
            }
          />
        ) : (
          <ul className="space-y-3">
            {comments.map((c) => (
              <li key={c.id}>
                <CommentCard comment={c} onModerate={handleModerate} onFeedback={handleFeedback} />
              </li>
            ))}
          </ul>
        )}

        {!loading && comments.length > 0 && (
          <div className="mt-8 flex items-center justify-center gap-4">
            <Button
              variant="secondary"
              size="sm"
              disabled={page === 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              Previous
            </Button>
            <span className="text-sm text-slate-500">Page {page}</span>
            <Button
              variant="secondary"
              size="sm"
              disabled={comments.length < 20}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        )}
      </div>
    </>
  )
}

function CommentCard({
  comment: c,
  onModerate,
  onFeedback,
}: {
  comment: Comment
  onModerate: (commentId: string, action: string, ai_reply?: string) => void
  onFeedback: (commentId: string, rating: number, correctedIntent?: string) => Promise<boolean>
}) {
  const statusVariant = STATUS_VARIANTS[c.status] || 'neutral'
  const [reply, setReply] = useState(c.ai_reply || '')
  const [feedbackSent, setFeedbackSent] = useState(false)
  const [correctedIntent, setCorrectedIntent] = useState('')
  const confidence = c.moderation_confidence ?? (c.status === 'spam' ? c.spam_score : undefined)
  const feedback = async (rating: number, correctedIntentValue?: string) => {
    if (await onFeedback(c.id, rating, correctedIntentValue)) {
      setFeedbackSent(true)
    }
  }

  return (
    <Card padding className="!p-5">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <Badge variant={statusVariant}>{STATUS_LABELS[c.status] || c.status}</Badge>
            {c.publication_state === 'pending' && <Badge variant="warning">Awaiting platform publish</Badge>}
            {c.publication_state === 'failed' && <Badge variant="danger">Platform publish failed</Badge>}
            {c.intent && (
              <Badge variant="neutral">{INTENT_LABELS[c.intent] || c.intent}</Badge>
            )}
            {c.urgency && c.urgency !== 'normal' && <Badge variant={c.urgency === 'high' ? 'warning' : 'neutral'}>{URGENCY_LABELS[c.urgency] || c.urgency}</Badge>}
            {c.sentiment && <Badge variant="neutral">{SENTIMENT_LABELS[c.sentiment] || c.sentiment}</Badge>}
            {c.spam_score !== undefined && c.spam_score !== null && (
              <span className="text-xs text-slate-400">
                Spam {Math.round(c.spam_score * 100)}%
              </span>
            )}
          </div>
          <p className="text-sm leading-relaxed text-slate-800">{c.content}</p>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-slate-600">
            {c.intent_confidence !== undefined && c.intent_confidence !== null && <span><span className="font-semibold text-slate-700">Intent confidence: </span>{Math.round(c.intent_confidence * 100)}%</span>}
            {c.intent_reason && <span className="min-w-0"><span className="font-semibold text-slate-700">Intent: </span>{c.intent_reason}</span>}
          </div>
          {!!c.detected_entities?.length && <div className="mt-3 flex flex-wrap gap-1.5">{c.detected_entities.map((entity, index) => <span key={`${entity.type}-${entity.value}-${index}`} className="rounded-md bg-slate-100 px-2 py-1 text-xs text-slate-600">{entity.value}</span>)}</div>}
          <div className="mt-4 grid gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3 sm:grid-cols-[auto_auto_minmax(0,1fr)] sm:items-start">
            <span className={cn('inline-flex w-fit items-center gap-1.5 rounded-md px-2 py-1 text-xs font-semibold', c.decision_source === 'manual' ? 'bg-slate-200 text-slate-700' : 'bg-violet-100 text-violet-700')}>
              {c.decision_source === 'manual' ? <ShieldCheck className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
              {c.decision_source === 'manual' ? 'Manual decision' : 'AI decision'}
            </span>
            {confidence !== undefined && confidence !== null && <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600"><Gauge className="h-3.5 w-3.5 text-slate-400" />{Math.round(confidence * 100)}% confidence</span>}
            <p className="min-w-0 text-xs leading-5 text-slate-600"><span className="font-semibold text-slate-700">Why: </span>{c.moderation_reason || 'This comment was evaluated against your moderation settings and page context.'}</p>
          </div>
          {c.reply_safety_state && (
            <div className="mt-3 rounded-lg border border-slate-200 bg-white p-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={c.reply_safety_state === 'safe_to_auto_reply' ? 'success' : c.reply_safety_state === 'sensitive_or_escalation_required' ? 'danger' : 'warning'}>{REPLY_SAFETY_LABELS[c.reply_safety_state] || c.reply_safety_state}</Badge>
                {c.knowledge_coverage && <span className="text-xs font-medium text-slate-600">{KNOWLEDGE_COVERAGE_LABELS[c.knowledge_coverage] || c.knowledge_coverage}</span>}
                {c.reply_confidence !== undefined && c.reply_confidence !== null && <span className="text-xs text-slate-500">Reply confidence {Math.round(c.reply_confidence * 100)}%</span>}
              </div>
              {c.reply_safety_reason && <p className="mt-2 text-xs leading-5 text-slate-600">{c.reply_safety_reason}</p>}
              {!!c.evidence_references?.length && (
                <details className="mt-2 text-xs text-slate-600">
                  <summary className="cursor-pointer font-medium text-violet-700">Supporting knowledge</summary>
                  <ul className="mt-2 space-y-1">
                    {c.evidence_references.map((evidence) => <li key={evidence.chunk_id}>{evidence.source_name || 'Knowledge base'} · section {evidence.chunk_index + 1} · {Math.round(evidence.relevance * 100)}% relevant</li>)}
                  </ul>
                </details>
              )}
            </div>
          )}
          {c.automation_decision && (
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <Badge variant={c.automation_decision === 'auto_reply' ? 'success' : c.automation_decision === 'escalate' ? 'danger' : 'warning'}>{AUTOMATION_DECISION_LABELS[c.automation_decision] || c.automation_decision}</Badge>
              {c.automation_reason && <span>{c.automation_reason}</span>}
            </div>
          )}
          {c.ai_reply && (
            <div className="mt-4 rounded-lg border border-violet-100 bg-violet-50/80 p-4">
              <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-violet-700">
                <Bot className="h-3.5 w-3.5" />
                AI reply
              </p>
              <p className="text-sm text-violet-950">{c.ai_reply}</p>
            </div>
          )}
          {c.status !== 'spam' && (
            <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <label className="text-xs font-semibold text-slate-500">Edit reply before publishing</label>
              <textarea
                value={reply}
                onChange={(e) => setReply(e.target.value)}
                rows={3}
                className="mt-2 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100"
                placeholder="Optional reply..."
              />
            </div>
          )}
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
            <span className="text-xs text-slate-500">Was the AI decision accurate?</span>
            {feedbackSent ? <span className="text-xs font-medium text-emerald-700">Feedback saved</span> : <><button type="button" onClick={() => feedback(5)} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-600 hover:bg-emerald-50 hover:text-emerald-700" title="Mark the AI decision as accurate"><ThumbsUp className="h-3.5 w-3.5" />Accurate</button><select value={correctedIntent} onChange={(event) => setCorrectedIntent(event.target.value)} className="h-7 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-600 outline-none focus:border-violet-400"><option value="">Correct intent...</option>{INTENT_OPTIONS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select><button type="button" onClick={() => feedback(1, correctedIntent || undefined)} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-slate-600 hover:bg-red-50 hover:text-red-700" title="Save an intent correction"><ThumbsDown className="h-3.5 w-3.5" />Needs correction</button></>}
          </div>
        </div>
        <aside className="shrink-0 text-right sm:pl-4">
          <p className="text-sm font-medium text-slate-700">{c.author_name || 'Anonymous'}</p>
          <p className="mt-0.5 text-xs text-slate-400">
            {formatDistanceToNow(new Date(c.created_at), { addSuffix: true })}
          </p>
          {c.post_title && (
            <p className="mt-2 max-w-[160px] truncate text-xs text-violet-600" title={c.post_title}>
              {c.post_title}
            </p>
          )}
          <div className="mt-4 flex flex-col gap-2">
            {c.status !== 'approved' && c.status !== 'replied' && <Button
              variant="secondary"
              size="sm"
              onClick={() => onModerate(c.id, 'approve')}
            >
              <CheckCircle2 className="h-4 w-4" />
              Approve
            </Button>}
            {c.status !== 'spam' && <Button
              variant="outline"
              size="sm"
              onClick={() => onModerate(c.id, 'save_reply_draft', reply)}
              disabled={!reply.trim()}
            >
              <Send className="h-4 w-4" />
              Save reply draft
            </Button>}
            {c.status !== 'spam' && <Button
              variant="ghost"
              size="sm"
              className="text-red-600 hover:bg-red-50 hover:text-red-700"
              onClick={() => onModerate(c.id, 'spam')}
            >
              <ShieldAlert className="h-4 w-4" />
              Spam
            </Button>}
          </div>
        </aside>
      </div>
    </Card>
  )
}
