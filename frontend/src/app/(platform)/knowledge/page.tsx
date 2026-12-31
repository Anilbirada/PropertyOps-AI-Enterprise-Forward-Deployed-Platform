"use client";

import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, FileText, Search, Sparkles, Trash2, Upload } from "lucide-react";
import { apiRequest } from "@/lib/api";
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
} from "@/components/common/states";

interface DocItem {
  id: number;
  title: string;
  filename: string;
  file_type: string;
  file_size: number;
  category: string;
  status: string;
  chunk_count: number;
  uploaded_by: string;
  summary: string;
  created_at: string;
}

interface SearchHit {
  doc_id: number;
  title: string;
  category: string;
  page: number;
  snippet: string;
  score: number;
}

export default function KnowledgeBasePage() {
  const [docs, setDocs] = useState<{ items: DocItem[]; total: number; page: number; total_pages: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [category, setCategory] = useState("all");
  const [page, setPage] = useState(1);

  const [ragQuery, setRagQuery] = useState("");
  const [ragHits, setRagHits] = useState<SearchHit[] | null>(null);
  const [searching, setSearching] = useState(false);

  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadCategory, setUploadCategory] = useState("SOP & Operations");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "8" });
      if (category !== "all") params.set("category", category);
      const res = await apiRequest<{ items: DocItem[]; total: number; page: number; total_pages: number }>(
        `/knowledge/documents?${params.toString()}`
      );
      setDocs(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load Knowledge Base");
    } finally {
      setLoading(false);
    }
  }, [page, category]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    setUploadError("");
    if (!uploadFile) {
      setUploadError("Please select a PDF, TXT, or Markdown file to ingest.");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", uploadFile);
      if (uploadTitle.trim()) fd.append("title", uploadTitle.trim());
      fd.append("category", uploadCategory);
      await apiRequest("/knowledge/documents", { method: "POST", body: fd });
      setUploadOpen(false);
      setUploadTitle("");
      setUploadFile(null);
      loadDocs();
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
        `/knowledge/search?query=${encodeURIComponent(ragQuery.trim())}`
      );
      setRagHits(res.results);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  };

  const handleDelete = async (doc: DocItem) => {
    if (!window.confirm(`Delete "${doc.title}" and its RAG index chunks?`)) return;
    try {
      await apiRequest(`/knowledge/documents/${doc.id}`, { method: "DELETE" });
      loadDocs();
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
            Upload PDFs, leases, and SOPs for automatic chunking, indexing, and RAG retrieval.
          </p>
        </div>
        <Button onClick={() => setUploadOpen(true)}>
          <Upload className="h-4 w-4" />
          Upload Document
        </Button>
      </div>

      {/* Live RAG Semantic Retrieval Panel */}
      <div className="surface-card rounded-2xl bg-gradient-to-br from-blue-50/70 via-white to-indigo-50/60 p-6">
        <div className="flex items-center gap-2 mb-3">
          <Sparkles className="h-4 w-4 text-blue-600" />
          <h2 className="text-sm font-bold text-slate-900">
            Live RAG Passage Retrieval Test
          </h2>
        </div>
        <form onSubmit={handleRagSearch} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <Input
              className="pl-10 bg-white"
              placeholder="Search across all indexed chunks (e.g., 180 days lease renewal, 4-hour HVAC SLA)..."
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={searching || ragQuery.trim().length < 2}>
            {searching ? "Searching..." : "Retrieve Passages"}
          </Button>
        </form>

        {ragHits !== null && (
          <div className="mt-4 space-y-2.5">
            {ragHits.length === 0 ? (
              <p className="text-xs font-medium text-slate-500">
                No matching passages found for “{ragQuery}”.
              </p>
            ) : (
              ragHits.map((hit, i) => (
                <div
                  key={i}
                  className="rounded-xl border border-blue-100 bg-white p-3.5 text-sm shadow-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{hit.title}</span>
                    <Badge variant="indigo">
                      Page {hit.page} • Relevance {Math.round(hit.score * 100)}%
                    </Badge>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600 leading-relaxed">
                    {hit.snippet}
                  </p>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* Category Filter */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-800">
          <BookOpen className="h-4 w-4 text-blue-600" />
          Indexed Enterprise Documents
        </div>
        <Select
          className="w-56"
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setPage(1);
          }}
        >
          <option value="all">All Categories</option>
          <option value="SOP & Operations">SOP & Operations</option>
          <option value="Lease Agreements">Lease Agreements</option>
          <option value="Maintenance Manuals">Maintenance Manuals</option>
          <option value="Compliance">Compliance</option>
        </Select>
      </div>

      {/* Documents Table */}
      <div className="surface-card rounded-2xl bg-white overflow-hidden">
        {loading ? (
          <LoadingState label="Loading indexed documents..." />
        ) : error ? (
          <div className="p-6">
            <ErrorState message={error} onRetry={loadDocs} />
          </div>
        ) : !docs || docs.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              title="No documents indexed"
              description="Upload a PDF, TXT, or Markdown policy document to power your AI Assistant."
              action={<Button onClick={() => setUploadOpen(true)}>Upload Document</Button>}
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-100 bg-slate-50/70 text-xs font-bold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Document</th>
                    <th className="px-5 py-3.5">Category</th>
                    <th className="px-5 py-3.5">RAG Chunks</th>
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
                              {d.filename} • {formatBytes(d.file_size)}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant="default">{d.category}</Badge>
                      </td>
                      <td className="px-5 py-4 font-bold text-slate-800">
                        {d.chunk_count} {d.chunk_count === 1 ? "chunk" : "chunks"}
                      </td>
                      <td className="px-5 py-4">
                        <Badge variant={statusVariant(d.status)}>{d.status}</Badge>
                      </td>
                      <td className="px-5 py-4 text-xs text-slate-500">
                        {d.uploaded_by}
                        <p>{formatDateTime(d.created_at)}</p>
                      </td>
                      <td className="px-5 py-4 text-right">
                        <Button
                          variant="ghost"
                          size="icon"
                          className="text-rose-600 hover:bg-rose-50"
                          onClick={() => handleDelete(d)}
                          title="Delete document"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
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

      {/* Upload Dialog */}
      <Dialog
        open={uploadOpen}
        onClose={() => setUploadOpen(false)}
        title="Upload Enterprise Document"
        description="PDF, TXT, and Markdown files are automatically extracted, chunked, and indexed for RAG."
      >
        <form onSubmit={handleUpload} className="space-y-4">
          {uploadError && (
            <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs font-semibold text-rose-700">
              {uploadError}
            </p>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Document Title (optional)
            </label>
            <Input
              placeholder="Q4 Vendor SLA Addendum"
              value={uploadTitle}
              onChange={(e) => setUploadTitle(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Category
            </label>
            <Select
              value={uploadCategory}
              onChange={(e) => setUploadCategory(e.target.value)}
            >
              <option value="SOP & Operations">SOP & Operations</option>
              <option value="Lease Agreements">Lease Agreements</option>
              <option value="Maintenance Manuals">Maintenance Manuals</option>
              <option value="Compliance">Compliance</option>
            </Select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              File (PDF, TXT, MD) *
            </label>
            <Input
              type="file"
              accept=".pdf,.txt,.md,.csv"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setUploadOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={uploading}>
              {uploading ? "Indexing..." : "Upload & Index"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
