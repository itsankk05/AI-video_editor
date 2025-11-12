import type { ChangeEvent, FormEvent } from 'react';
import { useEffect, useMemo, useRef, useState } from 'react';
import SubtitleOverlay from './components/SubtitleOverlay';
import { exportSession, fetchSession, sendPrompt, uploadVideo } from './lib/api';
import type { SessionSnapshot, SubtitleSegment, SubtitleStyle } from './types';

const ACCEPTED_TYPES = 'video/mp4,video/quicktime,video/x-m4v,video/webm,video/x-matroska';
const DEFAULT_STYLE: SubtitleStyle = {
  font: 'Arial',
  size: 42,
  color: '#FFFFFF',
  outline_color: '#000000',
  position: 'bottom',
};

const formatTime = (value: number) => {
  const minutes = Math.floor(value / 60)
    .toString()
    .padStart(2, '0');
  const seconds = Math.floor(value % 60)
    .toString()
    .padStart(2, '0');
  return `${minutes}:${seconds}`;
};

function App() {
  const fileInput = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);

  const [session, setSession] = useState<SessionSnapshot | null>(null);
  const [sessionId, setSessionId] = useState('');
  const [uploading, setUploading] = useState(false);
  const [sendingPrompt, setSendingPrompt] = useState(false);
  const [prompt, setPrompt] = useState('');
  const [styleDraft, setStyleDraft] = useState<SubtitleStyle>(DEFAULT_STYLE);
  const [styleDirty, setStyleDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [exportUrl, setExportUrl] = useState<string | null>(null);

  const subtitles = session?.session.subtitles ?? [];

  useEffect(() => {
    if (session) {
      setStyleDraft(session.session.defaults);
      setStyleDirty(false);
    }
  }, [session?.session.id, session?.session.defaults]);

  useEffect(() => {
    if (!session) {
      setStyleDraft(DEFAULT_STYLE);
      setStyleDirty(false);
    }
  }, [session]);

  const handleUploadClick = () => fileInput.current?.click();

  const handleFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploading(true);
    setExportUrl(null);
    try {
      const uploadResult = await uploadVideo(file);
      setSessionId(uploadResult.session_id);
      const snapshot = await fetchSession(uploadResult.session_id);
      setSession(snapshot);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to upload video';
      setError(message);
    } finally {
      setUploading(false);
      event.target.value = '';
    }
  };

  const refreshSession = async (id: string) => {
    const snapshot = await fetchSession(id);
    setSession(snapshot);
  };

  const handlePromptSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!prompt.trim() || !sessionId) return;
    setSendingPrompt(true);
    setError(null);
    try {
      await sendPrompt(sessionId, {
        prompt,
        overrides: styleDirty ? styleDraft : undefined,
      });
      setPrompt('');
      await refreshSession(sessionId);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to process prompt';
      setError(message);
    } finally {
      setSendingPrompt(false);
    }
  };

  const handleExport = async () => {
    if (!sessionId) return;
    setExporting(true);
    setError(null);
    try {
      const exportResult = await exportSession(sessionId);
      const base = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';
      setExportUrl(`${base}${exportResult.download_url}`);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Export failed';
      setError(message);
    } finally {
      setExporting(false);
    }
  };

  const handleStyleChange = (field: keyof SubtitleStyle, value: string | number) => {
    setStyleDraft((previous) => ({
      ...previous,
      [field]: field === 'size' ? Number(value) : value,
    }));
    setStyleDirty(true);
  };

  const resetStyle = () => {
    if (!session) return;
    setStyleDraft(session.session.defaults);
    setStyleDirty(false);
  };

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  };

  const segmentsPreview: SubtitleSegment[] = useMemo(() => subtitles.slice(-8).reverse(), [subtitles]);
  const history = useMemo(() => [...(session?.session.history ?? [])].reverse(), [session?.session.history]);
  const canSendPrompt = Boolean(prompt.trim() && sessionId && !sendingPrompt);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>Chat-based Subtitle Editor</h1>
          <p>Upload a clip, describe the subtitles you need, and iterate with chat prompts.</p>
        </div>
        <div className="header-actions">
          <button className="upload-btn" onClick={handleUploadClick} disabled={uploading}>
            {uploading ? 'Uploading…' : session ? 'Replace video' : 'Upload video'}
          </button>
          <input
            ref={fileInput}
            type="file"
            accept={ACCEPTED_TYPES}
            className="hidden-input"
            onChange={handleFileChange}
          />
          {session && (
            <button
              className="secondary-btn"
              onClick={() => {
                setSession(null);
                setSessionId('');
                setPrompt('');
                setExportUrl(null);
              }}
            >
              Reset session
            </button>
          )}
        </div>
      </header>

      {error && <div className="banner banner--error">{error}</div>}

      {!session && !uploading && (
        <section className="empty-state">
          <p>Drop in a video to get started.</p>
        </section>
      )}

      {session && (
        <div className="workspace">
          <section className="video-panel">
            <div className="video-wrapper">
              <video
                key={session.video_url}
                ref={videoRef}
                src={`${import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'}${session.video_url}`}
                controls
                onTimeUpdate={handleTimeUpdate}
              />
              <SubtitleOverlay currentTime={currentTime} segments={subtitles} />
            </div>
            <div className="session-meta">
              <div>
                <strong>Session ID:</strong> {session.session.id}
              </div>
              <div>
                <strong>Duration:</strong> {session.session.duration ? formatTime(session.session.duration) : 'Unknown'}
              </div>
              <div>
                <strong>Subtitles:</strong> {subtitles.length}
              </div>
            </div>
            <div className="style-panel">
              <div className="panel-header">
                <h3>Default styling</h3>
                <button className="text-link" onClick={resetStyle} disabled={!styleDirty}>
                  Reset to saved defaults
                </button>
              </div>
              <div className="style-grid">
                <label>
                  Font family
                  <input
                    value={styleDraft.font}
                    onChange={(event) => handleStyleChange('font', event.target.value)}
                  />
                </label>
                <label>
                  Size
                  <input
                    type="number"
                    min={12}
                    max={120}
                    value={styleDraft.size}
                    onChange={(event) => handleStyleChange('size', event.target.value)}
                  />
                </label>
                <label>
                  Fill color
                  <input
                    type="color"
                    value={styleDraft.color}
                    onChange={(event) => handleStyleChange('color', event.target.value)}
                  />
                </label>
                <label>
                  Outline color
                  <input
                    type="color"
                    value={styleDraft.outline_color}
                    onChange={(event) => handleStyleChange('outline_color', event.target.value)}
                  />
                </label>
                <label>
                  Position
                  <select
                    value={styleDraft.position}
                    onChange={(event) => handleStyleChange('position', event.target.value)}
                  >
                    <option value="top">Top</option>
                    <option value="middle">Middle</option>
                    <option value="bottom">Bottom</option>
                  </select>
                </label>
              </div>
              <small>
                Styling overrides are sent with the next prompt whenever this form differs from the saved defaults.
              </small>
            </div>
            <div className="segments-panel">
              <h3>Latest subtitle edits</h3>
              {segmentsPreview.length === 0 && <p className="muted">No subtitles yet.</p>}
              <ul>
                {segmentsPreview.map((segment) => (
                  <li key={segment.id}>
                    <span>
                      {formatTime(segment.start)} – {formatTime(segment.end)}
                    </span>
                    <span>{segment.text}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div className="export-panel">
              <button className="accent-btn" disabled={exporting || !subtitles.length} onClick={handleExport}>
                {exporting ? 'Exporting…' : 'Export video'}
              </button>
              {exportUrl && (
                <a className="text-link" href={exportUrl} target="_blank" rel="noreferrer">
                  Download latest export
                </a>
              )}
            </div>
          </section>

          <section className="chat-panel">
            <div className="history">
              {history.length === 0 && <p className="muted">No prompts yet.</p>}
              {history.map((entry) => (
                <article key={`${entry.created_at}-${entry.prompt.slice(0, 8)}`} className="chat-turn">
                  <div>
                    <strong>You</strong>
                    <p>{entry.prompt}</p>
                  </div>
                  <div>
                    <strong>Planner</strong>
                    <p>{entry.response}</p>
                    {(() => {
                      const updatedCount = entry.updates?.length ?? 0;
                      const addedCount = entry.segments?.length ?? 0;
                      if (updatedCount > 0) {
                        return <small>{updatedCount} segment{updatedCount === 1 ? '' : 's'} updated</small>;
                      }
                      if (addedCount > 0) {
                        return <small>{addedCount} segment{addedCount === 1 ? '' : 's'} added</small>;
                      }
                      return <small>No changes recorded</small>;
                    })()}
                  </div>
                </article>
              ))}
            </div>
            <form className="composer" onSubmit={handlePromptSubmit}>
              <label>
                Prompt
                <textarea
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  placeholder="Describe the subtitle timing, tone, and styling"
                  rows={5}
                />
              </label>
              <button className="accent-btn" type="submit" disabled={!canSendPrompt}>
                {sendingPrompt ? 'Thinking…' : 'Send prompt'}
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}

export default App;
