/** Public reading shortcuts only. Never sent as model instructions or API messages. */
export const followUpTopics = [
  { id: 'risk', label: '为什么这个条款有风险？', english: 'Explain this issue.' },
  { id: 'revision', label: '如何修改这个条款？', english: 'How can I modify this clause?' },
  { id: 'buyer', label: '买方需要关注哪些风险？', english: 'What is the risk for buyer?' },
] as const

export const followUpReadingTopics: Record<string, string> = {
  ...Object.fromEntries(followUpTopics.map(item => [item.id, item.label])),
  party_a: '如果我是甲方应该怎么修改？',
  law: '查看相关法律依据',
}
