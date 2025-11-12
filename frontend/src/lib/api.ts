import type { ExportResponse, PromptResponse, SessionSnapshot, SubtitleStyle, UploadResponse } from '../types';

const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000';

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || 'Request failed');
  }
  return response.json() as Promise<T>;
}

export async function uploadVideo(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append('file', file);
  const response = await fetch(`${API_BASE}/api/upload`, {
    method: 'POST',
    body: form,
  });
  return handleResponse<UploadResponse>(response);
}

export async function fetchSession(sessionId: string): Promise<SessionSnapshot> {
  const response = await fetch(`${API_BASE}/api/session/${sessionId}`);
  return handleResponse<SessionSnapshot>(response);
}

interface PromptPayload {
  prompt: string;
  overrides?: SubtitleStyle;
}

export async function sendPrompt(sessionId: string, payload: PromptPayload): Promise<PromptResponse> {
  const response = await fetch(`${API_BASE}/api/session/${sessionId}/prompt`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse<PromptResponse>(response);
}

export async function exportSession(sessionId: string): Promise<ExportResponse> {
  const response = await fetch(`${API_BASE}/api/session/${sessionId}/export`, {
    method: 'POST',
  });
  return handleResponse<ExportResponse>(response);
}
