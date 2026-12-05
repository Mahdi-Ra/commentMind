'use client'

import { useEffect, useState } from 'react'
import { sitesApi, knowledgeApi, brandVoiceApi } from '@/lib/api'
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
  Sparkles,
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
  brand_formality: 'casual' | 'balanced' | 'formal'
  brand_response_length: 'short' | 'medium' | 'detailed'
  brand_emoji_usage: 'never' | 'sparingly' | 'freely'
  brand_language_switching: boolean
  brand_preferred_phrases?: string[]
  brand_avoid_phrases?: string[]
  brand_guidelines?: string
  brand_industry_instructions?: string
  brand_escalation_preferences?: string
  brand_learning_enabled: boolean
  brand_learned_preferences?: Record<string, string>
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

interface BrandVoiceExample { id: string; example_comment: string; approved_reply: string; category?: string; language: string; is_active: boolean }
interface LearningCandidate { id: string; comment_id: string; preference_key: string; suggested_value: { value?: string }; reason: string; status: string }

type TabId = 'settings' | 'brand-voice' | 'knowledge' | 'search-console' | 'apikey' | 'integration'

export default function SiteSettingsPage() {
  const { siteId } = useParams()
  const searchParams = useSearchParams()
  const id = siteId as string

  const [site, setSite] = useState<Site | null>(null)
  const [knowledge, setKnowledge] = useState<KnowledgeChunk[]>([])
  const [voiceExamples, setVoiceExamples] = useState<BrandVoiceExample[]>([])
  const [learningCandidates, setLearningCandidates] = useState<LearningCandidate[]>([])
  const [exampleComment, setExampleComment] = useState('')
  const [exampleReply, setExampleReply] = useState('')
  const [exampleCategory, setExampleCategory] = useState('')
  const [previewComment, setPreviewComment] = useState('How long does shipping take?')
  const [previewReply, setPreviewReply] = useState('')
  const [previewing, setPreviewing] = useState(false)
  const [newKB, setNewKB] = useState('')
  const requestedTab = searchParams.get('tab')
  const [tab, setTab] = useState<TabId>(
    requestedTab === 'knowledge' || requestedTab === 'integration' || requestedTab === 'search-console' || requestedTab === 'apikey' || requestedTab === 'brand-voice'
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
    loadBrandVoice()
  }, [id])

  const loadSite = async () => {
    setLoading(true)
    try {
      const res = await sitesApi.get(id)
      setSite({ brand_formality: 'balanced', brand_response_length: 'short', brand_emoji_usage: 'sparingly', brand_language_switching: false, brand_preferred_phrases: [], brand_avoid_phrases: [], brand_learning_enabled: false, ...res.data })
    } catch {
      toast.error('Site not found')
    } finally {
      setLoading(false)
    }
  }

  const loadBrandVoice = async () => {
    try {
      const [examples, learning] = await Promise.all([brandVoiceApi.examples(id), brandVoiceApi.learning(id)])
      setVoiceExamples(examples.data)
      setLearningCandidates(learning.data)
    } catch { /* The feature is unavailable until its migration is deployed. */ }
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
        brand_formality: site.brand_formality,
        brand_response_length: site.brand_response_length,
        brand_emoji_usage: site.brand_emoji_usage,
        brand_language_switching: site.brand_language_switching,
        brand_preferred_phrases: site.brand_preferred_phrases || [],
        brand_avoid_phrases: site.brand_avoid_phrases || [],
        brand_guidelines: site.brand_guidelines,
        brand_industry_instructions: site.brand_industry_instructions,
        brand_escalation_preferences: site.brand_escalation_preferences,
        brand_learning_enabled: site.brand_learning_enabled,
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

  const addExample = async () => {
    if (!exampleComment.trim() || !exampleReply.trim()) return
    try {
      await brandVoiceApi.addExample(id, { example_comment: exampleComment.trim(), approved_reply: exampleReply.trim(), category: exampleCategory.trim() || undefined, language: site?.language || 'en', is_active: true })
      setExampleComment(''); setExampleReply(''); setExampleCategory('')
      await loadBrandVoice(); toast.success('Style example added')
    } catch { toast.error('Could not add style example') }
  }

  const deleteExample = async (exampleId: string) => { try { await brandVoiceApi.deleteExample(id, exampleId); await loadBrandVoice(); toast.success('Style example removed') } catch { toast.error('Could not remove style example') } }
  const resolveLearning = async (candidateId: string, apply: boolean) => { try { await brandVoiceApi.resolveLearning(id, candidateId, apply); await loadBrandVoice(); await loadSite(); toast.success(apply ? 'Preference applied' : 'Suggestion dismissed') } catch { toast.error('Could not update suggestion') } }
  const resetLearning = async () => { if (!confirm('Reset all owner-approved learned preferences?')) return; try { await brandVoiceApi.resetLearning(id); await loadSite(); toast.success('Learned preferences reset') } catch { toast.error('Could not reset learned preferences') } }
  const runPreview = async () => { if (!previewComment.trim()) return; setPreviewing(true); try { const res = await brandVoiceApi.preview(id, previewComment.trim()); setPreviewReply(res.data.reply) } catch { toast.error('Could not generate preview') } finally { setPreviewing(false) } }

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
            { id: 'brand-voice', label: 'Brand voice', icon: <Sparkles className="h-4 w-4" /> },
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

          {tab === 'brand-voice' && (
            <>
              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Voice profile</h3>
                <p className="mt-1 text-sm text-slate-500">Style guidance shapes replies; your Knowledge Base remains the only source for business facts.</p>
                <div className="mt-5 grid gap-4 sm:grid-cols-3">
                  <div><Label htmlFor="brand-formality">Formality</Label><Select id="brand-formality" value={site.brand_formality} onChange={(e) => setSite((s) => s ? { ...s, brand_formality: e.target.value as Site['brand_formality'] } : s)}><option value="casual">Casual</option><option value="balanced">Balanced</option><option value="formal">Formal</option></Select></div>
                  <div><Label htmlFor="brand-length">Response length</Label><Select id="brand-length" value={site.brand_response_length} onChange={(e) => setSite((s) => s ? { ...s, brand_response_length: e.target.value as Site['brand_response_length'] } : s)}><option value="short">Short</option><option value="medium">Medium</option><option value="detailed">Detailed</option></Select></div>
                  <div><Label htmlFor="brand-emoji">Emoji usage</Label><Select id="brand-emoji" value={site.brand_emoji_usage} onChange={(e) => setSite((s) => s ? { ...s, brand_emoji_usage: e.target.value as Site['brand_emoji_usage'] } : s)}><option value="never">Never</option><option value="sparingly">Sparingly</option><option value="freely">Freely</option></Select></div>
                </div>
                <div className="mt-4 space-y-4">
                  <Toggle checked={site.brand_language_switching} onChange={(v) => setSite((s) => s ? { ...s, brand_language_switching: v } : s)} label="Match a visitor's language" description="Replies can switch from the default language only when a visitor clearly uses another language." />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div><Label htmlFor="preferred-phrases">Preferred phrases</Label><Input id="preferred-phrases" value={(site.brand_preferred_phrases || []).join(', ')} onChange={(e) => setSite((s) => s ? { ...s, brand_preferred_phrases: splitPhrases(e.target.value) } : s)} placeholder="Thanks for reaching out, Happy to help" /></div>
                    <div><Label htmlFor="avoid-phrases">Phrases to avoid</Label><Input id="avoid-phrases" value={(site.brand_avoid_phrases || []).join(', ')} onChange={(e) => setSite((s) => s ? { ...s, brand_avoid_phrases: splitPhrases(e.target.value) } : s)} placeholder="Unfortunately, Dear customer" /></div>
                  </div>
                  <div><Label htmlFor="brand-guidelines">Communication guidelines</Label><Textarea id="brand-guidelines" rows={3} value={site.brand_guidelines || ''} onChange={(e) => setSite((s) => s ? { ...s, brand_guidelines: e.target.value } : s)} placeholder="Be direct, acknowledge frustration, and avoid sales language in support replies." /></div>
                  <div><Label htmlFor="industry-instructions">Industry style instructions</Label><Textarea id="industry-instructions" rows={2} value={site.brand_industry_instructions || ''} onChange={(e) => setSite((s) => s ? { ...s, brand_industry_instructions: e.target.value } : s)} placeholder="Use simple terms and avoid making compliance claims." /></div>
                  <div><Label htmlFor="escalation-preferences">Escalation wording</Label><Textarea id="escalation-preferences" rows={2} value={site.brand_escalation_preferences || ''} onChange={(e) => setSite((s) => s ? { ...s, brand_escalation_preferences: e.target.value } : s)} placeholder="For urgent issues, ask the visitor to contact support with their order details." /></div>
                </div>
                <Button onClick={handleSave} loading={saving} className="mt-5">Save voice profile</Button>
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Approved reply examples</h3>
                <p className="mt-1 text-sm text-slate-500">Examples teach writing style only. They never become factual knowledge for other replies.</p>
                <div className="mt-5 space-y-3"><Textarea value={exampleComment} onChange={(e) => setExampleComment(e.target.value)} rows={2} placeholder="Example visitor comment" /><Textarea value={exampleReply} onChange={(e) => setExampleReply(e.target.value)} rows={3} placeholder="Approved reply in your preferred voice" /><Input value={exampleCategory} onChange={(e) => setExampleCategory(e.target.value)} placeholder="Optional category, e.g. shipping" /><Button onClick={addExample} disabled={!exampleComment.trim() || !exampleReply.trim()}><Plus className="h-4 w-4" />Add example</Button></div>
                {voiceExamples.length > 0 && <ul className="mt-5 space-y-2">{voiceExamples.map((example) => <li key={example.id} className="flex gap-3 rounded-md border border-slate-200 p-3"><div className="min-w-0 flex-1"><p className="text-xs font-medium text-slate-500">{example.category || 'General'} · {example.language}</p><p className="mt-1 text-sm text-slate-700">{example.example_comment}</p><p className="mt-2 text-sm font-medium text-violet-900">{example.approved_reply}</p></div><Button variant="ghost" size="sm" aria-label="Delete example" onClick={() => deleteExample(example.id)}><Trash2 className="h-4 w-4 text-slate-400 hover:text-red-500" /></Button></li>)}</ul>}
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Preview</h3>
                <p className="mt-1 text-sm text-slate-500">Generate a one-off draft with the currently saved Brand Voice and Knowledge Base.</p>
                <Textarea className="mt-4" value={previewComment} onChange={(e) => setPreviewComment(e.target.value)} rows={2} placeholder="Write a sample visitor comment" />
                <Button className="mt-3" onClick={runPreview} loading={previewing} disabled={!previewComment.trim()}><Sparkles className="h-4 w-4" />Generate preview</Button>
                {previewReply && <p className="mt-4 rounded-md border border-violet-100 bg-violet-50 p-4 text-sm leading-6 text-violet-950">{previewReply}</p>}
              </Card>

              <Card>
                <h3 className="text-sm font-semibold text-slate-900">Learning from approved edits</h3>
                <p className="mt-1 text-sm text-slate-500">Edited AI replies create reviewable style suggestions. Nothing changes until you apply a suggestion.</p>
                <div className="mt-4"><Toggle checked={site.brand_learning_enabled} onChange={(v) => setSite((s) => s ? { ...s, brand_learning_enabled: v } : s)} label="Enable controlled learning" description="Only explicit edited-reply feedback creates suggestions." /></div>
                <Button variant="outline" className="mt-4" onClick={handleSave} loading={saving}>Save learning setting</Button>
                {site.brand_learned_preferences && Object.keys(site.brand_learned_preferences).length > 0 && <div className="mt-4 rounded-md bg-slate-50 p-3 text-xs text-slate-600">Active learned preferences: {Object.entries(site.brand_learned_preferences).map(([key, value]) => `${key}: ${value}`).join(' · ')}</div>}
                {learningCandidates.filter((candidate) => candidate.status === 'pending').length > 0 && <ul className="mt-4 space-y-2">{learningCandidates.filter((candidate) => candidate.status === 'pending').map((candidate) => <li key={candidate.id} className="rounded-md border border-slate-200 p-3"><p className="text-sm font-medium text-slate-800">Suggested {candidate.preference_key.replace('_', ' ')}: {candidate.suggested_value.value}</p><p className="mt-1 text-xs text-slate-500">{candidate.reason}</p><div className="mt-3 flex gap-2"><Button size="sm" onClick={() => resolveLearning(candidate.id, true)}>Apply</Button><Button size="sm" variant="outline" onClick={() => resolveLearning(candidate.id, false)}>Dismiss</Button></div></li>)}</ul>}
                <Button variant="ghost" className="mt-3 text-red-700 hover:bg-red-50 hover:text-red-800" onClick={resetLearning}>Reset learned preferences</Button>
              </Card>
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

function splitPhrases(value: string) {
  return value.split(',').map((phrase) => phrase.trim()).filter(Boolean).slice(0, 12)
}
