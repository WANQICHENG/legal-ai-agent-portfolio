<script setup lang="ts">
import axios from 'axios'
import {
  GlobalWorkerOptions,
  getDocument,
  type PDFDocumentLoadingTask,
  type PDFDocumentProxy,
  type RenderTask,
} from 'pdfjs-dist'
import pdfWorker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { getDocumentContent } from '@/api/documents'

interface PreviewError {
  title: string
  description: string
}

const props = defineProps<{
  documentId: number
  filename: string
  targetPage: number | null
}>()

const emit = defineEmits<{
  pageChange: [page: number]
  pageCountChange: [pageCount: number]
  targetPageInvalid: [message: string]
}>()

GlobalWorkerOptions.workerSrc = pdfWorker

const pdfAssetBaseUrl = `${import.meta.env.BASE_URL}pdfjs/`
const cMapUrl = `${pdfAssetBaseUrl}cmaps/`
const standardFontDataUrl = `${pdfAssetBaseUrl}standard_fonts/`
const wasmUrl = `${pdfAssetBaseUrl}wasm/`
const canvas = ref<HTMLCanvasElement>()
const canvasHost = ref<HTMLElement>()
const loading = ref(true)
const loadError = ref<PreviewError>()
const renderError = ref('')
const currentPage = ref(0)
const totalPages = ref(0)

let pdfDocument: PDFDocumentProxy | undefined
let pdfLoadingTask: PDFDocumentLoadingTask | undefined
let activeRenderTask: RenderTask | undefined
let requestController: AbortController | undefined
let resizeObserver: ResizeObserver | undefined
let renderQueue: Promise<void> = Promise.resolve()
let renderRequestId = 0
let loadRequestId = 0
let lastHostWidth = 0
let disposed = false

function isRenderCancellation(error: unknown): boolean {
  return error instanceof Error && error.name === 'RenderingCancelledException'
}

function describeRequestError(error: unknown): PreviewError {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 401) {
      return {
        title: '登录状态已失效',
        description: '请重新登录后查看原始合同。',
      }
    }
    if (error.response?.status === 404) {
      return {
        title: '原始合同暂不可预览',
        description: '该文档可能创建于原文件持久化功能启用之前，仍可查看风险报告与引用证据。',
      }
    }
    if (!error.response) {
      return {
        title: '合同文件加载失败',
        description: '网络连接异常，请稍后重试。',
      }
    }
  }
  return {
    title: '合同文件加载失败',
    description: '暂时无法读取原始合同，请稍后重试。',
  }
}

async function releasePdfResources(): Promise<void> {
  renderRequestId += 1
  activeRenderTask?.cancel()
  activeRenderTask = undefined
  await renderQueue.catch(() => undefined)

  const loadingTask = pdfLoadingTask
  pdfLoadingTask = undefined
  if (loadingTask) {
    await loadingTask.destroy().catch(() => undefined)
  }

  const document = pdfDocument
  pdfDocument = undefined
  if (document) {
    await document.destroy().catch(() => undefined)
  }
}

async function renderPage(pageNumber: number, requestId: number): Promise<void> {
  const document = pdfDocument
  const targetCanvas = canvas.value
  const host = canvasHost.value
  if (!document || !targetCanvas || !host || requestId !== renderRequestId) return

  try {
    const page = await document.getPage(pageNumber)
    if (requestId !== renderRequestId || disposed) return

    const baseViewport = page.getViewport({ scale: 1 })
    const availableWidth = Math.max(240, host.clientWidth - 32)
    const cssScale = Math.min(1.55, Math.max(0.35, availableWidth / baseViewport.width))
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 2)
    const viewport = page.getViewport({ scale: cssScale * pixelRatio })

    targetCanvas.width = Math.floor(viewport.width)
    targetCanvas.height = Math.floor(viewport.height)
    targetCanvas.style.width = `${Math.floor(viewport.width / pixelRatio)}px`
    targetCanvas.style.height = `${Math.floor(viewport.height / pixelRatio)}px`

    const task = page.render({ canvas: targetCanvas, viewport })
    activeRenderTask = task
    await task.promise
    if (requestId !== renderRequestId || disposed) return

    currentPage.value = pageNumber
    renderError.value = ''
    emit('pageChange', pageNumber)
  } catch (error: unknown) {
    if (isRenderCancellation(error) || requestId !== renderRequestId || disposed) return
    renderError.value = '当前 PDF 页面渲染失败，请重试。'
  } finally {
    if (requestId === renderRequestId) activeRenderTask = undefined
  }
}

function scheduleRender(pageNumber: number): Promise<void> {
  const requestId = ++renderRequestId
  activeRenderTask?.cancel()
  renderQueue = renderQueue
    .catch(() => undefined)
    .then(async () => {
      if (requestId !== renderRequestId || disposed) return
      await renderPage(pageNumber, requestId)
    })
  return renderQueue
}

async function goToPage(pageNumber: number): Promise<void> {
  if (!Number.isInteger(pageNumber) || pageNumber < 1 || pageNumber > totalPages.value) {
    const message = '引用页码超出文档范围'
    renderError.value = message
    emit('targetPageInvalid', message)
    return
  }
  await scheduleRender(pageNumber)
}

async function loadPdf(): Promise<void> {
  const requestId = ++loadRequestId
  requestController?.abort()
  requestController = new AbortController()
  loading.value = true
  loadError.value = undefined
  renderError.value = ''
  currentPage.value = 0
  totalPages.value = 0
  emit('pageCountChange', 0)
  await releasePdfResources()

  let bytes: ArrayBuffer
  try {
    bytes = await getDocumentContent(props.documentId, requestController.signal)
  } catch (error: unknown) {
    if (requestId !== loadRequestId || disposed || axios.isCancel(error)) return
    loadError.value = describeRequestError(error)
    loading.value = false
    return
  }

  if (requestId !== loadRequestId || disposed) return

  try {
    if (bytes.byteLength === 0) throw new Error('Empty PDF data')
    pdfLoadingTask = getDocument({
      data: new Uint8Array(bytes),
      cMapUrl,
      cMapPacked: true,
      standardFontDataUrl,
      wasmUrl,
    })
    const document = await pdfLoadingTask.promise
    if (requestId !== loadRequestId || disposed) {
      await document.destroy().catch(() => undefined)
      return
    }
    pdfLoadingTask = undefined
    pdfDocument = document
    totalPages.value = document.numPages
    emit('pageCountChange', document.numPages)
    await nextTick()
    const initialPage = props.targetPage
    if (initialPage === null) {
      await scheduleRender(1)
    } else if (!Number.isInteger(initialPage) || initialPage < 1 || initialPage > document.numPages) {
      await scheduleRender(1)
      const message = '引用页码超出文档范围'
      renderError.value = message
      emit('targetPageInvalid', message)
    } else {
      await scheduleRender(initialPage)
    }
  } catch {
    if (requestId !== loadRequestId || disposed) return
    loadError.value = {
      title: 'PDF 文件无法预览',
      description: '文件内容无法被 PDF 阅读器解析，风险报告仍可正常查看。',
    }
  } finally {
    if (requestId === loadRequestId && !disposed) loading.value = false
  }
}

function previousPage() {
  if (currentPage.value > 1) void goToPage(currentPage.value - 1)
}

function nextPage() {
  if (currentPage.value < totalPages.value) void goToPage(currentPage.value + 1)
}

function retry() {
  void loadPdf()
}

watch(
  () => props.documentId,
  () => {
    if (!disposed) void loadPdf()
  },
)

watch(
  () => props.targetPage,
  (page) => {
    if (page === null || !pdfDocument || page === currentPage.value) return
    void goToPage(page)
  },
)

onMounted(() => {
  resizeObserver = new ResizeObserver((entries) => {
    const width = entries[0]?.contentRect.width ?? 0
    if (!pdfDocument || currentPage.value < 1 || Math.abs(width - lastHostWidth) < 8) return
    lastHostWidth = width
    void scheduleRender(currentPage.value)
  })
  if (canvasHost.value) resizeObserver.observe(canvasHost.value)
  void loadPdf()
})

onBeforeUnmount(() => {
  disposed = true
  loadRequestId += 1
  requestController?.abort()
  resizeObserver?.disconnect()
  void releasePdfResources()
})
</script>

<template>
  <el-card shadow="never" class="pdf-preview-card">
    <template #header>
      <div class="pdf-heading">
        <div class="pdf-title-copy">
          <span class="pdf-file-mark" aria-hidden="true">PDF</span>
          <div>
            <h2>原合同 PDF</h2>
            <p :title="filename">{{ filename }}</p>
          </div>
        </div>
        <span class="page-count">{{ totalPages ? `第 ${currentPage || 1} / ${totalPages} 页` : '页数读取中' }}</span>
      </div>
    </template>

    <div ref="canvasHost" class="pdf-canvas-host">
      <div v-if="loading" class="pdf-state" aria-live="polite">
        <span class="state-mark" aria-hidden="true">···</span>
        <strong>正在加载原始合同</strong>
        <span>PDF 内容通过安全接口读取</span>
      </div>

      <div v-else-if="loadError" class="pdf-state pdf-error-state" role="status">
        <span class="state-mark" aria-hidden="true">!</span>
        <strong>{{ loadError.title }}</strong>
        <span>{{ loadError.description }}</span>
        <el-button plain @click="retry">重新加载</el-button>
      </div>

      <canvas v-show="!loading && !loadError" ref="canvas" aria-label="合同 PDF 当前页"></canvas>
    </div>

    <el-alert
      v-if="renderError && !loadError"
      class="render-alert"
      :title="renderError"
      type="warning"
      :closable="false"
      show-icon
    />

    <div class="pdf-toolbar" aria-label="PDF 翻页控制">
      <el-button :disabled="loading || Boolean(loadError) || currentPage <= 1" @click="previousPage">
        上一页
      </el-button>
      <span>{{ totalPages ? `${currentPage || 1} / ${totalPages}` : '— / —' }}</span>
      <el-button
        :disabled="loading || Boolean(loadError) || currentPage < 1 || currentPage >= totalPages"
        @click="nextPage"
      >
        下一页
      </el-button>
    </div>
  </el-card>
</template>

<style scoped>
.pdf-preview-card { overflow: hidden; border-color: var(--border-color); border-radius: var(--radius-md); }
.pdf-preview-card :deep(.el-card__header) { padding: 16px 18px; border-bottom-color: var(--border-color); }
.pdf-preview-card :deep(.el-card__body) { padding: 0; }
.pdf-heading, .pdf-title-copy, .pdf-toolbar { display: flex; align-items: center; }
.pdf-heading { justify-content: space-between; gap: 14px; min-width: 0; }
.pdf-title-copy { gap: 11px; min-width: 0; }
.pdf-title-copy > div { min-width: 0; }
.pdf-title-copy h2 { margin: 0; font-size: 16px; }
.pdf-title-copy p { max-width: 280px; margin: 4px 0 0; overflow: hidden; color: var(--text-secondary); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
.pdf-file-mark { display: grid; flex: 0 0 auto; place-items: center; width: 36px; height: 36px; border: 1px solid #d8e4f2; border-radius: 8px; color: #2f6db5; background: #f0f6fd; font-size: 9px; font-weight: 800; letter-spacing: .04em; }
.page-count { flex: 0 0 auto; color: var(--text-secondary); font-size: 12px; font-weight: 650; }
.pdf-canvas-host { display: grid; min-height: 620px; place-items: start center; overflow: auto; padding: 16px; background: #edf1f5; }
.pdf-canvas-host canvas { display: block; max-width: 100%; height: auto; background: #fff; box-shadow: 0 4px 18px rgba(23, 32, 51, .12); }
.pdf-state { display: grid; align-self: center; justify-items: center; gap: 10px; max-width: 330px; padding: 42px 22px; color: var(--text-secondary); text-align: center; }
.pdf-state strong { color: var(--text-primary); font-size: 15px; }
.pdf-state span:not(.state-mark) { font-size: 13px; line-height: 1.7; }
.pdf-error-state .el-button { margin-top: 8px; }
.state-mark { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; color: #9a6700; background: #fff5d6; font-size: 20px; font-weight: 700; }
.render-alert { margin: 12px 14px 0; }
.pdf-toolbar { justify-content: space-between; gap: 12px; padding: 14px 16px; border-top: 1px solid var(--border-color); background: #fff; }
.pdf-toolbar span { color: var(--text-secondary); font-size: 13px; font-variant-numeric: tabular-nums; }

@media (max-width: 1020px) {
  .pdf-canvas-host { min-height: 520px; }
}

@media (max-width: 600px) {
  .pdf-heading { align-items: flex-start; }
  .pdf-title-copy p { max-width: min(52vw, 230px); }
  .page-count { padding-top: 3px; }
  .pdf-canvas-host { min-height: 430px; padding: 10px; }
  .pdf-toolbar { padding: 12px; }
}
</style>
