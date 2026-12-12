import { createHash } from 'node:crypto'
import { copyFile, mkdir, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { isDeepStrictEqual } from 'node:util'
import { createServer } from 'vite'

const root = fileURLToPath(new URL('../', import.meta.url))
const siteUrl = 'https://www.kk-67.com'

function digest(bytes) {
  return createHash('sha256').update(bytes).digest('hex')
}

function reports(catalog) {
  return [catalog, ...catalog.archive].flatMap(edition => edition.reports)
}

async function request(url, options = {}) {
  return fetch(url, { cache: 'no-cache', signal: AbortSignal.timeout(120_000), ...options })
}

async function download(url) {
  const response = await request(url)
  if (response.status !== 200) throw new Error(`Download failed (HTTP ${response.status}): ${url}`)
  return Buffer.from(await response.arrayBuffer())
}

function verifyPdf(bytes, report) {
  if (bytes.length !== report.size_bytes || digest(bytes) !== report.sha256
    || bytes.subarray(0, 5).toString('ascii') !== '%PDF-') {
    throw new Error(`PDF integrity check failed: ${report.path}`)
  }
}

export async function prepareStatsBundle(release, outputPath, parseCatalog) {
  const baseUrl = `https://github.com/Kraftsportsklubben-av-1967/kk67-frontend/releases/download/${encodeURIComponent(release.tag)}/`
  const bytes = await download(`${baseUrl}index.json`)
  if (digest(bytes) !== release.catalog_sha256) throw new Error('Release catalog checksum mismatch.')
  const catalog = parseCatalog(JSON.parse(bytes.toString('utf8')))
  await mkdir(path.dirname(outputPath), { recursive: true })
  const staging = await mkdtemp(path.join(path.dirname(outputPath), '.stats-'))
  try {
    for (const report of reports(catalog)) {
      const pdf = await download(`${baseUrl}${path.posix.basename(report.path)}`)
      verifyPdf(pdf, report)
      const destination = path.join(staging, report.path)
      await mkdir(path.dirname(destination), { recursive: true })
      await writeFile(destination, pdf)
    }
    await writeFile(path.join(staging, 'index.json'), bytes)
    for (const report of reports(catalog)) {
      const destination = path.join(outputPath, report.path)
      await mkdir(path.dirname(destination), { recursive: true })
      await copyFile(path.join(staging, report.path), destination)
    }
    await rename(path.join(staging, 'index.json'), path.join(outputPath, 'index.json'))
  } finally {
    await rm(staging, { recursive: true, force: true })
  }
  return catalog
}

function contentType(response) {
  return (response.headers.get('Content-Type') ?? '').split(';')[0].trim().toLowerCase()
}

export async function checkStatsPublication(catalog, baseUrl, parseCatalog) {
  const response = await request(new URL('/public/stats/index.json', baseUrl))
  if (response.status === 404 || (response.status === 200 && contentType(response) === 'text/html')) {
    console.log('No published statistics catalog (404 or SPA HTML fallback); preparing first publication.')
    return
  }
  if (response.status !== 200 || contentType(response) !== 'application/json') {
    throw new Error(`Cannot check the existing statistics catalog (HTTP ${response.status}).`)
  }
  const previous = parseCatalog(await response.json())
  if (previous.edition_year > catalog.edition_year
    || (previous.edition_year === catalog.edition_year && previous.edition > catalog.edition)) {
    throw new Error('Refusing to replace a newer published statistics edition.')
  }
  const preserved = [...previous.archive]
  if (previous.edition_year < catalog.edition_year) {
    const { edition_year, edition, reports, highlights } = previous
    preserved.push({ edition_year, edition, reports, highlights })
  }
  for (const edition of preserved) {
    const archived = catalog.archive.find(item => item.edition_year === edition.edition_year)
    if (!isDeepStrictEqual(edition, archived)) {
      throw new Error(`Refusing to remove or replace archived edition ${edition.edition_year}.`)
    }
  }
  console.log(`Checked the existing ${previous.edition} catalog; annual archives are preserved.`)
}

export async function verifyStatsPublication(catalog, catalogBytes, baseUrl) {
  const response = await request(new URL('/public/stats/index.json', baseUrl))
  if (response.status !== 200 || contentType(response) !== 'application/json'
    || !Buffer.from(await response.arrayBuffer()).equals(catalogBytes)) {
    throw new Error('The live statistics catalog does not match the prepared release.')
  }
  for (const report of reports(catalog)) {
    const url = new URL(`/public/stats/${report.path}`, baseUrl)
    const range = await request(url, { headers: { Range: 'bytes=0-4' } })
    if (range.status !== 206 || contentType(range) !== 'application/pdf'
      || range.headers.get('Content-Range') !== `bytes 0-4/${report.size_bytes}`
      || Buffer.from(await range.arrayBuffer()).toString('ascii') !== '%PDF-') {
      throw new Error(`Live PDF must serve application/pdf and byte ranges: ${report.path}`)
    }
    const pdf = await request(url)
    if (pdf.status !== 200 || contentType(pdf) !== 'application/pdf') {
      throw new Error(`Live PDF download failed (HTTP ${pdf.status}): ${report.path}`)
    }
    verifyPdf(Buffer.from(await pdf.arrayBuffer()), report)
    console.log(`Verified ${report.path}: ${report.page_count} pages, SHA-256 ${report.sha256}.`)
  }
}

async function main() {
  const command = process.argv[2]
  if (!['prepare', 'check-live', 'verify'].includes(command)) {
    throw new Error('Usage: node scripts/stats-bundle.mjs prepare|check-live|verify')
  }
  const server = await createServer({
    root,
    server: { middlewareMode: true, hmr: false, ws: false, watch: null },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true },
  })
  try {
    const { parseStatsCatalog } = await server.ssrLoadModule('/src/loaders/statsLoader.ts')
    const outputPath = path.join(root, 'assets/public/stats')
    const release = JSON.parse(await readFile(path.join(root, 'statistics-release.json'), 'utf8'))
    if (command === 'prepare') {
      const catalog = await prepareStatsBundle(release, outputPath, parseStatsCatalog)
      console.log(`Prepared statistics edition ${catalog.edition}: ${reports(catalog).length} PDFs.`)
    } else {
      const bytes = await readFile(path.join(outputPath, 'index.json'))
      if (digest(bytes) !== release.catalog_sha256) throw new Error('Local release catalog checksum mismatch.')
      const catalog = parseStatsCatalog(JSON.parse(bytes.toString('utf8')))
      if (command === 'check-live') {
        await checkStatsPublication(catalog, siteUrl, parseStatsCatalog)
      } else {
        await verifyStatsPublication(catalog, bytes, siteUrl)
      }
    }
  } finally {
    await server.close()
  }
}

if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url) {
  await main()
}
