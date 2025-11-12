export type SubtitlePosition = 'top' | 'middle' | 'bottom';

export interface SubtitleStyle {
  font: string;
  size: number;
  color: string;
  outline_color: string;
  position: SubtitlePosition;
}

export interface SubtitleSegment {
  id: string;
  start: number;
  end: number;
  text: string;
  style: SubtitleStyle;
}

export interface SubtitleStylePatch {
  font?: string;
  size?: number;
  color?: string;
  outline_color?: string;
  position?: SubtitlePosition;
}

export interface SubtitleUpdate {
  id: string;
  text?: string;
  start?: number;
  end?: number;
  style?: SubtitleStylePatch;
}

export interface HistoryEntry {
  prompt: string;
  response: string;
  segments?: SubtitleSegment[];
  updates?: SubtitleUpdate[];
  created_at: string;
}

export interface EditingSession {
  id: string;
  video_path: string;
  video_filename: string;
  subtitles: SubtitleSegment[];
  history: HistoryEntry[];
  created_at: string;
  updated_at: string;
  defaults: SubtitleStyle;
  duration?: number;
}

export interface SessionSnapshot {
  session: EditingSession;
  video_url: string;
}

export interface UploadResponse {
  session_id: string;
  video_url: string;
}

export interface PromptResponse {
  message: string;
  updates: SubtitleUpdate[];
  subtitles: SubtitleSegment[];
}

export interface ExportResponse {
  download_url: string;
  filename: string;
}
