import { fileUrl } from "../api.js";
import { AlertIcon, AudioIcon, CheckIcon, VideoIcon } from "./Icons.jsx";
import ProgressRing from "./ProgressRing.jsx";

const COPY = {
  video: { title: "Video", Icon: VideoIcon, start: "Download video", working: "Downloading video" },
  audio: { title: "Audio", Icon: AudioIcon, start: "Extract audio", working: "Extracting audio" },
};

const LABELS = { mp4: "MP4", webm: "WebM", mkv: "MKV", mp3: "MP3", m4a: "M4A", wav: "WAV" };

const primary =
  "flex w-full items-center justify-center rounded-full bg-brand py-3.5 text-base font-semibold text-white transition-opacity disabled:opacity-50";
const secondary =
  "flex w-full items-center justify-center rounded-full bg-brand/10 py-3.5 text-base font-semibold text-brand transition-opacity disabled:opacity-50";
const selectClass = "min-w-0 rounded-full bg-canvas px-4 py-2 text-base font-semibold disabled:opacity-60";

function Choice({ label, children }) {
  return (
    <label className="flex items-center justify-between gap-3">
      <span className="text-sm text-muted">{label}</span>
      {children}
    </label>
  );
}

function idleHint(kind, format, hasQualities) {
  if (kind === "audio") return format === "wav" ? "Uncompressed, so the file is large." : "192 kbps";
  if (format === "webm") return "WebM can take longer to prepare.";
  return hasQualities ? "Pick a format and quality." : "Pick a format.";
}

/**
 * One output (video or audio) with its own format choice and progress ring.
 * phase: idle | queued | working | done | failed
 */
export default function OutputCard({ kind, analysis, phase, job, format, onFormat, quality, onQuality, onStart, onReset }) {
  const { title, Icon, start, working } = COPY[kind];
  const available = analysis ? (kind === "video" ? analysis.can_video : analysis.can_audio) : false;
  const formats = analysis?.formats?.[kind] ?? [];
  const hasQualities = kind === "video" && Boolean(analysis) && analysis.qualities.length > 0;
  const percent = Math.round((job?.progress ?? 0) * 100);
  const busy = phase === "queued" || phase === "working";
  const waiting = phase === "queued" || (phase === "working" && percent === 0);

  let ringValue = 0;
  if (phase === "working") ringValue = job.progress;
  if (phase === "done" || phase === "failed") ringValue = 1;

  let centre = <Icon className="h-8 w-8 text-brand" />;
  if (waiting) centre = <Icon className="h-8 w-8 text-muted" />;
  if (phase === "working" && percent > 0) centre = <span className="text-xl font-bold">{percent}%</span>;
  if (phase === "done") centre = <CheckIcon className="h-10 w-10 text-brand" />;
  if (phase === "failed") centre = <AlertIcon className="h-10 w-10 text-danger" />;

  let note = idleHint(kind, format, hasQualities);
  if (!analysis) note = "Analyze a link to enable this.";
  else if (!available) note = kind === "audio" ? "Audio can't be extracted from this link." : "Video isn't available from this link.";
  else if (phase === "queued") note = "Starting";
  else if (phase === "working") note = working;
  else if (phase === "done") note = job.filename;
  else if (phase === "failed") note = job.error;

  const showChoices = available && phase !== "done";

  return (
    <section className="flex flex-col rounded-card bg-surface p-5 shadow-card sm:p-6">
      <ProgressRing
        size={112}
        value={ringValue}
        indeterminate={waiting}
        tone={phase === "failed" ? "danger" : "brand"}
      >
        {centre}
      </ProgressRing>

      <div className="mt-4 text-center" aria-live="polite">
        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="mt-1 line-clamp-3 break-words text-sm text-muted">{note}</p>
      </div>

      {showChoices && (
        <div className="mt-4 flex flex-col gap-3">
          <Choice label="Format">
            <select value={format} disabled={busy} onChange={(event) => onFormat(event.target.value)} className={selectClass}>
              {formats.map((id) => (
                <option key={id} value={id}>
                  {LABELS[id] ?? id.toUpperCase()}
                </option>
              ))}
            </select>
          </Choice>
          {hasQualities && (
            <Choice label="Quality">
              <select value={quality} disabled={busy} onChange={(event) => onQuality(event.target.value)} className={selectClass}>
                <option value="best">Best available</option>
                {analysis.qualities.map((height) => (
                  <option key={height} value={String(height)}>
                    {height}p
                  </option>
                ))}
              </select>
            </Choice>
          )}
        </div>
      )}

      <div className="mt-auto pt-4">
        {phase === "done" ? (
          <>
            <a href={fileUrl(job.download_url)} download className={primary}>
              Save file
            </a>
            <button type="button" onClick={onReset} className="mt-2 w-full rounded-full py-2 text-sm font-semibold text-brand">
              Start over
            </button>
          </>
        ) : (
          <button type="button" onClick={onStart} disabled={!analysis || !available || busy} className={secondary}>
            {busy ? "Working…" : phase === "failed" ? "Try again" : start}
          </button>
        )}
      </div>
    </section>
  );
}
