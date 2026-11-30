import axios from 'axios'

/** Only fixed public text is rendered, never backend exception bodies. */
export function uiErrorMessage(error: unknown, fallback = '暂时无法完成操作，请稍后重试。'): string {
  if (!axios.isAxiosError(error)) return fallback
  const status = error.response?.status
  if (status === 401) return '登录已失效，请重新登录后继续。'
  if (status === 403 || status === 404) return '内容不存在或您没有访问权限，请返回合同列表确认。'
  if (status === 409) return '当前状态暂不允许此操作，请刷新后确认。'
  if (status === 413) return '文件超过服务允许的大小，请压缩或拆分后重试。'
  if (status === 400 || status === 422) return '文件或审查配置不符合要求，请检查后重试。'
  if (status === 429) return '请求较频繁，请稍后再试。'
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') return '等待响应超时，结果可能仍在处理中。请先到合同列表确认，避免重复提交。'
  if (!error.response) return '网络连接中断，请检查网络后重试。'
  return fallback
}
