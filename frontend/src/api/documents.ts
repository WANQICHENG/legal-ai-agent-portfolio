import type { ApiResponse, DocumentItem, UploadTask } from '@/types/api'

import { http } from './http'

export async function listDocuments(): Promise<DocumentItem[]> {
  const response = await http.get<ApiResponse<DocumentItem[]>>('/documents')
  return response.data.data
}

export async function getDocumentContent(documentId: number, signal?: AbortSignal): Promise<ArrayBuffer> {
  const response = await http.get<ArrayBuffer>(`/documents/${documentId}/content`, {
    responseType: 'arraybuffer',
    signal,
  })
  return response.data
}

export async function uploadDocument(file: File, skill: string): Promise<UploadTask> {
  const form = new FormData()
  form.append('file', file)
  form.append('skill', skill)
  const response = await http.post<ApiResponse<UploadTask>>('/documents/upload', form)
  return response.data.data
}

export async function deleteDocument(documentId: number): Promise<void> {
  await http.delete<ApiResponse<null>>(`/documents/${documentId}`)
}
