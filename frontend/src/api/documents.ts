import type { ApiResponse, DocumentItem, ReviewConfigurationInput, ReviewOptions, UploadTask } from '@/types/api'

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

const CONTRACT_REVIEW_EXECUTION_SKILL = 'commercial-legal.review'

export async function getReviewOptions(): Promise<ReviewOptions> {
  const response = await http.get<ApiResponse<ReviewOptions>>('/review-options')
  return response.data.data
}

export async function uploadDocument(
  file: File,
  review: ReviewConfigurationInput,
): Promise<UploadTask> {
  const form = new FormData()
  form.append('file', file)
  form.append('skill', CONTRACT_REVIEW_EXECUTION_SKILL)
  form.append('skillId', review.skillId)
  form.append('reviewMode', review.reviewMode)
  review.focusDimensions.forEach((value) => form.append('focusDimensions', value))
  review.customTopics.forEach((value) => form.append('customTopics', value))
  const response = await http.post<ApiResponse<UploadTask>>('/documents/upload', form)
  return response.data.data
}

export async function deleteDocument(documentId: number): Promise<void> {
  await http.delete<ApiResponse<null>>(`/documents/${documentId}`)
}
