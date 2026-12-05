'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { BriefcaseBusiness, ExternalLink } from 'lucide-react'
import { leadsApi } from '@/lib/api'
import { PageHeader } from '@/components/layout/page-header'
import { Badge } from '@/components/ui/badge'
import { EmptyState } from '@/components/ui/empty-state'
import { Spinner } from '@/components/ui/spinner'
import { Select } from '@/components/ui/input'
import { toast } from 'sonner'

type Lead = { id: string; site_id: string; site_name: string; comment_id: string; source_comment: string; lead_type: string; priority: string; status: string; summary: string; extracted_data?: Record<string, string>; recommended_action?: string; created_at: string }
const statuses = ['new', 'contacted', 'qualified', 'converted', 'lost', 'dismissed']

export default function LeadsPage() {
  const [leads, setLeads] = useState<Lead[]>([])
  const [loading, setLoading] = useState(true)
  const [priority, setPriority] = useState('')
  const [status, setStatus] = useState('')
  const [leadType, setLeadType] = useState('')

  const load = async () => { setLoading(true); try { const res = await leadsApi.list({ priority: priority || undefined, status: status || undefined, lead_type: leadType || undefined }); setLeads(res.data) } catch { toast.error('Could not load sales opportunities') } finally { setLoading(false) } }
  useEffect(() => { void load() }, [priority, status, leadType])
  const update = async (lead: Lead, next: string) => { try { const res = await leadsApi.update(lead.id, { status: next }); setLeads((items) => items.map((item) => item.id === lead.id ? res.data : item)); toast.success('Lead updated') } catch { toast.error('Could not update lead') } }

  return <><PageHeader title="Sales opportunities" description="Commercial intent detected in your website comments." /><div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8"><div className="mb-6 flex flex-wrap gap-2"><Select value={priority} onChange={(e) => setPriority(e.target.value)} className="w-36"><option value="">All priority</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></Select><Select value={status} onChange={(e) => setStatus(e.target.value)} className="w-40"><option value="">All status</option>{statuses.map((item) => <option key={item}>{item}</option>)}</Select><Select value={leadType} onChange={(e) => setLeadType(e.target.value)} className="w-48"><option value="">All lead types</option><option value="purchase">Purchase</option><option value="quotation_request">Quotation request</option><option value="wholesale">Wholesale</option><option value="product_interest">Product interest</option><option value="pricing_interest">Pricing interest</option><option value="contact_request">Contact request</option></Select></div>{loading ? <Spinner label="Loading opportunities…" /> : !leads.length ? <EmptyState icon={BriefcaseBusiness} title="No sales opportunities yet" description="Commercial questions and buying intent will appear here." /> : <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white"><table className="w-full min-w-[900px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-4 py-3">Opportunity</th><th className="px-4 py-3">Priority</th><th className="px-4 py-3">Source</th><th className="px-4 py-3">Next action</th><th className="px-4 py-3">Status</th></tr></thead><tbody className="divide-y divide-slate-100">{leads.map((lead) => <tr key={lead.id}><td className="max-w-sm px-4 py-3"><p className="font-medium text-slate-900">{lead.summary}</p><p className="mt-1 line-clamp-2 text-xs text-slate-500">{lead.source_comment}</p><p className="mt-1 text-xs text-violet-600">{lead.lead_type.replace('_', ' ')}</p></td><td className="px-4 py-3"><Badge variant={lead.priority === 'high' ? 'danger' : lead.priority === 'medium' ? 'warning' : 'neutral'}>{lead.priority}</Badge></td><td className="px-4 py-3"><p className="text-slate-700">{lead.site_name}</p><Link href={`/dashboard/sites/${lead.site_id}/comments`} className="mt-1 inline-flex items-center gap-1 text-xs text-violet-700 hover:underline">View comment <ExternalLink className="h-3 w-3" /></Link></td><td className="max-w-xs px-4 py-3 text-xs text-slate-600">{lead.recommended_action || 'Review the comment and follow up.'}</td><td className="px-4 py-3"><Select value={lead.status} onChange={(e) => update(lead, e.target.value)} className="w-32 capitalize">{statuses.map((item) => <option key={item}>{item}</option>)}</Select></td></tr>)}</tbody></table></div>}</div></>
}
