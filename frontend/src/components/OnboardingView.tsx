import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  FileText,
  Loader2,
  Plus,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import { api } from "../api";
import type { DataScopeStats, ExtractedFacts, SampleProfile, UserProfile } from "../types";

interface OnboardingViewProps {
  samples: SampleProfile[];
  startupsCount: number;
  dataScope?: DataScopeStats;
  currentProfile: UserProfile | null;
  publicDemoMode: boolean;
  profileTtlHours: number;
  focusDeleteTrigger?: number;
  onProfileReady: (profile: UserProfile, filename?: string) => void;
  onSessionDeleted: () => Promise<void>;
}

function HighlightedPreview({
  text,
  spans,
}: {
  text: string;
  spans: { text: string; category: string }[];
}) {
  if (!text.trim()) return null;
  const phrases = Array.from(new Set(spans.map((s) => s.text).filter(Boolean))).sort(
    (a, b) => b.length - a.length
  );
  if (phrases.length === 0) {
    return <span>{text}</span>;
  }

  const escaped = phrases.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);

  return (
    <>
      {parts.map((part, idx) => {
        const isMatch = phrases.some((p) => p.toLowerCase() === part.toLowerCase());
        return isMatch ? (
          <span key={idx} className="mapped-underline font-medium text-slate-900">
            {part}
          </span>
        ) : (
          <span key={idx}>{part}</span>
        );
      })}
    </>
  );
}

export function OnboardingView({
  samples,
  startupsCount,
  dataScope,
  currentProfile,
  publicDemoMode,
  profileTtlHours,
  focusDeleteTrigger = 0,
  onProfileReady,
  onSessionDeleted,
}: OnboardingViewProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const deleteBtnRef = useRef<HTMLButtonElement | null>(null);
  const [cvText, setCvText] = useState(currentProfile?.cv_text || "");
  const [uploadedFilename, setUploadedFilename] = useState("");
  const [shippedAnswer, setShippedAnswer] = useState(currentProfile?.shipped_answer || "");
  const [interestsAnswer, setInterestsAnswer] = useState(currentProfile?.interests_answer || "");
  const [previewFacts, setPreviewFacts] = useState<ExtractedFacts | null>(
    currentProfile?.extracted || null
  );
  const [newSkillInput, setNewSkillInput] = useState("");
  const [parsingPdf, setParsingPdf] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (focusDeleteTrigger > 0 && deleteBtnRef.current) {
      deleteBtnRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
      deleteBtnRef.current.focus();
    }
  }, [focusDeleteTrigger]);

  const handleFileUpload = async (file: File) => {
    setError("");
    setParsingPdf(true);
    try {
      const res = await api.parsePdf(file);
      setUploadedFilename(res.filename);
      setCvText(res.cv_text);
      setPreviewFacts(res.extracted);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not parse PDF.");
    } finally {
      setParsingPdf(false);
    }
  };

  const handleLoadSample = async (sample: SampleProfile) => {
    setError("");
    setUploadedFilename(`${sample.label}.pdf (Sample)`);
    setCvText(sample.cv_text);
    setShippedAnswer(sample.shipped_answer);
    setInterestsAnswer(sample.interests_answer);
    setSubmitting(true);
    try {
      const profile = await api.createProfile({
        cv_text: sample.cv_text,
        shipped_answer: sample.shipped_answer,
        interests_answer: sample.interests_answer,
      });
      setPreviewFacts(profile.extracted);
      onProfileReady(profile, `${sample.label} (Sample).pdf`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sample profile.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async () => {
    setError("");
    if (!cvText.trim() && !shippedAnswer.trim() && !interestsAnswer.trim()) {
      setError("Upload a PDF resume, paste your CV text, or click a sample profile above.");
      return;
    }
    setSubmitting(true);
    try {
      const profile = await api.createProfile({
        cv_text: cvText,
        shipped_answer: shippedAnswer,
        interests_answer: interestsAnswer,
        extracted: previewFacts || undefined,
      });
      setPreviewFacts(profile.extracted);
      onProfileReady(profile, uploadedFilename || undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not analyze profile.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRemoveSkill = (skill: string) => {
    if (!previewFacts) return;
    setPreviewFacts({
      ...previewFacts,
      skills: previewFacts.skills.filter((s) => s !== skill),
    });
  };

  const handleAddSkill = () => {
    const val = newSkillInput.trim();
    if (!val || !previewFacts) return;
    if (!previewFacts.skills.some((s) => s.toLowerCase() === val.toLowerCase())) {
      setPreviewFacts({
        ...previewFacts,
        skills: [...previewFacts.skills, val],
      });
    }
    setNewSkillInput("");
  };

  return (
    <div className="aura-backdrop min-h-full p-3.5 sm:p-6 md:p-10">
      <div className="max-w-6xl mx-auto min-w-0">
        {/* Editorial Hero Header */}
        <div className="mb-8 flex flex-col lg:flex-row lg:items-end justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/85 border border-slate-200 text-xs font-medium text-slate-600 mb-3 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-[#0A45FF]" />
              Curated {startupsCount}-Startup Indian Sample · MiniLM Ranking · Template Drafts
            </div>
            <h1 className="font-serif text-4xl md:text-5xl font-medium tracking-tight text-slate-900">
              Curated Outreach Studio for{" "}
              <span className="italic text-[#0A45FF]">Indian Startups</span>
            </h1>
            <p className="mt-2 text-slate-600 max-w-2xl text-sm md:text-base">
              Add your background to rank {startupsCount} curated Indian startups (
              {dataScope ? `${dataScope.all_four_fields_screened}/${startupsCount}` : `${startupsCount} curated`}{" "}
              with 4/4 automated HTML keyword screening — keyword co-occurrence ≠ human verification),
              generate deterministic template cold notes, and track outreach safely.
            </p>
          </div>

          {/* One-Click Demo Samples */}
          {samples.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-slate-600 mr-1">Quick try:</span>
              {samples.map((s) => (
                <button
                  key={s.id}
                  onClick={() => handleLoadSample(s)}
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white border border-slate-200 hover:border-[#0A45FF] hover:text-[#0A45FF] text-xs font-medium text-slate-700 shadow-xs transition-all"
                >
                  <Sparkles className="w-3.5 h-3.5 text-[#0A45FF]" />
                  {s.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Main Two-Column Mapped-Style Workspace */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left: Upload & Questions */}
          <div className="lg:col-span-7 min-w-0 bg-white rounded-2xl border border-slate-200/90 shadow-sm p-4 sm:p-6 space-y-6">
            <div>
              <h2 className="font-serif text-2xl font-medium text-slate-900">
                1. Hey, upload your resume.
              </h2>
              <p className="text-xs text-slate-600 mt-1">
                Extracted on the ReachMap server via heuristic rules + <code>pdfplumber</code> (10 MB
                limit). No account is created — session-scoped data is retained for up to{" "}
                {profileTtlHours} hours, and you can delete it anytime via{" "}
                <strong>Delete My Data</strong> below.
              </p>
              {publicDemoMode && (
                <p className="mt-2 text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5">
                  Shared open demo notice: this server stores pasted/uploaded text temporarily
                  using per-browser session tokens for isolation (not user authentication). Prefer{" "}
                  <strong>Quick try</strong> samples above instead of sensitive personal documents.
                </p>
              )}

              <input
                ref={fileInputRef}
                id="resume-pdf-input"
                aria-label="Upload PDF resume file"
                tabIndex={-1}
                type="file"
                accept=".pdf"
                className="sr-only"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void handleFileUpload(file);
                }}
              />

              <button
                type="button"
                aria-label="Upload PDF resume or drop file here"
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const file = e.dataTransfer.files?.[0];
                  if (file) void handleFileUpload(file);
                }}
                className="mt-3 w-full border-2 border-dashed border-slate-200 hover:border-[#0A45FF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0A45FF] rounded-xl p-5 text-center cursor-pointer transition-colors bg-slate-50/60"
              >
                {parsingPdf ? (
                  <div className="flex items-center justify-center gap-2 text-sm text-[#0A45FF] font-medium">
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                    Extracting CV facts...
                  </div>
                ) : uploadedFilename ? (
                  <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white border border-emerald-200 text-sm text-slate-800 shadow-xs">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600" aria-hidden="true" />
                    <span className="font-medium">{uploadedFilename}</span>
                  </div>
                ) : (
                  <div className="flex flex-col items-center gap-1.5">
                    <Upload className="w-5 h-5 text-slate-600" aria-hidden="true" />
                    <p className="text-sm text-slate-700 font-medium underline decoration-[#0A45FF] underline-offset-2">
                      Upload PDF resume or drop file here
                    </p>
                  </div>
                )}
              </button>

              <label
                htmlFor="cv-paste-textarea"
                className="block text-xs font-medium text-slate-600 mt-3 mb-1"
              >
                Or paste/edit your resume text below
              </label>
              <textarea
                id="cv-paste-textarea"
                value={cvText}
                onChange={(e) => setCvText(e.target.value)}
                rows={5}
                placeholder="Paste your CV text here (name, college, internships, projects, skills, open-source PRs)..."
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs leading-relaxed text-slate-800 focus:outline-none focus:ring-2 focus:ring-[#0A45FF]/20 focus:border-[#0A45FF]"
              />
            </div>

            {/* Qualitative Questions */}
            <div className="space-y-4 pt-2 border-t border-slate-100">
              <h3 className="font-serif text-xl font-medium text-slate-900">
                2. Tell us what matters to you
              </h3>

              <div>
                <label htmlFor="shipped-answer-input" className="block text-xs font-medium text-slate-700 mb-1.5">
                  What have you built or shipped outside coursework?
                </label>
                <textarea
                  id="shipped-answer-input"
                  value={shippedAnswer}
                  onChange={(e) => setShippedAnswer(e.target.value)}
                  rows={2}
                  placeholder="e.g., Built PromptGate with ChromaDB + BM25 hybrid search and LLM-as-judge evals, plus Playwright backend automation..."
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-[#0A45FF]/20 focus:border-[#0A45FF]"
                />
              </div>

              <div>
                <label htmlFor="interests-answer-input" className="block text-xs font-medium text-slate-700 mb-1.5">
                  What startups, roles, or Indian cities are you targeting?
                </label>
                <textarea
                  id="interests-answer-input"
                  value={interestsAnswer}
                  onChange={(e) => setInterestsAnswer(e.target.value)}
                  rows={2}
                  placeholder="e.g., Early-to-growth AI agent startups, developer tools, or backend engineering roles in Bengaluru or remote."
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-[#0A45FF]/20 focus:border-[#0A45FF]"
                />
              </div>
            </div>

            {error && (
              <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-700">
                {error}
              </div>
            )}

            <div className="flex items-center justify-between pt-2">
              <p className="text-xs text-slate-600">
                Internal prototype ranker (MiniLM semantic + BM25 + affinity; self-authored diagnostic only — zero independent human validation yet)
              </p>
              <button
                onClick={handleSubmit}
                disabled={submitting}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-sm font-medium shadow-sm transition-colors disabled:opacity-60"
              >
                {submitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Ranking Founders...
                  </>
                ) : (
                  <>
                    Find & Rank Founders
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Right: "What ReachMap Read" Transparency Panel */}
          <div className="lg:col-span-5 min-w-0 bg-white rounded-2xl border border-slate-200/90 shadow-sm p-4 sm:p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#0A45FF]" />
                <h3 className="text-sm font-semibold text-slate-900">What ReachMap Read</h3>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[#EEF3FF] text-[#0A45FF]">
                  Suggested Facts (Confirm or Edit)
                </span>
                {currentProfile && (
                  <button
                    ref={deleteBtnRef}
                    type="button"
                    disabled={deleting}
                    onClick={async () => {
                      setDeleting(true);
                      setError("");
                      setNotice("");
                      try {
                        await onSessionDeleted();
                        setUploadedFilename("");
                        setCvText("");
                        setShippedAnswer("");
                        setInterestsAnswer("");
                        setPreviewFacts(null);
                        setNotice("All profiles, drafts, saved flags, and outreach records in this session have been deleted.");
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Could not delete session data.");
                      } finally {
                        setDeleting(false);
                      }
                    }}
                    className="text-[11px] font-medium px-2 py-0.5 rounded-full border border-rose-200 text-rose-700 hover:bg-rose-50 disabled:opacity-60"
                  >
                    {deleting ? "Deleting..." : "Delete My Data"}
                  </button>
                )}
              </div>
            </div>

            {notice && (
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2 text-xs text-emerald-800">
                {notice}
              </div>
            )}

            {!previewFacts ? (
              <div className="py-10 text-center space-y-2">
                <p className="text-sm text-slate-600">
                  Upload a PDF, paste your background, or click a{" "}
                  <span className="font-medium text-slate-700">Quick try</span> sample profile.
                </p>
                <p className="text-xs text-slate-600">
                  Extracted facts appear here so you can verify everything before emails are drafted.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {/* Highlighted Answer Preview */}
                {(shippedAnswer || interestsAnswer) && previewFacts.highlighted_spans.length > 0 && (
                  <div className="rounded-xl bg-slate-50 border border-slate-100 p-3.5 text-xs leading-relaxed text-slate-700 space-y-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                      Detected hooks in your answers
                    </div>
                    {shippedAnswer && (
                      <p>
                        <HighlightedPreview
                          text={shippedAnswer}
                          spans={previewFacts.highlighted_spans}
                        />
                      </p>
                    )}
                    {interestsAnswer && (
                      <p>
                        <HighlightedPreview
                          text={interestsAnswer}
                          spans={previewFacts.highlighted_spans}
                        />
                      </p>
                    )}
                  </div>
                )}

                {/* From Your Resume */}
                <div className="space-y-2.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                    From your resume
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-1 sm:gap-2 text-xs">
                    <span className="text-slate-600">Candidate</span>
                    <span className="col-span-2 font-medium text-slate-800">
                      {previewFacts.name || "Name not detected"} (
                      {previewFacts.location || "City unspecified"})
                    </span>

                    <span className="text-slate-600">Education</span>
                    <span className="col-span-2 text-slate-700">
                      {previewFacts.education[0] || "—"}
                    </span>

                    <span className="text-slate-600">Experience</span>
                    <div className="col-span-2 flex flex-wrap gap-1.5">
                      {previewFacts.companies.length > 0 ? (
                        previewFacts.companies.map((c) => (
                          <span
                            key={c}
                            className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px]"
                          >
                            {c}
                          </span>
                        ))
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </div>

                    <span className="text-slate-600">Projects</span>
                    <div className="col-span-2 flex flex-wrap gap-1.5">
                      {previewFacts.projects.length > 0 ? (
                        previewFacts.projects.map((p) => (
                          <span
                            key={p}
                            className="px-2 py-0.5 rounded-md bg-[#EEF3FF] text-[#1D4ED8] text-[11px] font-medium"
                          >
                            {p}
                          </span>
                        ))
                      ) : (
                        <span className="text-slate-600">—</span>
                      )}
                    </div>
                  </div>
                </div>

                {/* Extracted Skills (Editable Pills) */}
                <div className="space-y-2 pt-3 border-t border-slate-100">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                    Skills & Stack ({previewFacts.skills.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {previewFacts.skills.map((skill) => (
                      <span
                        key={skill}
                        className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE] text-xs font-medium"
                      >
                        {skill}
                        <button
                          type="button"
                          onClick={() => handleRemoveSkill(skill)}
                          className="hover:text-rose-600"
                          title={`Remove ${skill}`}
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-1.5 pt-1">
                    <input
                      type="text"
                      value={newSkillInput}
                      onChange={(e) => setNewSkillInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          handleAddSkill();
                        }
                      }}
                      placeholder="Add skill (e.g., Go, LangGraph)..."
                      className="min-w-0 flex-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs focus:outline-none focus:border-[#0A45FF]"
                    />
                    <button
                      type="button"
                      onClick={handleAddSkill}
                      className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Plus className="w-3 h-3" />
                      Add
                    </button>
                  </div>
                </div>

                {/* From Your Answers */}
                <div className="space-y-2 pt-3 border-t border-slate-100">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                    From your answers & focus
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-1 sm:gap-2 text-xs">
                    <span className="text-slate-600">Target Roles</span>
                    <div className="col-span-2 flex flex-wrap gap-1">
                      {previewFacts.target_roles.map((r) => (
                        <span
                          key={r}
                          className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-[11px]"
                        >
                          {r}
                        </span>
                      ))}
                    </div>

                    <span className="text-slate-600">Cities</span>
                    <div className="col-span-2 flex flex-wrap gap-1">
                      {previewFacts.preferred_locations.map((loc) => (
                        <span
                          key={loc}
                          className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200/70 text-[11px]"
                        >
                          {loc}
                        </span>
                      ))}
                    </div>

                    <span className="text-slate-600">Interests</span>
                    <div className="col-span-2 flex flex-wrap gap-1">
                      {previewFacts.interests.map((theme) => (
                        <span
                          key={theme}
                          className="px-2 py-0.5 rounded-md bg-[#EEF3FF] text-[#1D4ED8] text-[11px]"
                        >
                          {theme}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
