/** Display a public domain only; never output URL credentials, paths, query or fragments. */
export function publicSourceDomain(value: unknown): string | undefined {
  if (typeof value !== 'string' || value.length > 2048) return undefined
  try {
    const url = new URL(value)
    if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) return undefined
    const host = url.hostname.toLowerCase()
    if (!/^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}$/.test(host)
      || /(?:^|\.)(localhost|local|internal|test|invalid)$/.test(host)) return undefined
    return host
  } catch { return undefined }
}

export function displayContentHash(value: unknown): string | undefined {
  return typeof value === 'string' && /^[a-f0-9]{64}$/i.test(value) ? value : undefined
}
