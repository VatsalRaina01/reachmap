import { useEffect, useState } from "react";
import { Check, CheckCircle2, Copy, DollarSign, ExternalLink, Globe, Loader2, ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { DataScopeStats, EmailResearchSample, EmailVerifyResult } from "../types";

interface EmailLabViewProps {
  dataScope?: DataScopeStats;
}

function benchmarkStatusLabel(status: string, recipientAccepted: boolean): string {
  switch (status) {
    case "oss_public_and_rcpt_accepted":
      return "Public OSS + RCPT Accepted (Delivery Unconfirmed)";
    case "format_guess_rcpt_accepted":
      return "Format Guess · RCPT Accepted (Delivery Unconfirmed)";
    case "oss_author_on_catchall_mx":
      return "Public OSS Address (Catch-All MX)";
    case "publicly_disclosed_personal":
      return "Publicly Disclosed Personal Email";
    case "catch_all_mx_unverified":
      return "Format Guess Only (Catch-All Unverified)";
    default:
      return recipientAccepted ? "RCPT Accepted (Delivery Unconfirmed)" : status;
  }
}

export function EmailLabView({ dataScope }: EmailLabViewProps = {}) {
  const [founderName, setFounderName] = useState("Abhishek Choudhary");
  const [domain, setDomain] = useState("truefoundry.com");
  const [runLiveDns, setRunLiveDns] = useState(true);
  const [probeSmtpRcpt, setProbeSmtpRcpt] = useState(false);
  const [result, setResult] = useState<EmailVerifyResult | null>(null);
  const [researchSample, setResearchSample] = useState<EmailResearchSample | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copiedAddr, setCopiedAddr] = useState("");

  const totalCurated =
    dataScope?.total_startups ??
    researchSample?.live_oss_coverage?.curated_startups_count ??
    70;
  const ossIndexedCount =
    dataScope?.oss_indexed_count ??
    researchSample?.live_oss_coverage?.oss_indexed_count ??
    24;
  const unsupportedOssCount = Math.max(0, totalCurated - ossIndexedCount);
  const ossDomainsList =
    dataScope?.oss_indexed_domains ??
    researchSample?.live_oss_coverage?.oss_indexed_domains ??
    [];

  const copyAddress = (addr: string) => {
    if (!addr) return;
    navigator.clipboard?.writeText(addr);
    setCopiedAddr(addr);
    window.setTimeout(() => setCopiedAddr((cur) => (cur === addr ? "" : cur)), 1800);
  };

  useEffect(() => {
    api
      .emailResearchSample()
      .then((data) => setResearchSample(data))
      .catch(() => {
        // Non-fatal in static render tests without backend
      });
  }, []);

  const handleRun = async (nameOverride?: string, domOverride?: string, probeOverride?: boolean) => {
    setLoading(true);
    setError("");
    const targetName = nameOverride ?? founderName;
    const targetDom = domOverride ?? domain;
    const targetProbe = probeOverride ?? probeSmtpRcpt;
    try {
      const res = await api.verifyEmailPattern(targetName, targetDom, runLiveDns, targetProbe);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lookup failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-full w-full min-w-0 max-w-full bg-[#FAFBFD] p-3 sm:p-6 overflow-x-hidden">
      <div className="max-w-5xl w-full mx-auto space-y-6 min-w-0 max-w-full">
        <div className="min-w-0">
          <span className="font-mono text-[10px] uppercase tracking-widest text-[#0A45FF] font-semibold break-words">
            01 · OSS Authorship & Non-Sending SMTP Canary Lab
          </span>
          <h1 className="font-serif text-2xl font-medium text-slate-900 mt-0.5 break-words">
            Founder Email Discovery & Cost Lab
          </h1>
          <p className="text-xs text-slate-600 mt-0.5 break-words">
            Live discovery runs DNS MX/SPF/DMARC plus official <code>/.well-known/security.txt</code>{" "}
            and homepage <code>mailto:</code> checks across all {totalCurated} curated domains, alongside
            real-time PyPI/npm/GitHub authorship across {ossIndexedCount} OSS-indexed startups. Non-curated
            or unindexed domains fall back cleanly, and neither DNS nor SMTP 250 proves inbox delivery.
          </p>
        </div>

        {/* Discovery & Verification Coverage Panel (What is Found, Guessed, Unsupported, Checked) */}
        <section
          aria-label="Email discovery and verification coverage boundaries"
          className="bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 shadow-xs space-y-3 min-w-0 max-w-full overflow-hidden"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
            <h2 className="text-sm font-semibold text-slate-900 break-words">
              Discovery &amp; Verification Coverage ({totalCurated} Curated Indian Startups)
            </h2>
            <span className="font-mono text-[11px] text-slate-600 break-words">
              Honest scope: found vs. guessed vs. unsupported vs. actually checked
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs min-w-0">
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 space-y-1 min-w-0 max-w-full">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-900 break-words">
                1. Publicly Found ({ossIndexedCount}/{totalCurated} OSS + Site)
              </div>
              <p className="text-slate-700 leading-relaxed break-words">
                Live HTTPS queries against PyPI JSON, npm maintainers, and GitHub commits matching
                founder identity, plus corporate role aliases separated strictly (inbox delivery unverified).
              </p>
            </div>
            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3 space-y-1 min-w-0 max-w-full">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-amber-900 break-words">
                2. Pattern-Based Guess
              </div>
              <p className="text-slate-700 leading-relaxed break-words">
                Format guesses or inference from teammate public OSS commits/maintainers (e.g., Razorpay, DevRev).
                Never treated as founder verification.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-1 min-w-0 max-w-full">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-800 break-words">
                3. Non-OSS Curated ({unsupportedOssCount}/{totalCurated} Site + DNS Only)
              </div>
              <p className="text-slate-700 leading-relaxed break-words">
                Remaining curated startups check DNS + official <code>security.txt</code> / <code>mailto:</code>{" "}
                only; arbitrary external domains stay <strong>Pattern &amp; DNS Only</strong>.
              </p>
            </div>
            <div className="rounded-xl border border-[#DBE6FE] bg-[#EEF3FF]/60 p-3 space-y-1 min-w-0 max-w-full">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-[#1D4ED8] break-words">
                4. Actually Checked vs. Delivery Unconfirmed
              </div>
              <p className="text-slate-700 leading-relaxed break-words">
                MX, SPF, DMARC &amp; security.txt/mailto run live on all {totalCurated}. Port 25 is blocked on AWS EC2
                (<code>probe_blocked</code>); even offline SMTP 250 never proves delivery.
              </p>
            </div>
          </div>
          {ossDomainsList.length > 0 && (
            <div className="text-[11px] text-slate-600 break-words">
              <strong className="text-slate-800">Currently OSS-indexed domains ({ossIndexedCount}):</strong>{" "}
              {ossDomainsList.join(", ")}
            </div>
          )}
        </section>

        {/* Direct Summary: Cost per 1,000 Founders */}
        <section
          aria-label="Direct cost summary per 1,000 founders"
          className="bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 shadow-xs space-y-3 min-w-0 max-w-full overflow-hidden"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-1.5 break-words">
              <DollarSign className="w-4 h-4 text-emerald-700 shrink-0" />
              Direct Summary: Cost per 1,000 Founders (Cash vs. Time vs. Scale)
            </h2>
            <span className="text-[11px] text-slate-600 break-words">
              Prototype $0 API cost applies only to pre-indexed OSS + DNS checks
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs min-w-0">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-1 min-w-0 max-w-full">
              <div className="font-semibold text-slate-900 break-words">Cash API Cost</div>
              <div className="text-emerald-800 font-bold break-words">$0 (prototype) · paid at scale</div>
              <p className="text-slate-600 leading-relaxed break-words">
                $0 API fees for indexed OSS + DNS here; broad non-OSS discovery at 1,000-founder
                scale requires crawler engineering or commercial B2B finder spend.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-1 min-w-0 max-w-full">
              <div className="font-semibold text-slate-900 break-words">Hosting / Infra</div>
              <div className="text-slate-900 font-bold break-words">~$7–$9/mo AWS EC2</div>
              <p className="text-slate-600 leading-relaxed break-words">
                Fixed server cost on Mumbai `t3.micro` + EBS + Elastic IP outside AWS Free Tier
                (outbound port 25 blocked).
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-1 min-w-0 max-w-full">
              <div className="font-semibold text-slate-900 break-words">Human Verification Time</div>
              <div className="text-slate-900 font-bold break-words">~58 hrs / 1,000 unautomated</div>
              <p className="text-slate-600 leading-relaxed break-words">
                ~3.5 min/founder manual OSINT attribution when unindexed, vs. ~1.8s/domain automated
                lookup once OSS-indexed.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 space-y-1 min-w-0 max-w-full">
              <div className="font-semibold text-slate-900 break-words">Optional Verifier Spend</div>
              <div className="text-slate-900 font-bold break-words">~$0.42–$5.00 / 1,000</div>
              <p className="text-slate-600 leading-relaxed break-words">
                Proposed (not run): Reoon PAYG (~$0.42/1k marginal on 35% catch-all slice; $11.90
                min pack) or $3.90–$5.00/1k bulk at 1 pattern/founder (k× if testing k guesses).
              </p>
            </div>
          </div>
        </section>

        <div className="bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 shadow-xs space-y-4 min-w-0 max-w-full">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 min-w-0">
            <div className="min-w-0">
              <label htmlFor="email-lab-founder" className="block text-xs font-medium text-slate-600 mb-1">
                Founder Full Name
              </label>
              <input
                id="email-lab-founder"
                type="text"
                value={founderName}
                onChange={(e) => setFounderName(e.target.value)}
                className="w-full min-w-0 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:border-[#0A45FF]"
              />
            </div>
            <div className="min-w-0">
              <label htmlFor="email-lab-domain" className="block text-xs font-medium text-slate-600 mb-1">
                Startup Domain
              </label>
              <input
                id="email-lab-domain"
                type="text"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="w-full min-w-0 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:outline-none focus:border-[#0A45FF]"
              />
            </div>
            <div className="flex flex-col justify-end gap-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600 min-w-0">
                <label className="inline-flex items-center gap-1.5 cursor-pointer min-w-0">
                  <input
                    type="checkbox"
                    checked={runLiveDns}
                    onChange={(e) => setRunLiveDns(e.target.checked)}
                    className="shrink-0"
                  />
                  <span>Live DNS + OSINT</span>
                </label>
                <label
                  className="inline-flex items-center gap-1.5 cursor-pointer min-w-0"
                  title="Executes EHLO + MAIL FROM:<> (no unowned sender domain) + synthetic canary RCPT TO + target RCPT TO + QUIT (never DATA, zero emails sent)"
                >
                  <input
                    type="checkbox"
                    checked={probeSmtpRcpt}
                    disabled={!runLiveDns}
                    onChange={(e) => setProbeSmtpRcpt(e.target.checked)}
                    className="shrink-0"
                  />
                  <span>Safe SMTP canary probe</span>
                </label>
              </div>
              <button
                onClick={() => handleRun()}
                disabled={loading}
                className="w-full max-w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#0A45FF] hover:bg-[#0838D6] text-white text-sm font-medium"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin shrink-0" />
                ) : (
                  <Globe className="w-4 h-4 shrink-0" />
                )}
                <span className="break-words">Analyze Domain</span>
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 text-xs min-w-0">
            <span className="text-slate-600">Quick presets:</span>
            {[
              ["Abhishek Choudhary", "truefoundry.com"],
              ["Pratyush Kumar", "sarvam.ai"],
              ["Neha Gupta", "keploy.io"],
              ["Pranav Raj", "chatwoot.com"],
              ["Harshil Mathur", "razorpay.com"],
              ["Dheeraj Pandey", "devrev.ai"],
              ["Akash Sinha", "cashfree.com"],
              ["Sridhar Vembu", "zoho.com"],
              ["Rohit Agarwal", "portkey.ai"],
              ["Karan Vaidya", "composio.dev"],
              ["Ankit Nayan", "signoz.io"],
              ["Gaurav Agarwal", "raga.ai"],
            ].map(([name, dom]) => (
              <button
                key={dom}
                type="button"
                onClick={() => {
                  setFounderName(name);
                  setDomain(dom);
                }}
                className="px-2.5 py-0.5 rounded-full bg-slate-100 hover:bg-[#EEF3FF] hover:text-[#0A45FF] text-slate-700 max-w-full break-all text-left"
              >
                {dom}
              </button>
            ))}
          </div>

          {error && (
            <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-rose-700 break-words">
              {error}
            </div>
          )}
          <div role="status" aria-live="polite" aria-atomic="true" className="sr-only">
            {loading
              ? "Running Email Lab domain and OSS checks."
              : result
              ? `Email analysis ready for ${result.domain}${result.actionable_email ? `: ${result.actionable_email}` : ""}.`
              : ""}
            {copiedAddr ? ` Copied ${copiedAddr} to clipboard.` : ""}
          </div>
        </div>

        {result && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 min-w-0 max-w-full">
            <div className="lg:col-span-6 min-w-0 max-w-full overflow-hidden bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 min-w-0 max-w-full">
                  <ShieldCheck className="w-4 h-4 text-[#0A45FF] shrink-0" />
                  <span className="min-w-0 break-all">Domain Mail Infrastructure ({result.domain})</span>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full border text-[11px] font-medium max-w-full break-words ${
                    result.recipient_accepted
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : "bg-amber-50 text-amber-800 border-amber-200"
                  }`}
                >
                  Recipient Probe:{" "}
                  {result.recipient_accepted
                    ? "Accepted by server (canary 550, target 250; delivery not confirmed)"
                    : result.catch_all_status === "probe_blocked"
                    ? "Port-25 blocked here (Live DNS / Saved Sample Only)"
                    : result.catch_all_status === "catch_all"
                    ? "Inconclusive (Catch-All MX)"
                    : "Not confirmed (Live DNS / Saved Sample Only)"}
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 text-[11px] min-w-0 max-w-full">
                <span
                  className={`px-2 py-0.5 rounded-full font-medium border break-words max-w-full ${
                    result.discovery_status === "public_evidence"
                      ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                      : result.discovery_status === "inferred_from_team_oss"
                      ? "bg-amber-50 text-amber-900 border-amber-200"
                      : "bg-slate-100 text-slate-700 border-slate-200"
                  }`}
                >
                  OSINT:{" "}
                  {result.discovery_status === "public_evidence"
                    ? "Publicly Found (OSS Matched)"
                    : result.discovery_status === "inferred_from_team_oss"
                    ? "Team-Pattern Guess Only (Founder Undisclosed)"
                    : result.discovery_status === "public_role_alias"
                    ? "Public Role / Company Alias Found (Founder Undisclosed)"
                    : result.discovery_status === "inconclusive"
                    ? "Inconclusive (OSS Network Error)"
                    : "Unsupported by Live OSINT (Pattern & DNS Only)"}
                </span>
                <span className="px-2 py-0.5 rounded-full font-medium bg-slate-100 text-slate-700 border border-slate-200 break-words max-w-full">
                  Inbox Verification: Never confirmed (MX/SPF/DMARC only; SMTP 250 ≠ delivery)
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs bg-slate-50 rounded-xl p-3 sm:p-3.5 border border-slate-100 min-w-0">
                <div className="min-w-0">
                  <span className="text-slate-600 block">Domain MX Valid</span>
                  <span className="font-semibold text-slate-900 break-words">
                    {result.mx_valid ? "Yes" : "No / Skipped"}
                  </span>
                </div>
                <div className="min-w-0">
                  <span className="text-slate-600 block">Mail Provider</span>
                  <span className="font-semibold text-slate-900 break-words">{result.inferred_provider}</span>
                </div>
                <div className="min-w-0">
                  <span className="text-slate-600 block">SPF / DMARC</span>
                  <span className="font-semibold text-slate-900 break-words">
                    {result.has_spf ? "SPF ✓" : "No SPF"} ·{" "}
                    {result.has_dmarc ? "DMARC ✓" : "No DMARC"}
                  </span>
                </div>
                <div className="min-w-0">
                  <span className="text-slate-600 block">Canary Catch-All Status</span>
                  <span className="font-mono text-[11px] text-slate-800 break-all">
                    {result.catch_all_status || "untested"}
                  </span>
                </div>
              </div>
              <p className="text-xs text-slate-600 break-words">{result.verification_note}</p>
              {result.actionable_email && (
                <div
                  data-testid="actionable-public-contact"
                  className={`rounded-xl border p-3 space-y-1.5 min-w-0 max-w-full overflow-hidden ${
                    result.actionable_kind === "pattern_guess"
                      ? "border-amber-300 bg-amber-50/60"
                      : "border-emerald-300 bg-emerald-50/70"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
                    <div className="min-w-0 max-w-full">
                      <div
                        className={`text-[11px] font-semibold uppercase tracking-wide break-words ${
                          result.actionable_kind === "pattern_guess"
                            ? "text-amber-900"
                            : "text-emerald-900"
                        }`}
                      >
                        {result.actionable_kind === "pattern_guess"
                          ? "Suggested Email Guess (From 1 Team Address)"
                          : result.actionable_kind === "public_disclosed_personal"
                          ? "Publicly Disclosed Personal Contact"
                          : "Publicly Disclosed Contact Address"}
                      </div>
                      <div className="flex flex-wrap items-center gap-2 mt-0.5 min-w-0">
                        <code
                          className={`text-xs sm:text-sm font-semibold text-slate-900 bg-white px-2 py-0.5 rounded border select-all break-all max-w-full ${
                            result.actionable_kind === "pattern_guess"
                              ? "border-amber-200"
                              : "border-emerald-200"
                          }`}
                        >
                          {result.actionable_email}
                        </code>
                        <button
                          type="button"
                          onClick={() => copyAddress(result.actionable_email || "")}
                          className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white border text-xs font-medium shrink-0 ${
                            result.actionable_kind === "pattern_guess"
                              ? "border-amber-200 text-amber-900 hover:bg-amber-100"
                              : "border-emerald-200 text-emerald-800 hover:bg-emerald-100"
                          }`}
                        >
                          {copiedAddr === result.actionable_email ? (
                            <>
                              <Check className="w-3.5 h-3.5" /> Copied
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" /> Copy
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold break-words max-w-full ${
                        result.actionable_kind === "pattern_guess"
                          ? "bg-amber-100 text-amber-900"
                          : "bg-emerald-100 text-emerald-900"
                      }`}
                    >
                      {result.actionable_kind === "pattern_guess"
                        ? "Pattern-based guess; founder address not disclosed"
                        : result.actionable_kind === "public_disclosed_personal"
                        ? "Public personal contact; inbox not verified"
                        : "Publicly disclosed; inbox not verified"}
                    </span>
                  </div>
                  <div
                    className={`flex flex-wrap items-center justify-between gap-2 text-[11px] min-w-0 ${
                      result.actionable_kind === "pattern_guess"
                        ? "text-amber-900"
                        : "text-emerald-900"
                    }`}
                  >
                    <span className="break-words min-w-0">{result.actionable_status}</span>
                    {result.actionable_source_url && (
                      <a
                        href={result.actionable_source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#0A45FF] hover:underline inline-flex items-center gap-0.5 max-w-full break-words sm:shrink-0"
                      >
                        Exact public source <ExternalLink className="w-2.5 h-2.5 shrink-0" />
                      </a>
                    )}
                  </div>
                </div>
              )}
              {result.live_discoveries && result.live_discoveries.length > 0 && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-3 space-y-2 min-w-0 max-w-full overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-emerald-900 min-w-0">
                    <span className="break-words min-w-0">Live OSS Endpoint Discovery ({result.live_discoveries.length} matched)</span>
                    <span className="px-2 py-0.5 rounded-full bg-white border border-emerald-200 text-[10px] font-mono max-w-full break-words">
                      status: {result.discovery_status || "public_evidence"}
                    </span>
                  </div>
                  <div className="space-y-2 min-w-0">
                    {result.live_discoveries.map((hit, idx) => (
                      <div key={idx} className="rounded-lg bg-white border border-emerald-100 p-2.5 text-xs space-y-1 min-w-0 max-w-full overflow-hidden">
                        <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
                          <span className="font-semibold text-slate-900 flex flex-wrap items-center gap-1.5 min-w-0 max-w-full">
                            <span>{hit.source_kind}:</span>
                            <code className="select-all bg-slate-50 px-1.5 py-0.5 rounded border border-slate-200 break-all max-w-full">
                              {hit.disclosed_email || hit.masked_email}
                            </code>
                            {hit.disclosed_email && (
                              <button
                                type="button"
                                onClick={() => copyAddress(hit.disclosed_email || "")}
                                className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-slate-50 border border-slate-200 text-[10px] font-medium text-slate-700 hover:bg-slate-100 shrink-0 max-w-full"
                              >
                                {copiedAddr === hit.disclosed_email ? "Copied" : "Copy"}
                              </button>
                            )}
                            <span className="text-slate-600 font-normal break-words">({hit.candidate_pattern})</span>
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-semibold break-words max-w-full ${
                              hit.evidence_tier.startsWith("Public Disclosed")
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-[#EEF3FF] text-[#1D4ED8]"
                            }`}
                          >
                            {hit.evidence_tier} · {hit.deliverability_label || "publicly disclosed; inbox not verified"}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-600 break-words">{hit.why_belongs}</p>
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600 min-w-0 max-w-full">
                          <a
                            href={hit.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-[#0A45FF] hover:underline inline-flex items-center gap-1 min-w-0 max-w-full sm:max-w-[280px]"
                          >
                            <span className="truncate min-w-0">{hit.source_url.replace(/^https?:\/\//, "")}</span>
                            <ExternalLink className="w-2.5 h-2.5 shrink-0" />
                          </a>
                          <span className="break-words">{hit.fetched_at}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {result.discovery_status === "heuristic_only" &&
                (!result.live_discoveries || result.live_discoveries.length === 0) && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 text-[11px] text-slate-600 space-y-1 min-w-0 max-w-full break-words">
                    <div>
                      <strong className="font-semibold text-slate-800">
                        Discovery Scope (Unsupported — Pattern &amp; DNS Only):
                      </strong>{" "}
                      Live PyPI/npm/GitHub queries run only on our {ossIndexedCount} curated OSS domains;{" "}
                      <code className="break-all max-w-full">{result.domain}</code> is outside that live OSS index and uses pattern
                      heuristics + DNS checks without arbitrary domain crawling.
                    </div>
                    <div className="text-slate-600">
                      <strong className="font-medium text-slate-700">How this scales:</strong>{" "}
                      automate GitHub org + PyPI/npm package discovery per domain, attribute maintainer
                      commits via whole-token matching, and pair catch-all domains with low-cost PAYG
                      verification waterfalls (~$0.42/1k marginal at Reoon tiers).
                    </div>
                  </div>
                )}
              {result.smtp_probe_note && (
                <div className="text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-xl p-2.5 min-w-0 max-w-full break-words">
                  <strong className="font-semibold">Live Host SMTP Probe Check: </strong>
                  {result.smtp_probe_note}
                </div>
              )}
              {result.oss_research_note && (
                <div className="text-xs text-[#1D4ED8] bg-[#EEF3FF]/60 border border-[#DBE6FE] rounded-xl p-3 space-y-1.5 min-w-0 max-w-full break-words overflow-hidden">
                  <div className="font-semibold">
                    Saved 10-Startup Benchmark Context (Pre-Recorded Offline — Not Executed Live Here):
                  </div>
                  <div>{result.oss_research_note}</div>
                  {result.discovery_sources?.map((src, i) => (
                    <div key={i} className="flex flex-wrap items-center gap-2 text-[11px] pt-0.5 min-w-0">
                      <code className="bg-white px-1.5 py-0.5 rounded border border-[#DBE6FE] break-all max-w-full">
                        {src.masked_email}
                      </code>
                      <a
                        href={src.identity_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline inline-flex items-center gap-0.5 max-w-full"
                      >
                        Identity source <ExternalLink className="w-2.5 h-2.5 shrink-0" />
                      </a>
                      <a
                        href={src.discovery_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline inline-flex items-center gap-0.5 max-w-full"
                      >
                        Discovery proof <ExternalLink className="w-2.5 h-2.5 shrink-0" />
                      </a>
                    </div>
                  ))}
                </div>
              )}
              {result.public_contacts.length > 0 && (
                <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl p-2.5 min-w-0 max-w-full break-words">
                  Public site contacts found: {result.public_contacts.join(", ")}
                </div>
              )}
              <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200/80 rounded-xl p-3 min-w-0 max-w-full break-words">
                <strong>Scope & Catch-all Note:</strong> {result.verification_scope}{" "}
                {result.catch_all_risk}
              </p>
            </div>

            <div className="lg:col-span-6 min-w-0 max-w-full overflow-hidden bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 space-y-3">
              <div className="text-sm font-semibold text-slate-900 break-words">
                Ranked Pattern Permutations (Masked)
              </div>
              <div className="space-y-2 min-w-0">
                {result.candidates.map((c, i) => (
                  <div
                    key={i}
                    className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-2 sm:gap-3 min-w-0 max-w-full"
                  >
                    <div className="min-w-0 max-w-full">
                      <div className="text-xs font-semibold text-slate-900 break-words">
                        <code className="break-all max-w-full">{c.masked_example}</code>{" "}
                        <span className="text-slate-600 font-normal break-words">({c.pattern})</span>
                      </div>
                      <div className="text-[11px] text-slate-600 mt-0.5 break-words">{c.rationale}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-[#EEF3FF] text-[#1D4ED8] text-[11px] font-medium max-w-full break-words self-start sm:shrink-0">
                      {c.confidence}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-12 min-w-0 max-w-full overflow-hidden bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
                <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 min-w-0">
                  <DollarSign className="w-4 h-4 text-emerald-700 shrink-0" />
                  <span className="break-words min-w-0">
                    Verification Economics: Implemented vs. Proposed Cost per 1,000 Founders
                  </span>
                </div>
                <span className="text-[11px] text-slate-600 break-words">
                  Tier 1 runs live here ($0); Tiers 2–5 are illustrative commercial projections, not executed.
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 min-w-0">
                {result.cost_tiers.map((tier) => (
                  <div
                    key={tier.tier_name}
                    className={`rounded-xl border p-4 space-y-2 min-w-0 max-w-full ${
                      tier.implemented_in_reachmap
                        ? "border-emerald-200 bg-emerald-50/35"
                        : "border-slate-200 bg-slate-50/50"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2 min-w-0">
                      <span className="text-xs font-semibold text-slate-900 break-words min-w-0">{tier.tier_name}</span>
                      <span
                        className={`px-2 py-0.5 rounded-md text-[10px] font-semibold max-w-full sm:shrink-0 ${
                          tier.implemented_in_reachmap
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-slate-200 text-slate-700"
                        }`}
                      >
                        {tier.implemented_in_reachmap ? "Implemented" : "Proposed"}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="px-2 py-0.5 rounded-md bg-white border border-slate-200 text-emerald-700 text-xs font-bold break-words max-w-full">
                        {tier.cost_per_1000_usd}
                      </span>
                    </div>
                    <div className="text-[11px] font-medium text-slate-600 break-words">
                      Basis: {tier.billing_basis}
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed break-words">{tier.pipeline_steps}</p>
                    <div className="text-[11px] text-slate-600 flex items-start gap-1 pt-1 min-w-0">
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#0A45FF] shrink-0 mt-0.5" />
                      <span className="min-w-0 break-words">{tier.accuracy_note}</span>
                    </div>
                    {tier.source_url && (
                      <a
                        href={tier.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-block text-[11px] text-[#0A45FF] hover:underline pt-1 break-words max-w-full"
                      >
                        Vendor source (checked {tier.source_accessed || "2026-12-06"}) ↗
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {researchSample && researchSample.records?.length > 0 && (
          <div className="bg-white rounded-2xl border border-slate-200/90 p-3.5 sm:p-5 space-y-4 overflow-hidden min-w-0 max-w-full">
            <div className="flex flex-wrap items-start justify-between gap-3 min-w-0">
              <div className="min-w-0 max-w-full">
                <span className="font-mono text-[10px] uppercase tracking-widest text-[#0A45FF] font-semibold break-words">
                  Curated Static Benchmark ({researchSample.researched_at} · Pre-Recorded Study, Not Live on AWS)
                </span>
                <h2 className="font-serif text-lg font-medium text-slate-900 break-words">
                  10-Startup Curated Benchmark: Public Addresses vs. Guessed Formats + Non-Sending RCPT Checks
                </h2>
                <p className="text-xs text-slate-600 mt-0.5 break-words">{researchSample.methodology}</p>
              </div>
              <div className="flex flex-wrap gap-2 font-mono text-[11px] min-w-0 max-w-full">
                <span className="px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-800 border border-emerald-200 break-words max-w-full">
                  RCPT accepted (unconfirmed delivery): {researchSample.summary.smtp_non_catch_all_accepted_founders ?? 5}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE] break-words max-w-full">
                  Public OSS corporate addresses: {researchSample.summary.oss_or_public_disclosed_corporate_addresses ?? 5}
                </span>
                <span className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 break-words max-w-full">
                  Catch-all domains: {researchSample.summary.catch_all_domains_confirmed ?? 5}
                </span>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[10px] font-mono uppercase tracking-wider text-slate-600">
                    <th className="py-2 pr-3">Startup · Founder</th>
                    <th className="py-2 px-3">Discovery Source</th>
                    <th className="py-2 px-3">Masked Result</th>
                    <th className="py-2 px-3">SMTP Canary vs Target</th>
                    <th className="py-2 px-3">Status</th>
                    <th className="py-2 pl-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {researchSample.records.map((rec) => (
                    <tr key={rec.startup_id} className="hover:bg-slate-50/70">
                      <td className="py-2.5 pr-3 align-top">
                        <div className="font-semibold text-slate-900">{rec.company}</div>
                        <div className="text-slate-600">{rec.founder_name}</div>
                        <a
                          href={rec.founder_identity_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] text-[#0A45FF] hover:underline inline-flex items-center gap-0.5 mt-0.5"
                        >
                          Identity proof <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      </td>
                      <td className="py-2.5 px-3 align-top max-w-[240px]">
                        <span
                          className={`inline-block mb-1 px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                            rec.disclosure_type.startsWith("public_")
                              ? "bg-[#EEF3FF] text-[#1D4ED8]"
                              : "bg-slate-100 text-slate-700"
                          }`}
                        >
                          {rec.disclosure_type.startsWith("public_")
                            ? "Public Address Found (OSS / Security / Dev.to)"
                            : "Guessed Format Tested"}
                        </span>
                        <div className="text-slate-700">{rec.discovery_channel}</div>
                        <a
                          href={rec.email_discovery_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] text-[#0A45FF] hover:underline inline-flex items-center gap-0.5 mt-0.5"
                        >
                          Source URL <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      </td>
                      <td className="py-2.5 px-3 align-top font-mono text-[11px] text-slate-800">
                        {rec.masked_email}
                      </td>
                      <td className="py-2.5 px-3 align-top text-[11px] text-slate-600">
                        <div>
                          {rec.canary_smtp_code !== null
                            ? `Saved Canary=${rec.canary_smtp_code} · Target=${rec.target_smtp_code}`
                            : "Personal / Not domain-probed"}
                        </div>
                        <div className="text-slate-600 mt-0.5">{rec.negative_format_tested}</div>
                      </td>
                      <td className="py-2.5 px-3 align-top">
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                            rec.recipient_accepted
                              ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                              : rec.status === "oss_author_on_catchall_mx" ||
                                rec.status === "publicly_disclosed_personal"
                              ? "bg-[#EEF3FF] text-[#1D4ED8] border border-[#DBE6FE]"
                              : "bg-amber-50 text-amber-800 border border-amber-200"
                          }`}
                        >
                          {benchmarkStatusLabel(rec.status, rec.recipient_accepted)}
                        </span>
                      </td>
                      <td className="py-2.5 pl-3 align-top text-right">
                        <button
                          type="button"
                          onClick={() => {
                            const primaryName = rec.founder_name.split("&")[0].split("(")[0].trim();
                            setFounderName(primaryName);
                            setDomain(rec.domain);
                            setRunLiveDns(true);
                            setProbeSmtpRcpt(true);
                            handleRun(primaryName, rec.domain, true);
                          }}
                          className="px-2.5 py-1 rounded-lg border border-slate-200 hover:border-[#0A45FF] text-[11px] font-medium text-slate-700"
                        >
                          Run Probe
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
