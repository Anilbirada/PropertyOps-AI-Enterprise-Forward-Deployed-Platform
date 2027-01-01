"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  HardDrive,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatBytes, formatDateTime } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PaginationControls,
  StatCard,
} from "@/components/common/states";

interface DocItem {
  id: number;
  title: string;
  filename: string;
  file_type: string;
  mime_type: string;
  file_size: number;
  version: number;
  category: string;
  status: string;
  chunk_count: number;
  uploaded_by: string;
  summary: string;
  embedding_model: string;
  embedding_dimensions: number;
  processing_error: string;
  created_at: string;
}

interface KnowledgeStats {
  total_documents: number;
  processed_documents: number;
  processing_documents: number;
  failed_documents: number;
  storage_bytes: number;
  total_chunks: number;
}

interface SearchHit {
  doc_id: number;
  title: string;
  file_type: string;
  category: string;
  page: number;
  section: string;
  source_location: string;
  snippet: string;
  semantic_score: number;
  keyword_score: number;
  score: number;
}

interface DocDetailResponse {
  document: DocItem;
  chunks: Array<{
    id: number;
    chunk_index: number;
    page_number: number;
    section_title: string;
    source_location: string;
    token_count: number;
    content: string;
  }>;
}

const ALLOWED_EXTS = ["pdf", "docx", "txt", "csv", "xlsx"];

export default function KnowledgeBasePage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("knowledge.manage");

  const [stats, setStats] = useState<KnowledgeStats | null>(null);
  const [docs, setDocs] = useState<{ items: DocItem[]; total: number; page: number; total_pages: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [fileType, setFileType] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);

  const [ragQuery, setRagQuery] = useState("");
  const [ragMode, setRagMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [ragHits, setRagHits] = useState<SearchHit[] | null>(null);
  const [searching, setSearching] = useState(false);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadCategory, setUploadCategory] = useState("SOP & Operations");
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState("");
  const [uploadError, setUploadError] = useState("");

  const [detail, setDetail] = useState<DocDetailResponse | null>(null);
  const [reprocessingId, setReprocessingId] = useState<number | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "8" });
      if (search.trim()) params.set("search", search.trim());
      if (category !== "all") params.set("category", category);
      if (fileType !== "all") params.set("file_type", fileType);
      if (statusFilter !== "all") params.set("status", statusFilter);

      const [sRes, dRes] = await Promise.all([
        apiRequest<KnowledgeStats>("/knowledge/stats"),
        apiRequest<{ items: DocItem[]; total: number; page: number; total_pages: number }>(
          `/knowledge/documents?${params.toString()}`
        ),
      ]);
      setStats(sRes);
      setDocs(dRes);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load Knowledge Base");
    } finally {
      setLoading(false);
    }
  }, [page, search, category, fileType, statusFilter]);

  useEffect(() => {
    const t = setTimeout(loadData, 200);
    return () => clearTimeout(t);
  }, [loadData]);

  const addCandidateFiles = (list: FileList | null) => {
    if (!list) return;
    setUploadError("");
    const valid: File[] = [];
    for (const f of Array.from(list)) {
      const ext = f.name.split(".").pop()?.toLowerCase() || "";
      if (!ALLOWED_EXTS.includes(ext)) {
        setUploadError(`Unsupported file '${f.name}'. Allowed: PDF, DOCX, TXT, CSV, XLSX.`);
        continue;
      }
      if (f.size > 25 * 1024 * 1024) {
        setUploadError(`File '${f.name}' exceeds 25 MB limit.`);
        continue;
      }
      valid.push(f);
    }
    setUploadFiles((prev) => [...prev, ...valid]);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    setUploadError("");
    if (uploadFiles.length === 0) {
      setUploadError("Select or drop at least one PDF, DOCX, TXT, CSV, or XLSX file.");
      return;
    }
    setUploading(true);
    try {
      for (let i = 0; i < uploadFiles.length; i++) {
        const file = uploadFiles[i];
        setUploadProgress(`Processing ${i + 1} of ${uploadFiles.length}: ${file.name}...`);
        const fd = new FormData();
        fd.append("file", file);
        fd.append("category", uploadCategory);
        await apiRequest("/knowledge/documents", { method: "POST", body: fd });
      }
      setUploadOpen(false);
      setUploadFiles([]);
      setUploadProgress("");
      loadData();
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleRagSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (ragQuery.trim().length < 2) return;
    setSearching(true);
    try {
      const res = await apiRequest<{ results: SearchHit[] }>(
        `/knowledge/search?query=${encodeURIComponent(ragQuery.trim())}&mode=${ragMode}`
      );
      setRagHits(res.results);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  };

  const handleInspect = async (docId: number) => {
    try {
      const res = await apiRequest<DocDetailResponse>(`/knowledge/documents/${docId}`);
      setDetail(res);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to inspect document");
    }
  };

  const handleReprocess = async (doc: DocItem) => {
    setReprocessingId(doc.id);
    try {
      await apiRequest(`/knowledge/documents/${doc.id}/reprocess`, { method: "POST" });
      loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Reprocess failed");
    } finally {
      setReprocessingId(null);
    }
  };

  const handleDelete = async (doc: DocItem) => {
    if (!window.confirm(`Delete "${doc.title}" (v${doc.version}) and all its vector chunks?`)) return;
    try {
      await apiRequest(`/knowledge/documents/${doc.id}`, { method: "DELETE" });
      loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Enterprise Knowledge Base
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Multi-format document ingestion (PDF, DOCX, TXT, CSV, XLSX), 384-dim vector indexing, and hybrid RAG retrieval.
          </p>
        </div>
        {canManage && (
          <Button onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" />
            Upload Documents
          </Button>
        )}
      </div>

      {/* A. Knowledge Base Dashboard KPIs */}
      {stats && (
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
          <StatCard title="Total Documents" value={stats.total_documents} subtitle={`${stats.total_chunks} vector chunks`} icon={BookOpen} accent="blue" />
          <StatCard title="Processed" value={stats.processed_documents} subtitle="Indexed & searchable" icon={CheckCircle2} accent="emerald" />
          <StatCard title="Processing" value={stats.processing_documents} subtitle="Active ingestion jobs" icon={Clock} accent="amber" />
          <StatCard title="Failed" value={stats.failed_documents} subtitle="Retryable errors" icon={AlertTriangle} accent="rose" />
          <StatCard title="Storage Usage" value={formatBytes(stats.storage_bytes)} subtitle="Isolated tenant vault" icon={HardDrive} accent="indigo" />
        </div>
      )}

      {/* Hybrid / Semantic / Keyword Retrieval Panel */}
      <div className="surface-card rounded-2xl bg-gradient-to-br from-blue-50/70 via-white to-indigo-50/60 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-blue-600" />
            <h2 className="text-sm font-bold text-slate-900">
              Enterprise Hybrid RAG Retrieval & Reranking
            </h2>
          </div>
          <Select
            className="w-40 h-8 text-xs bg-white"
            value={ragMode}
            onChange={(e) => setRagMode(e.target.value as "hybrid" | "semantic" | "keyword")}
          >
            <option value="hybrid">Hybrid (Recommended)</option>
            <option value="semantic">Semantic Vector</option>
            <option value="keyword">Keyword BM25/TF-IDF</option>
          </Select>
        </div>
        <form onSubmit={handleRagSearch} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <Input
              className="pl-10 bg-white"
              placeholder="Search indexed policies, leases, spreadsheets, or manuals..."
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={searching || ragQuery.trim().length < 2}>
            {searching ? "Retrieving..." : "Search Knowledge"}
          </Button>
        </form>

        {ragHits !== null && (
          <div className="mt-4 space-y-2.5">
            {ragHits.length === 0 ? (
              <p className="text-xs font-medium text-slate-500">
                No indexed passages met the relevance threshold for “{ragQuery}”.
              </p>
            ) : (
              ragHits.map((hit, i) => (
                <div key={i} className="rounded-xl border border-blue-100 bg-white p-3.5 text-sm shadow-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{hit.title}</span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="default">{hit.source_location}</Badge>
                      <Badge variant="indigo">Score {Math.round(hit.score * 100)}%</Badge>
                    </div>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">{hit.snippet}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* C. Document Library Filters */}
      <div className="surface-card rounded-2xl p-4 flex flex-col lg:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <Input
            className="pl-10"
            placeholder="Filter library by document title, filename, or summary..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <Select className="lg:w-36" value={fileType} onChange={(e) => { setFileType(e.target.value); setPage(1); }}>
          <option value="all">All Types</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
          <option value="txt">TXT</option>
          <option value="csv">CSV</option>
          <option value="xlsx">XLSX</option>
        </Select>
        <Select className="lg:w-36" value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
          <option value="all">All Statuses</option>
          <option value="indexed">Indexed</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
        </Select>
        <Select className="lg:w-48" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="all">All Categories</option>
          <option value="SOP & Operations">SOP & Operations</option>
          <option value="Lease Agreements">Lease Agreements</option>
          <option value="Maintenance Manuals">Maintenance Manuals</option>
          <option value="Compliance">Compliance</option>
          <option value="Financial Reports">Financial Reports</option>
        </Select>
      </div>

      {/* Documents Table */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        {loading ? (
          <LoadingState label="Loading indexed document library..." />
        ) : error ? (
          <div className="p-6">
            <ErrorState message={error} onRetry={loadData} />
          </div>
        ) : !docs || docs.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No matching documents"
              description="Upload PDF, DOCX, TXT, CSV, or XLSX files to power grounded RAG answers."
              action={canManage ? <Button onClick={() => setUploadOpen(true)}>Upload Documents</Button> : undefined}
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Document</th>
                    <th className="px-5 py-3.5">Type / Version</th>
                    <th className="px-5 py-3.5">Chunks / Model</th>
                    <th className="px-5 py-3.5">Status</th>
                    <th className="px-5 py-3.5">Uploaded</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {docs.items.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50/60">
                      <td className="px-5 py-4">
                        <div className="flex items-start gap-3">
                          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
                            <FileText className="h-4 w-4" />
                          </div>
                          <div>
                            <p className="font-bold text-slate-900">{d.title}</p>
                            <p className="text-xs text-slate-500">
                              {d.filename} • {formatBytes(d.file_size)} • {d.category}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant="default" className="uppercase">{d.file_type}</Badge>
                        <span className="ml-1.5 text-xs font-semibold text-slate-500">v{d.version}</span>
                      </td>
                      <td className="px-5 py-4">
                        <p className="font-bold text-slate-800">
                          {d.chunk_count} {d.chunk_count === 1 ? "chunk" : "chunks"}
                        </p>
                        <p className="text-[11px] text-slate-400">
                          {d.embedding_model} ({d.embedding_dimensions}d)
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant={statusVariant(d.status)}>{d.status}</Badge>
                      </td>
                      <td className="px-5 py-4 text-xs text-slate-500">
                        {d.uploaded_by}
                        <p>{formatDateTime(d.created_at)}</p>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex items-center justify-end gap-1">
                          <Button variant="ghost" size="icon" title="View Details" onClick={() => handleInspect(d.id)}>
                            <Eye className="h-4 w-4" />
                          </Button>
                          {canManage && (
                            <>
                              <Button
                                variant="ghost"
                                size="icon"
                                title="Reprocess & Re-embed"
                                disabled={reprocessingId === d.id}
                                onClick={() => handleReprocess(d)}
                              >
                                <RefreshCw className={`h-4 w-4 ${reprocessingId === d.id ? "animate-spin" : ""}`} />
                              </Button>
                              <Button
                                variant="ghost"
                                size="icon"
                                className="text-rose-600 hover:bg-rose-50"
                                onClick={() => handleDelete(d)}
                                title="Delete document"
                              >
                                <Trash2 className="h-4 w-4" />
                              </Button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationControls
              page={docs.page}
              totalPages={docs.total_pages}
              total={docs.total}
              onPageChange={setPage}
            />
          </>
        )}
      </div>

      {/* B. Drag-and-Drop Multi-File Upload Dialog */}
      <Dialog
        open={uploadOpen}
        onClose={() => { setUploadOpen(false); setUploadFiles([]); setUploadError(""); }}
        title="Upload Enterprise Documents"
        description="Supports PDF, DOCX, TXT, CSV, and XLSX up to 25 MB each. Duplicate content is automatically detected."
      >
        <form onSubmit={handleUpload} className="space-y-4">
          {uploadError && (
            <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700">
              {uploadError}
            </p>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Category</label>
            <Select value={uploadCategory} onChange={(e) => setUploadCategory(e.target.value)}>
              <option value="SOP & Operations">SOP & Operations</option>
              <option value="Lease Agreements">Lease Agreements</option>
              <option value="Maintenance Manuals">Maintenance Manuals</option>
              <option value="Compliance">Compliance</option>
              <option value="Financial Reports">Financial Reports</option>
            </Select>
          </div>
          <div
            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              addCandidateFiles(e.dataTransfer.files);
            }}
            className={`rounded-2xl border-2 border-dashed p-6 text-center transition-colors ${
              dragActive ? "border-blue-500 bg-blue-50/70" : "border-slate-200 bg-slate-50/60"
            }`}
          >
            <Upload className="mx-auto h-7 w-7 text-blue-600 mb-2" />
            <p className="text-sm font-bold text-slate-800">
              Drag & drop files here, or browse below
            </p>
            <p className="text-xs text-slate-500 mt-1">
              PDF, DOCX, TXT, CSV, XLSX (multiple files supported)
            </p>
            <Input
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.csv,.xlsx"
              className="mt-3 bg-white"
              onChange={(e) => addCandidateFiles(e.target.files)}
            />
          </div>

          {uploadFiles.length > 0 && (
            <div className="space-y-1.5 max-h-36 overflow-y-auto">
              {uploadFiles.map((f, idx) => (
                <div key={idx} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-1.5 text-xs">
                  <span className="font-semibold text-slate-800 truncate">{f.name}</span>
                  <span className="text-slate-400 shrink-0 ml-2">{formatBytes(f.size)}</span>
                </div>
              ))}
            </div>
          )}

          {uploadProgress && (
            <p className="text-xs font-semibold text-blue-700 bg-blue-50 rounded-lg px-3 py-2">
              {uploadProgress}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setUploadOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={uploading || uploadFiles.length === 0}>
              {uploading ? "Processing..." : `Upload & Index (${uploadFiles.length})`}
            </Button>
          </div>
        </form>
      </Dialog>

      {/* Document Details Modal */}
      <Dialog
        open={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail?.document.title || "Document Details"}
        description={
          detail
            ? `${detail.document.filename} • v${detail.document.version} • ${detail.document.embedding_model} (${detail.document.embedding_dimensions}d)`
            : ""
        }
        maxWidthClass="max-w-2xl"
      >
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Badge variant={statusVariant(detail.document.status)}>{detail.document.status}</Badge>
              <Badge variant="indigo">{detail.document.category}</Badge>
              <Badge variant="default">{detail.document.chunk_count} indexed chunks</Badge>
            </div>
            <div className="space-y-2.5 max-h-80 overflow-y-auto">
              {detail.chunks.map((c) => (
                <div key={c.id} className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="font-bold text-slate-800">
                      Chunk #{c.chunk_index + 1} • {c.source_location}
                    </span>
                    <span className="text-slate-400">{c.token_count} tokens</span>
                  </div>
                  <p className="text-slate-600 leading-relaxed">{c.content}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Dialog>
    </div>
  );
}
