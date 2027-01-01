"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  MessageSquarePlus,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  User,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { ErrorState, LoadingState } from "@/components/common/states";

interface Citation {
  doc_id: number;
  title: string;
  category: string;
  page: number;
  section?: string;
  source_location?: string;
  snippet: string;
  score: number;
}

interface ChatMessage {
  id: number;
  role: string;
  content: string;
  citations: Citation[];
  agent_used: string;
  confidence: number;
  total_tokens?: number;
  latency_ms?: number;
  feedback?: string | null;
  created_at: string;
}

interface ConversationSummary {
  id: number;
  title: string;
  status: string;
  escalated_to?: string | null;
  message_count: number;
  updated_at: string;
}

interface ConversationDetail {
  id: number;
  title: string;
  status: string;
  escalated_to?: string | null;
  escalation_reason?: string | null;
  messages: ChatMessage[];
}

const SUGGESTED_PROMPTS = [
  "What is our SLA for critical HVAC incidents and when is approval required?",
  "What are the commercial lease renewal notice periods and CPI escalation caps?",
  "What is our maintenance spend approval threshold?",
];

function renderFormattedContent(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-bold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export default function AssistantPage() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConv, setActiveConv] = useState<ConversationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [prompt, setPrompt] = useState("");
  const [sending, setSending] = useState(false);

  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState("");
  const [escalateTo, setEscalateTo] = useState("Senior Operations Specialist");
  const [escalating, setEscalating] = useState(false);

  const loadConversations = useCallback(async (selectId?: number) => {
    try {
      const list = await apiRequest<ConversationSummary[]>("/ai/conversations");
      setConversations(list);
      const targetId = selectId ?? list[0]?.id;
      if (targetId) {
        const detail = await apiRequest<ConversationDetail>(`/ai/conversations/${targetId}`);
        setActiveConv(detail);
      } else {
        setActiveConv(null);
      }
      setError("");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load conversations");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const selectConversation = async (id: number) => {
    try {
      const detail = await apiRequest<ConversationDetail>(`/ai/conversations/${id}`);
      setActiveConv(detail);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to open conversation");
    }
  };

  const handleDeleteConversation = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    await apiRequest(`/ai/conversations/${id}`, { method: "DELETE" });
    loadConversations();
  };

  const handleFeedback = async (msgId: number, feedback: "up" | "down") => {
    await apiRequest(`/ai/messages/${msgId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ feedback }),
    });
    if (activeConv) {
      selectConversation(activeConv.id);
    }
  };

  const handleSend = async (e?: React.FormEvent, overrideText?: string) => {
    if (e) e.preventDefault();
    const message = (overrideText ?? prompt).trim();
    if (!message || sending) return;
    setSending(true);
    setPrompt("");
    try {
      const res = await apiRequest<{ conversation_id: number }>("/ai/chat", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: activeConv?.id ?? null,
          message,
        }),
      });
      await loadConversations(res.conversation_id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setSending(false);
    }
  };

  const handleEscalate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeConv || escalateReason.trim().length < 3) return;
    setEscalating(true);
    try {
      await apiRequest(`/ai/conversations/${activeConv.id}/escalate`, {
        method: "POST",
        body: JSON.stringify({ reason: escalateReason.trim(), escalate_to: escalateTo }),
      });
      setEscalateOpen(false);
      setEscalateReason("");
      await loadConversations(activeConv.id);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Escalation failed");
    } finally {
      setEscalating(false);
    }
  };

  if (loading) return <LoadingState label="Initializing Enterprise RAG Assistant..." />;
  if (error) return <ErrorState message={error} onRetry={() => loadConversations()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Enterprise AI Assistant
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Document-grounded hybrid RAG Q&A with page/section citations, prompt-injection defense, and feedback tracking.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          {activeConv && activeConv.status !== "escalated" && (
            <Button variant="outline" size="sm" onClick={() => setEscalateOpen(true)}>
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Escalate to Human
            </Button>
          )}
          <Button
            size="sm"
            onClick={() => {
              setActiveConv(null);
              setPrompt("");
            }}
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 min-h-[620px]">
        {/* History Sidebar */}
        <div className="lg:col-span-3 surface-card rounded-2xl bg-white p-4 flex flex-col">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-3 px-1">
            Conversation History ({conversations.length})
          </p>
          <div className="space-y-1.5 overflow-y-auto flex-1">
            {conversations.map((c) => (
              <div
                key={c.id}
                onClick={() => selectConversation(c.id)}
                className={`group w-full text-left rounded-xl p-3 transition-colors cursor-pointer border ${
                  activeConv?.id === c.id
                    ? "bg-blue-50/80 border-blue-200 text-blue-900"
                    : "bg-white border-transparent hover:bg-slate-50 text-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold line-clamp-1">{c.title}</p>
                  <button
                    type="button"
                    onClick={(e) => handleDeleteConversation(c.id, e)}
                    className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-rose-600 transition-opacity cursor-pointer"
                    title="Delete conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
                <div className="mt-1.5 flex items-center justify-between gap-2">
                  <Badge variant={statusVariant(c.status)} className="text-[10px]">
                    {c.status}
                  </Badge>
                  <span className="text-[11px] text-slate-400">{c.message_count} msgs</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Chat Workspace */}
        <div className="lg:col-span-9 surface-card rounded-2xl bg-white flex flex-col overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-4 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl enterprise-gradient text-white">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-bold text-slate-900">
                  {activeConv ? activeConv.title : "New Enterprise RAG Inquiry"}
                </p>
                <p className="text-xs text-slate-500">
                  Hybrid Vector + Keyword Retrieval • Strict Grounded Citations
                </p>
              </div>
            </div>
            {activeConv && (
              <Badge variant={statusVariant(activeConv.status)}>
                {activeConv.status === "escalated"
                  ? `Escalated → ${activeConv.escalated_to}`
                  : activeConv.status}
              </Badge>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-6 space-y-5 max-h-[480px]">
            {!activeConv || activeConv.messages.length === 0 ? (
              <div className="py-10 text-center max-w-xl mx-auto">
                <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                  <Bot className="h-7 w-7" />
                </div>
                <h2 className="text-lg font-bold text-slate-900">
                  Ask anything about your indexed business documents
                </h2>
                <p className="mt-1.5 text-sm text-slate-500">
                  Answers are grounded strictly in your organization’s uploaded PDF, DOCX, TXT, CSV, and XLSX files with exact citations.
                </p>
                <div className="mt-6 space-y-2 text-left">
                  {SUGGESTED_PROMPTS.map((sp) => (
                    <button
                      key={sp}
                      type="button"
                      onClick={() => handleSend(undefined, sp)}
                      className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm font-medium text-slate-700 hover:border-blue-300 hover:bg-blue-50/50 hover:text-blue-800 transition-colors cursor-pointer"
                    >
                      {sp}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              activeConv.messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex gap-3 ${m.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  {m.role !== "user" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 border border-indigo-100 mt-0.5">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}
                  <div
                    className={`max-w-[82%] rounded-2xl px-4 py-3.5 text-sm leading-relaxed ${
                      m.role === "user"
                        ? "enterprise-gradient text-white shadow-sm"
                        : m.role === "system"
                        ? "bg-amber-50 border border-amber-200 text-amber-900"
                        : "bg-slate-50 border border-slate-200/80 text-slate-800"
                    }`}
                  >
                    {m.role === "assistant" && (
                      <div className="mb-2 flex flex-wrap items-center gap-2">
                        <Badge variant="indigo">{m.agent_used}</Badge>
                        <span className="text-[11px] font-semibold text-slate-400">
                          Confidence {Math.round(m.confidence * 100)}%
                        </span>
                        {m.latency_ms ? (
                          <span className="text-[11px] text-slate-400">• {m.latency_ms}ms</span>
                        ) : null}
                        {m.total_tokens ? (
                          <span className="text-[11px] text-slate-400">• {m.total_tokens} tokens</span>
                        ) : null}
                      </div>
                    )}
                    <div className="whitespace-pre-line">{renderFormattedContent(m.content)}</div>

                    {m.citations && m.citations.length > 0 && (
                      <div className="mt-3.5 pt-3 border-t border-slate-200/80 space-y-2">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                          <BookOpen className="h-3.5 w-3.5 text-blue-600" />
                          Verified Source Citations ({m.citations.length})
                        </p>
                        {m.citations.map((cit, idx) => (
                          <div key={idx} className="rounded-xl bg-white border border-slate-200/80 p-2.5 text-xs">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-slate-900">{cit.title}</span>
                              <Badge variant="default">
                                {cit.source_location || `Page ${cit.page}`} • {Math.round(cit.score * 100)}%
                              </Badge>
                            </div>
                            <p className="mt-1 text-slate-600 line-clamp-2">“{cit.snippet}”</p>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="mt-2.5 flex items-center justify-between gap-2">
                      <p className={`text-[10px] ${m.role === "user" ? "text-blue-100" : "text-slate-400"}`}>
                        {formatDateTime(m.created_at)}
                      </p>
                      {m.role === "assistant" && (
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => handleFeedback(m.id, "up")}
                            className={`rounded-md p-1 transition-colors cursor-pointer ${
                              m.feedback === "up"
                                ? "bg-emerald-100 text-emerald-700"
                                : "text-slate-400 hover:bg-slate-200/70 hover:text-slate-700"
                            }`}
                            title="Helpful answer"
                          >
                            <ThumbsUp className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleFeedback(m.id, "down")}
                            className={`rounded-md p-1 transition-colors cursor-pointer ${
                              m.feedback === "down"
                                ? "bg-rose-100 text-rose-700"
                                : "text-slate-400 hover:bg-slate-200/70 hover:text-slate-700"
                            }`}
                            title="Needs improvement"
                          >
                            <ThumbsDown className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                  {m.role === "user" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600 border border-blue-100 mt-0.5">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleSend} className="border-t border-slate-100 p-4 bg-white flex items-center gap-3">
            <Input
              placeholder="Ask about lease clauses, HVAC SLAs, financial spreadsheets, or compliance policies..."
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              disabled={sending}
            />
            <Button type="submit" disabled={sending || !prompt.trim()}>
              <Send className="h-4 w-4" />
              {sending ? "Thinking..." : "Send"}
            </Button>
          </form>
        </div>
      </div>

      {/* Human Escalation Dialog */}
      <Dialog
        open={escalateOpen}
        onClose={() => setEscalateOpen(false)}
        title="Escalate Conversation to Human Specialist"
        description="Routes this thread and logs an item in the Approval Centre for specialist review."
      >
        <form onSubmit={handleEscalate} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Escalate To</label>
            <Input value={escalateTo} onChange={(e) => setEscalateTo(e.target.value)} required />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Escalation Reason *</label>
            <Textarea
              placeholder="Describe why human review is required..."
              value={escalateReason}
              onChange={(e) => setEscalateReason(e.target.value)}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setEscalateOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={escalating}>
              {escalating ? "Escalating..." : "Confirm Escalation"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
