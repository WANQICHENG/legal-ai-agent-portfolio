export interface PdfTextItem {
  str: string
  transform: number[]
  width: number
  height: number
}

export interface IndexedTextItem {
  itemIndex: number
  text: string
  normalizedText: string
  originalItem: PdfTextItem
}

export interface PageTextIndex {
  normalizedText: string
  charToItemIndex: number[]
  items: IndexedTextItem[]
}

export interface ExactTextMatch {
  start: number
  end: number
  itemIndexes: number[]
}

const PDF_LAYOUT_WHITESPACE = /[ \n\r\t\u00a0\u3000]/g

export function normalizePdfTextForMatch(text: string): string {
  return text.normalize('NFKC').replace(PDF_LAYOUT_WHITESPACE, '')
}

export function buildPageTextIndex(textItems: readonly PdfTextItem[]): PageTextIndex {
  const items: IndexedTextItem[] = []
  const normalizedParts: string[] = []
  const charToItemIndex: number[] = []

  textItems.forEach((originalItem, itemIndex) => {
    const normalizedText = normalizePdfTextForMatch(originalItem.str)
    items.push({
      itemIndex,
      text: originalItem.str,
      normalizedText,
      originalItem,
    })
    normalizedParts.push(normalizedText)
    for (let index = 0; index < normalizedText.length; index += 1) {
      charToItemIndex.push(itemIndex)
    }
  })

  const normalizedText = normalizedParts.join('')
  if (normalizedText.length !== charToItemIndex.length) {
    throw new Error('Invalid PDF page text index')
  }

  return { normalizedText, charToItemIndex, items }
}

export function mapMatchToItemIndexes(
  charToItemIndex: readonly number[],
  start: number,
  end: number,
): number[] {
  if (start < 0 || end <= start || end > charToItemIndex.length) return []
  return [...new Set(charToItemIndex.slice(start, end))]
}

export function findExactMatches(pageIndex: PageTextIndex, quote: string): ExactTextMatch[] {
  const normalizedQuote = normalizePdfTextForMatch(quote)
  if (!normalizedQuote) return []

  const matches: ExactTextMatch[] = []
  let searchFrom = 0
  while (searchFrom <= pageIndex.normalizedText.length - normalizedQuote.length) {
    const start = pageIndex.normalizedText.indexOf(normalizedQuote, searchFrom)
    if (start === -1) break
    const end = start + normalizedQuote.length
    matches.push({
      start,
      end,
      itemIndexes: mapMatchToItemIndexes(pageIndex.charToItemIndex, start, end),
    })
    searchFrom = start + 1
  }
  return matches
}
