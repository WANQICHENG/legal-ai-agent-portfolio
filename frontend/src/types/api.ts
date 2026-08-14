export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export interface LoginResponse {
  token: string
}

export interface DocumentItem {
  id: number
  userId: number
  filename: string
  documentId: string
  status: string
  createdAt: string
  taskId: number | null
}

export interface UploadTask {
  documentId: number
  vectorDocumentId: string
  taskId: number
  status: TaskStatus
}

export type TaskStatus = 'PENDING' | 'PROCESSING' | 'SUCCESS' | 'FAILED'

export interface AnalysisTask {
  id: number
  status: TaskStatus
  progress: string
  result: string | null
}
