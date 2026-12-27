import { useEffect, useState } from "react";
import { analyzeLink, createJob, fileUrl, getJob } from "./api.js";
import OutputCard from "./components/OutputCard.jsx";
import ResultCard from "./components/ResultCard.jsx";
import SupportedCard from "./components/SupportedCard.jsx";
import UrlCard from "./components/UrlCard.jsx";

const KINDS = ["video", "audio"];
const NO_JOBS = { video: null, audio: null };
const NOT_STARTING = { video: false, audio: false };

// Start several downloads from one click. Browsers may ask once to allow multiple downloads.
function saveFiles(urls) {
  urls.forEach((href, index) => {
    setTimeout(() => {
      const link = document.createElement("a");
      link.href = href;
      link.download = "";
      document.body.appendChild(link);
      link.click();
      link.remove();
    }, index * 500);
  });
}

// Poll the server while a job is running.
function useJobPolling(job, update) {
  const id = job?.id;
  const status = job?.status;
  useEffect(() => {
    if (!id || (status !== "queued" && status !== "working")) return undefined;
    const timer = setInterval(async () => {
      try {
        update(await getJob(id));
      } catch (error) {
        update((current) => ({ ...current, status: "failed", error: error.message }));
      }
    }, 800);
    return () => clearInterval(timer);
  }, [id, status]); // eslint-disable-line react-hooks/exhaustive-deps
}

export default function App() {
  const [url, setUrl] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState("");
  const [quality, setQuality] = useState("best");
  const [formats, setFormats] = useState({ video: "mp4", audio: "mp3" });
  const [jobs, setJobs] = useState(NO_JOBS);
  const [starting, setStarting] = useState(NOT_STARTING);

  const setJob = (kind, value) =>
    setJobs((current) => ({ ...current, [kind]: typeof value === "function" ? value(current[kind]) : value }));

  useJobPolling(jobs.video, (value) => setJob("video", value));
  useJobPolling(jobs.audio, (value) => setJob("audio", value));

  const phases = Object.fromEntries(
    KINDS.map((kind) => [kind, starting[kind] ? "queued" : jobs[kind] ? jobs[kind].status : "idle"])
  );

  const canStart = (kind) =>
    Boolean(analysis) &&
    (kind === "video" ? analysis.can_video : analysis.can_audio) &&
    !["queued", "working", "done"].includes(phases[kind]);

  async function handleAnalyze() {
    setAnalyzing(true);
    setAnalyzeError("");
    setAnalysis(null);
    setJobs(NO_JOBS);
    try {
      setAnalysis(await analyzeLink(url.trim()));
      setQuality("best");
    } catch (error) {
      setAnalyzeError(error.message);
    } finally {
      setAnalyzing(false);
    }
  }

  async function startJob(kind) {
    setStarting((current) => ({ ...current, [kind]: true }));
    setJob(kind, null);
    try {
      const created = await createJob({
        url: analysis.url,
        kind,
        format: formats[kind],
        quality: kind === "video" ? quality : null,
      });
      setJob(kind, created);
    } catch (error) {
      setJob(kind, { id: "", status: "failed", progress: 0, kind, error: error.message });
    } finally {
      setStarting((current) => ({ ...current, [kind]: false }));
    }
  }

  const startBoth = () => Promise.all(KINDS.filter(canStart).map(startJob));
  const saveBoth = () => saveFiles(KINDS.map((kind) => fileUrl(jobs[kind].download_url)));
  const bothDone = KINDS.every((kind) => phases[kind] === "done");
  const anyBusy = KINDS.some((kind) => phases[kind] === "queued" || phases[kind] === "working");

  return (
    <div className="mx-auto min-h-screen max-w-5xl px-4 pb-16 pt-14 sm:px-6 sm:pt-24">
      <header className="mb-8 sm:mb-12">
        <h1 className="bg-gradient-to-r from-brand to-brand-cyan bg-clip-text text-5xl font-bold leading-tight tracking-tight text-transparent sm:text-6xl">
          Downloder
        </h1>
        <p className="mt-2 max-w-md text-lg text-muted">Paste a link to save the video, the audio, or both.</p>
      </header>

      <main className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
        <div className="flex flex-col gap-4">
          <UrlCard url={url} onChange={setUrl} onAnalyze={handleAnalyze} busy={analyzing} error={analyzeError} />
          {analysis && <ResultCard key={analysis.url} analysis={analysis} />}

          {analysis && (
            <button
              type="button"
              onClick={bothDone ? saveBoth : startBoth}
              disabled={!bothDone && !KINDS.some(canStart)}
              className="w-full rounded-full bg-brand py-3.5 text-base font-semibold text-white transition-opacity disabled:opacity-50"
            >
              {bothDone ? "Save both" : anyBusy ? "Working…" : "Download both"}
            </button>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            {KINDS.map((kind) => (
              <OutputCard
                key={kind}
                kind={kind}
                analysis={analysis}
                phase={phases[kind]}
                job={jobs[kind]}
                format={formats[kind]}
                onFormat={(value) => setFormats((current) => ({ ...current, [kind]: value }))}
                quality={quality}
                onQuality={setQuality}
                onStart={() => startJob(kind)}
                onReset={() => setJob(kind, null)}
              />
            ))}
          </div>
        </div>

        <div className="lg:sticky lg:top-6">
          <SupportedCard />
        </div>
      </main>

      <footer className="mt-10 text-sm text-muted">Only save media you own or have permission to download.</footer>
    </div>
  );
}
