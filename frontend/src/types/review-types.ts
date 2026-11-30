import type { ReviewDimensionOption, SceneSkillId } from './api'

export type ProductReviewMode = 'comprehensive' | 'risk_scan' | 'clause_focused' | 'revision_advice'
export interface ReviewType {
  review_type_id: string
  display_name: string
  description: string
  supported_contract_types: string[]
  default_skill_id: SceneSkillId
  available_review_modes: ProductReviewMode[]
  review_dimensions: ReviewDimensionOption[]
  review_modes: {
    id: ProductReviewMode
    display_name: string
    description: string
    enabled: boolean
    runtime_mode: string | null
    requires_focus_dimensions: boolean
  }[]
}
export interface ProductReviewSelection {
  reviewTypeId: string
  reviewMode: ProductReviewMode
  focusDimensions: string[]
}
