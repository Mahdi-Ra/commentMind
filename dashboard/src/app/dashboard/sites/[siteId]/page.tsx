'use client'

import { useEffect, useState } from 'react'
import { sitesApi, knowledgeApi } from '@/lib/api'
import { toast } from 'sonner'
import { useParams, useSearchParams } from 'next/navigation'
import {
  Key,
  Settings2,
  BookOpen,
  Plug,
  Copy,
  Eye,
  EyeOff,
  RefreshCw,
  Plus,
  Upload,
  Trash2,
  BarChart3,
} from 'lucide-react'
import { PageHeader } from '@/components/layout/page-header'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Tabs } from '@/components/ui/tabs'
import { Toggle } from '@/components/ui/toggle'
import { Spinner } from '@/components/ui/spinner'
import { Label, Input, Select, Textarea } from '@/components/ui/input'
import { INTENT_OPTIONS, LANGUAGE_OPTIONS, SENTIMENT_OPTIONS, TONE_OPTIONS } from '@/lib/constants'
import { IntegrationTab } from '@/components/sites/integration-tab'
import { SearchConsoleTab } from '@/components/sites/search-console-tab'

interface Site {
  id: string
  name: string
  domain: string
  tone: string
  language: string
  custom_instructions?: string
  auto_reply: boolean
  auto_approve: boolean
  auto_spam: boolean
  spam_threshold: number
  approve_threshold: number
  automation_mode: 'manual_only' | 'suggest_replies' | 'safe_auto_reply'
  automation_confidence_threshold: number
  automation_allowed_intents?: string[]
  automation_allowed_sentiments?: string[]
  automation_escalate_complaints: boolean
  automation_notify_owner: boolean
}

interface KnowledgeChunk {
  id: string
  source_name: string
  content: string
  chunk_index: number
}

type TabId = 'settings' | 'knowledge' | 'search-console' | 'apikey' | 'integration'

export default function SiteSettingsPage() {
  const { siteId } = useParams()
  const searchParams = useSearchParams()
  const id = siteId as string

  const [site, setSite] = useState<Site | null>(null)
  const [knowledge, setKnowledge] = useState<KnowledgeChunk[]>([])
  const [newKB, setNewKB] = useState('')
  const requestedTab = searchParams.get('tab')
  const [tab, setTab] = useState<TabId>(
    requestedTab === 'knowledge' || requestedTab === 'integration' || requestedTab === 'search-console' || requestedTab === 'apikey'
      ? requestedTab
      : 'settings',
  )
  const [saving, setSaving] = useState(false)
  const [loading, setLoading] = useState(true)
  const [apiKey, setApiKey] = useState<string | null>(null)
  const [showKey, setShowKey] = useState(false)
  const [regenLoading, setRegenLoading] = useState(false)

  useEffect(() => {
    loadSite()
    loadKnowledge()
  }, [id])

  const loadSite = async () => {
    setLoading(true)
    try {
      const res = await sitesApi.get(id)
      setSite(res.data)
    } catch {
      toast.error('Site not found')
    } finally {
      setLoading(false)
    }
  }

  const loadKnowledge = async () => {
    try {
      const res = await knowledgeApi.list(id)
      setKnowledge(res.data)
    } catch {
      /* empty */
    }
  }

  const handleSave = async () => {
    if (!site) return
    setSaving(true)
    try {
      await sitesApi.update(site.id, {
        name: site.name.trim(),
        domain: site.domain.trim(),
        tone: site.tone,
        language: site.language,
        custom_instructions: site.custom_instructions,
        auto_reply: site.auto_reply,
        auto_approve: site.auto_approve,
        auto_spam: site.auto_spam,
        spam_threshold: site.spam_threshold,
        approve_threshold: site.approve_threshold,
        automation_mode: site.automation_mode,
        automation_confidence_threshold: site.automation_confidence_threshold,
        automation_allowed_intents: site.automation_allowed_intents || [],
        automation_allowed_sentiments: site.automation_allowed_sentiments || [],
        automation_escalate_complaints: site.automation_escalate_complaints,
        automation_notify_owner: site.automation_notify_owner,
      })
      toast.success('Settings saved')
    } catch {
      toast.error('Failed to save settings')
    } finally {
      setSaving(false)
    }
  }

  const handleAddKB = async () => {
    if (!newKB.trim()) return
    try {
      await knowledgeApi.add(id, newKB, 'manual')
      setNewKB('')
      loadKnowledge()
      toast.success('Knowledge added')
    } catch {
      toast.error('Failed to add knowledge')
    }
  }

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      await knowledgeApi.upload(id, file)
      loadKnowledge()
      toast.success('File uploaded')
    } catch {
      toast.error('Upload failed')
    }
    e.target.value = ''
  }

  const handleDeleteChunk = async (chunkId: string) => {
    try {
      await knowledgeApi.delete(id, chunkId)
      setKnowledge((k) => k.filter((c) => c.id !== chunkId))
      toast.success('Removed')
    } catch {
      toast.error('Delete failed')
    }
  }

  const handleRegenKey = async () => {
    if (!confirm('Regenerate API key? The old key will stop working immediately.')) return
    setRegenLoading(true)
    try {
      const res = await sitesApi.regenerateKey(id)
      setApiKey(res.data.api_key)
      setShowKey(true)
      toast.success('New API key generated')
    } catch {
      toast.error('Could not regenerate key')
    } finally {
      setRegenLoading(false)
    }
  }

  const handleCopyKey = () => {
    if (!apiKey) return
    navigator.clipboard.writeText(apiKey)
    toast.success('Copied to clipboard')
  }

  if (loading) {
    return <Spinner label="Loading site settings…" />
  }

  if (!site) {
    return (
      <div className="py-20 text-center text-slate-500">
        Site not found.{' '}
        <a href="/dashboard" className="text-violet-600 hover:underline">
          Back to overview
        </a>
      </div>
    )
  }

  return (
    <>
      <PageHeader
        title={site.name}
        description={site.domain}
        backHref="/dashboard"
        backLabel="All sites"
      />

      <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 lg:px-8">
        <Tabs
          value={tab}
          onChange={setTab}
          tabs={[
            { id: 'settings', label: 'Settings', icon: <Settings2 className="h-4 w-4" /> },
            { id: 'knowledge', label: 'Knowledge', icon: <BookOpen className="h-4 w-4" /> },
            { id: 'search-console', label: 'SEO', icon: <BarChart3 className="h-4 w-4" /> },
            { id: 'apikey', label: 'API Key', icon: <Key className="h-4 w-4" /> },
            { id: 'integration', label: 'Integration', icon: <Plug className="h-4 w-4" /> },
          ]}
        />

        <div className="mt-6 space-y-5">
          {tab === 'settings' && (
            <>
              <Card>
                <h3 className="text-sm font-semibold text-slate-900">General</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Update your site name and domain shown in the dashboard.
                </p>
                <div className="mt-5 grid gap-4 sm:grid-cols-2">
                  <div>
                    <Label htmlFor="site-name">Site name</Label>
                    <Input
                      id="site-name"
                      value={site.name}
                      onChange={(e) => setSite((s) => (s ? { ...s, name: e.target.value } : s))}
                      placeholder="My Store"
                      required
                    />
                  </div>
                  <div>
                    <Label htmlFor="site-domain">Domain</Label>
                    <Input
                      id="site-domain"
                      value={site.domain}
                      onChange={(e) => setSite((s) => (s ? { ...s, domain: e.target.value } : s))}
                      placeholder="example.com"
                      required
                    />
                  </div>
                </div>
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Reply automation</h3>
                <p className="mt-1 text-sm text-slate-500">Choose when CommentMind can publish a reply. Safety rules always override these preferences.</p>
                <div className="mt-5 space-y-5">
                  <div>
                    <Label htmlFor="automation-mode">Automation mode</Label>
                    <Select id="automation-mode" value={site.automation_mode} onChange={(e) => setSite((s) => (s ? { ...s, automation_mode: e.target.value as Site['automation_mode'] } : s))}>
                      <option value="manual_only">Manual only</option>
                      <option value="suggest_replies">Suggest replies</option>
                      <option value="safe_auto_reply">Safe auto-reply</option>
                    </Select>
                  </div>
                  {site.automation_mode === 'safe_auto_reply' && <>
                    <div>
                      <Label htmlFor="automation-threshold">Minimum reply confidence</Label>
                      <Input id="automation-threshold" type="number" min="0.5" max="1" step="0.05" value={site.automation_confidence_threshold} onChange={(e) => setSite((s) => (s ? { ...s, automation_confidence_threshold: Number(e.target.value) } : s))} />
                    </div>
                    <AutomationChecklist label="Allowed intents" options={INTENT_OPTIONS} selected={site.automation_allowed_intents || []} onChange={(values) => setSite((s) => (s ? { ...s, automation_allowed_intents: values } : s))} />
                    <AutomationChecklist label="Allowed sentiment" options={SENTIMENT_OPTIONS} selected={site.automation_allowed_sentiments || []} onChange={(values) => setSite((s) => (s ? { ...s, automation_allowed_sentiments: values } : s))} />
                  </>}
                  <div className="space-y-2">
                    <Toggle checked={site.automation_escalate_complaints} onChange={(v) => setSite((s) => (s ? { ...s, automation_escalate_complaints: v } : s))} label="Escalate high-risk complaints" description="Never auto-reply to urgent complaints or order issues." />
                    <Toggle checked={site.automation_notify_owner} onChange={(v) => setSite((s) => (s ? { ...s, automation_notify_owner: v } : s))} label="Notify account owner" description="Record a notification request when a comment is escalated or needs review." />
                  </div>
                  <p className="rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600">{automationPreview(site)}</p>
                </div>
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">AI behavior</h3>
                <p className="mt-1 text-sm text-slate-500">
                  How the model writes replies and which language it uses.
                </p>
                <div className="mt-5 space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <Label htmlFor="tone">Reply tone</Label>
                      <Select
                        id="tone"
                        value={site.tone}
                        onChange={(e) => setSite((s) => (s ? { ...s, tone: e.target.value } : s))}
                      >
                        {TONE_OPTIONS.map((o) => (
                          <option key={o.value} value={o.value}>
                            {o.label}
                          </option>
                        ))}
                      </Select>
                    </div>
                    <div>
                      <Label htmlFor="language">Language</Label>
                      <Select
                        id="language"
                        value={site.language}
                        onChange={(e) => setSite((s) => (s ? { ...s, language: e.target.value } : s))}
                      >
                        {LANGUAGE_OPTIONS.map((o) => (
                          <option key={o.value} value={o.value}>
                            {o.label}
                          </option>
                        ))}
                      </Select>
                    </div>
                  </div>
                  <div>
                    <Label htmlFor="instructions">Custom instructions (optional)</Label>
                    <Textarea
                      id="instructions"
                      value={site.custom_instructions || ''}
                      onChange={(e) =>
                        setSite((s) => (s ? { ...s, custom_instructions: e.target.value } : s))
                      }
                      placeholder="e.g. For pricing questions, ask users to contact support."
                      rows={3}
                    />
                  </div>
                </div>
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Moderation</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Control automatic approval, replies, and spam filtering.
                </p>
                <div className="mt-4 space-y-2">
                  <Toggle
                    checked={site.auto_reply}
                    onChange={(v) => setSite((s) => (s ? { ...s, auto_reply: v } : s))}
                    label="Auto-reply"
                    description="Post AI-generated replies to comments"
                  />
                  <Toggle
                    checked={site.auto_approve}
                    onChange={(v) => setSite((s) => (s ? { ...s, auto_approve: v } : s))}
                    label="Auto-approve"
                    description="Approve legitimate comments without manual review"
                  />
                  <Toggle
                    checked={site.auto_spam}
                    onChange={(v) => setSite((s) => (s ? { ...s, auto_spam: v } : s))}
                    label="Spam filter"
                    description="Mark high spam-score comments as spam"
                  />
                </div>
              </Card>

              <Button onClick={handleSave} loading={saving} className="w-full" size="lg">
                Save changes
              </Button>
            </>
          )}

          {tab === 'knowledge' && (
            <>
              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Add knowledge</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Policies, FAQs, and product info the AI uses when replying.
                </p>
                <Textarea
                  className="mt-4"
                  value={newKB}
                  onChange={(e) => setNewKB(e.target.value)}
                  placeholder="Paste text your AI should know about your business…"
                  rows={5}
                />
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button onClick={handleAddKB} disabled={!newKB.trim()}>
                    <Plus className="h-4 w-4" />
                    Add text
                  </Button>
                  <label className="inline-flex cursor-pointer">
                    <span className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 text-sm font-medium text-slate-700 transition hover:bg-slate-50">
                      <Upload className="h-4 w-4" />
                      Upload .txt / .md
                    </span>
                    <input
                      type="file"
                      accept=".txt,.md"
                      onChange={handleUpload}
                      className="hidden"
                    />
                  </label>
                </div>
              </Card>

              {knowledge.length === 0 ? (
                <Card className="text-center py-10 text-sm text-slate-500">
                  No knowledge yet. Add content so replies stay accurate and on-brand.
                </Card>
              ) : (
                <ul className="space-y-2">
                  {knowledge.map((chunk) => (
                    <li key={chunk.id}>
                      <Card padding className="!p-4">
                        <div className="flex gap-3">
                          <div className="min-w-0 flex-1">
                            <p className="text-xs font-medium text-violet-600">
                              {chunk.source_name} · chunk {chunk.chunk_index + 1}
                            </p>
                            <p className="mt-1 line-clamp-3 text-sm text-slate-700">{chunk.content}</p>
                          </div>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleDeleteChunk(chunk.id)}
                            aria-label="Delete chunk"
                          >
                            <Trash2 className="h-4 w-4 text-slate-400 hover:text-red-500" />
                          </Button>
                        </div>
                      </Card>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}

          {tab === 'apikey' && (
            <>
              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Integration key</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Use this key in the WordPress plugin or your API client as{' '}
                  <code className="rounded bg-slate-100 px-1 text-xs">Authorization: Bearer …</code>
                </p>

                {apiKey ? (
                  <div className="mt-4 space-y-3">
                    <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
                      <code className="flex-1 break-all font-mono text-sm text-slate-800">
                        {showKey ? apiKey : '•'.repeat(36)}
                      </code>
                      <Button variant="ghost" size="sm" onClick={() => setShowKey((v) => !v)} aria-label="Toggle visibility">
                        {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                      </Button>
                      <Button variant="ghost" size="sm" onClick={handleCopyKey} aria-label="Copy">
                        <Copy className="h-4 w-4" />
                      </Button>
                    </div>
                    <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
                      Copy this key now. You won&apos;t be able to view it again after leaving this page.
                    </p>
                  </div>
                ) : (
                  <p className="mt-4 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
                    Your current key is hidden. Regenerate to reveal a new one.
                  </p>
                )}
              </Card>

              <Card className="border-red-100">
                <h3 className="text-sm font-semibold text-red-800">Regenerate key</h3>
                <p className="mt-1 text-sm text-slate-500">
                  Invalidates the previous key. Update the WordPress plugin immediately.
                </p>
                <Button
                  variant="outline"
                  className="mt-4 border-red-200 text-red-700 hover:bg-red-50"
                  onClick={handleRegenKey}
                  loading={regenLoading}
                >
                  <RefreshCw className="h-4 w-4" />
                  Generate new key
                </Button>
              </Card>
            </>
          )}

          {tab === 'integration' && <IntegrationTab siteId={id} />}
          {tab === 'search-console' && <SearchConsoleTab siteId={id} />}
        </div>
      </div>
    </>
  )
}

function AutomationChecklist({ label, options, selected, onChange }: { label: string; options: readonly { value: string; label: string }[]; selected: string[]; onChange: (values: string[]) => void }) {
  const toggle = (value: string) => onChange(selected.includes(value) ? selected.filter((item) => item !== value) : [...selected, value])
  return <fieldset><legend className="text-sm font-medium text-slate-700">{label}</legend><div className="mt-2 flex flex-wrap gap-2">{options.map((option) => <label key={option.value} className="inline-flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-600"><input type="checkbox" checked={selected.includes(option.value)} onChange={() => toggle(option.value)} />{option.label}</label>)}</div></fieldset>
}

function automationPreview(site: Site) {
  if (site.automation_mode === 'manual_only') return 'Replies are analyzed and saved as suggestions. Nothing is published automatically.'
  if (site.automation_mode === 'suggest_replies') return 'Reply suggestions are generated, but a team member must publish them.'
  if (!site.automation_allowed_intents?.length) return 'Safe auto-reply is selected, but no intents are allowed yet. Comments will remain in review.'
  return `Replies may publish only when they are approved, knowledge-supported, above ${Math.round(site.automation_confidence_threshold * 100)}% confidence, and match your allowlist.`
}
