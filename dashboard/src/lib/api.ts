import axios from 'axios'

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
})

// Attach token to every request
api.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('cm_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
  }
  return config
})

// ─── Auth ────────────────────────────────────────────────────────────────────
export const authApi = {
  register: (email: string, password: string, full_name?: string) =>
    api.post('/auth/register', { email, password, full_name }),

  login: (email: string, password: string) =>
    api.post('/auth/login', { email, password }),

  me: () => api.get('/auth/me'),

  updateProfile: (data: { full_name?: string; manual_comment_handling_seconds?: number }) => api.patch('/auth/me', data),

  changePassword: (current_password: string, new_password: string) =>
    api.post('/auth/change-password', { current_password, new_password }),

  forgotPassword: (email: string) =>
    api.post('/auth/forgot-password', { email }),

  resetPassword: (token: string, new_password: string) =>
    api.post('/auth/reset-password', { token, new_password }),

  verifyEmail: (token: string) => api.post('/auth/verify-email', { token }),

  resendVerification: () => api.post('/auth/resend-verification'),

  onboarding: () => api.get('/auth/onboarding'),
}

// ─── Sites ───────────────────────────────────────────────────────────────────
export const sitesApi = {
  list: () => api.get('/sites'),

  get: (id: string) => api.get(`/sites/${id}`),

  create: (data: {
    name: string
    domain: string
    tone?: string
    language?: string
    custom_instructions?: string
    auto_reply?: boolean
    auto_approve?: boolean
    auto_spam?: boolean
    automation_mode?: 'manual_only' | 'suggest_replies' | 'safe_auto_reply'
    automation_confidence_threshold?: number
    automation_allowed_intents?: string[]
    automation_allowed_sentiments?: string[]
    automation_escalate_complaints?: boolean
    automation_notify_owner?: boolean
  }) => api.post('/sites', data),

  update: (id: string, data: Record<string, unknown>) =>
    api.patch(`/sites/${id}`, data),

  regenerateKey: (id: string) =>
    api.post(`/sites/${id}/regenerate-key`),

  regenerateWidgetKey: (id: string) =>
    api.post(`/sites/${id}/regenerate-widget-key`),

  getEmbed: (id: string) => api.get(`/sites/${id}/embed`),

  testConnection: (id: string, api_key: string) =>
    api.post(`/sites/${id}/test-connection`, { api_key }),
}

// ─── Comments ────────────────────────────────────────────────────────────────
export const commentsApi = {
  list: (siteId: string, params?: { status?: string; risk?: 'high'; intent?: string; sentiment?: string; page?: number; limit?: number }) =>
    api.get(`/sites/${siteId}/comments`, { params }),

  stats: (siteId: string) =>
    api.get(`/sites/${siteId}/stats`),

  moderate: (siteId: string, commentId: string, data: { action: string; ai_reply?: string }) =>
    api.patch(`/sites/${siteId}/comments/${commentId}`, data),

  feedback: (siteId: string, commentId: string, data: { rating: number; corrected_status?: string; corrected_intent?: string; corrected_reply?: string; note?: string }) =>
    api.post(`/sites/${siteId}/comments/${commentId}/feedback`, data),

  usage: () =>
    api.get('/usage'),

  insights: () =>
    api.get('/insights'),

  siteInsights: (siteId: string) =>
    api.get(`/sites/${siteId}/insights`),
}

// ─── Billing / Crypto Checkout ─────────────────────────────────────────────
export const billingApi = {
  checkout: (data: {
    plan: string
    billing_cycle: 'monthly' | 'annual'
    currency: 'USDT' | 'TRX'
    network: 'TRC20'
  }) => api.post('/billing/checkout', data),

  payments: () => api.get('/billing/payments'),

  submitTx: (paymentId: string, data: { tx_hash: string; note?: string }) =>
    api.post(`/billing/payments/${paymentId}/submit`, data),

  startTrial: (plan: string) =>
    api.post('/billing/trial', { plan }),
}

// ─── Customer feedback ──────────────────────────────────────────────────────
export const feedbackApi = {
  create: (data: { rating: number; message?: string }) => api.post('/feedback', data),
}

export const leadsApi = {
  list: (params?: { priority?: string; status?: string; lead_type?: string }) => api.get('/leads', { params }),
  update: (id: string, data: { status?: string; follow_up_notes?: string }) => api.patch(`/leads/${id}`, data),
}

export const knowledgeGapsApi = {
  list: (params?: { status?: string; priority?: string }) => api.get('/knowledge-gaps', { params }),
  update: (id: string, data: { status?: string; suggested_knowledge?: string }) => api.patch(`/knowledge-gaps/${id}`, data),
  approve: (id: string, suggested_knowledge: string) => api.post(`/knowledge-gaps/${id}/approve`, { suggested_knowledge }),
}
export const brandVoiceApi = {
  examples: (siteId: string) => api.get(`/sites/${siteId}/brand-voice/examples`),
  addExample: (siteId: string, data: { example_comment: string; approved_reply: string; category?: string; language: string; is_active: boolean }) => api.post(`/sites/${siteId}/brand-voice/examples`, data),
  deleteExample: (siteId: string, exampleId: string) => api.delete(`/sites/${siteId}/brand-voice/examples/${exampleId}`),
  learning: (siteId: string) => api.get(`/sites/${siteId}/brand-voice/learning`),
  resolveLearning: (siteId: string, candidateId: string, apply: boolean) => api.post(`/sites/${siteId}/brand-voice/learning/${candidateId}`, { apply }),
  resetLearning: (siteId: string) => api.post(`/sites/${siteId}/brand-voice/learning/reset`),
  preview: (siteId: string, comment: string) => api.post(`/sites/${siteId}/brand-voice/preview`, { comment }),
}
export const conversationIntelligenceApi = {
  get: (days: 7 | 30 | 90) => api.get('/conversation-intelligence', { params: { days } }),
  update: (insightId: string, status: 'new' | 'viewed' | 'actioned' | 'dismissed') => api.patch(`/conversation-intelligence/${insightId}`, { status }),
}
export const businessImpactApi = {
  get: (days: 7 | 30 | 90) => api.get('/business-impact', { params: { days } }),
}
export const inboxApi = { list: (params?: Record<string,string|number|undefined>) => api.get('/inbox/comments',{params}), update:(id:string,data:{workflow_status?:string;internal_note?:string})=>api.patch(`/inbox/comments/${id}`,data), bulk:(comment_ids:string[],workflow_status:string)=>api.post('/inbox/comments/bulk',{comment_ids,workflow_status}) }

// ─── Platform admin ─────────────────────────────────────────────────────────
export const adminApi = {
  overview: () => api.get('/admin/overview'),
  users: (search?: string) => api.get('/admin/users', { params: { search } }),
  updateUser: (userId: string, data: { plan?: string; is_active?: boolean }) =>
    api.patch(`/admin/users/${userId}`, data),
  sites: () => api.get('/admin/sites'),
  payments: () => api.get('/admin/payments'),
  confirmPayment: (paymentId: string) => api.post(`/admin/payments/${paymentId}/confirm`),
  feedback: () => api.get('/admin/feedback'),
}

// ─── Knowledge Base ──────────────────────────────────────────────────────────
export const knowledgeApi = {
  list: (siteId: string) =>
    api.get(`/sites/${siteId}/knowledge`),

  add: (siteId: string, content: string, source_name?: string) =>
    api.post(`/sites/${siteId}/knowledge`, { content, source_name }),

  upload: (siteId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/sites/${siteId}/knowledge/upload`, form)
  },

  delete: (siteId: string, chunkId: string) =>
    api.delete(`/sites/${siteId}/knowledge/${chunkId}`),

  clear: (siteId: string) =>
    api.delete(`/sites/${siteId}/knowledge`),
}

// ─── Google Search Console ──────────────────────────────────────────────────
export const searchConsoleApi = {
  status: (siteId: string) => api.get(`/sites/${siteId}/search-console`),
  authorize: (siteId: string) => api.get(`/sites/${siteId}/search-console/authorize`),
  selectProperty: (siteId: string, property_url: string) =>
    api.post(`/sites/${siteId}/search-console/property`, { property_url }),
  disconnect: (siteId: string) => api.delete(`/sites/${siteId}/search-console`),
}

// ─── Shopify ─────────────────────────────────────────────────────────────────
export const shopifyApi = {
  status: (siteId: string) => api.get(`/sites/${siteId}/shopify`),
  authorize: (siteId: string, shop: string) => api.post(`/sites/${siteId}/shopify/authorize`, { shop }),
  sync: (siteId: string) => api.post(`/sites/${siteId}/shopify/sync`),
  disconnect: (siteId: string) => api.delete(`/sites/${siteId}/shopify`),
}
