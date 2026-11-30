import { http } from './http'
import type { ApiResponse, ReviewConfigurationInput } from '@/types/api'
import type { ProductReviewSelection, ReviewType } from '@/types/review-types'

export async function getReviewTypes(): Promise<ReviewType[]> {
  const response = await http.get<ApiResponse<ReviewType[]>>('/review-types')
  return response.data.data
}

export async function resolveReviewType(selection: ProductReviewSelection): Promise<ReviewConfigurationInput> {
  const response = await http.post<ApiResponse<ReviewConfigurationInput>>(
    `/review-types/${encodeURIComponent(selection.reviewTypeId)}/selection`,
    { reviewMode: selection.reviewMode, focusDimensions: selection.focusDimensions },
  )
  return response.data.data
}
