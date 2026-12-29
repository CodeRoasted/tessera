import { expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'
import type { MockClock } from 'claude-code/testing'

// The registries here are the test's own (QA, QG), never this repository's: a citation in this file is checked by
// `tessr check` like any other, and an address the test needs unresolved must not be one of ours.
const ROOT = '/work/clone'
const GITDIR = `${ROOT}/.git`
const ENGINE_JSON = `${GITDIR}/tessera/engine.json`
const CLONE_ID_FILE = `${GITDIR}/tessera/clone-id`
/** The clone id the test clone's `clone-id` holds, with the device and inode it was drawn for (ADR-3.2). */
const CLONE_ID = '0123456789abcdef0123456789abcdef'
const PORT = 41234
/** The key the test engine's `engine.json` names, which it proves as the engine does. */
const KEY = '6b'.repeat(32)
/** The key of another account's engine. */
const FOREIGN_KEY = 'c'.repeat(64)

const REPLY = {
  plugin: 'tessera-citation-links',
  surface: 'terminal',
  component: 'AssistantMessage',
  requestId: 'message-1',
} as const

/** Where each address opens, as the engine answers its definition; an address not listed opens nothing. */
const RESOLVED: Record<string, { path: string; line: number }> = {
  'QA-225': { path: 'docs/acceptance-criteria.md', line: 2727 },
  'QG-21.2': { path: 'docs/user-guide/registries/021-inside.md', line: 104 },
  'QA-1': { path: 'docs/a file#1.md', line: 7 },
}

/** The addresses that open nothing and that the engine classifies (what reads grey or red): refused where check refuses them, retired with their file gone. An address in neither map, `QA-9999`, the engine leaves unclassified, as a provisional id. */
const BROKEN: Record<string, 'refused' | 'retired'> = {
  'QA-404': 'refused',
  'QG-3': 'retired',
}

/** The test engine's own reading of a text, standing in for the engine's: the mod parses none. */
const CITATION = /(?<![A-Za-z0-9_-])(?:QA|QG)-[1-9][0-9]*(?:\.[A-Za-z0-9][A-Za-z0-9-]*)*(?![A-Za-z0-9_-])/g

/**
 * What the host is, and what the plugin asked of it: the engine paths it called, the texts it sent `/v1/text-links`,
 * the addresses the engine read in them, the commands run other than git, with their programs as run. `platform` is
 * what `$.session.info` answers (`linux` when absent); `env` is the environment the plugin reads over `PATH`'s
 * default, `HOST_PATH`; `files` the regular files the host holds, `PROGRAMS` when absent; `gits` each program git was
 * run by; `toasts` what the mod said in a toast. `squatter`: what listens on the
 * engine's port is not the engine, and answers every request well formed and without the engine's proof, `received`
 * holding each body it read (AC-241); `unprovenLinks`: the engine proves its key on `/v1/door` and a peer
 * that does not answers `/v1/text-links`, as when the engine died between the two connections. `cloneId`: the clone id
 * of the clone the engine serves, `CLONE_ID` when absent; another is the engine of another clone, whose `engine.json`
 * a copied clone carries (ADR-3.2). `foreign`: `engine.json` belongs to another account; `owners` holds each question of
 * whose it is, as run, and `noOwner`: the host has no program that answers one (ADR-3.2.2). `followed`: at the first
 * reading `engine.json` is another account's, and names another key; the session's own engine then writes it again.
 */
type World = {
  isClone: boolean
  engine: boolean
  asked: string[]
  ran: string[][]
  paths?: string[]
  texts?: string[]
  lateMs?: number
  clock?: MockClock
  platform?: 'linux' | 'macos' | 'windows'
  env?: Record<string, string>
  files?: string[]
  gits?: string[]
  toasts?: string[]
  squatter?: boolean
  unprovenLinks?: boolean
  received?: string[]
  /** Each body sent to `/v1/text-links`, as read. */
  bodies?: { environment?: Record<string, string>; worktree?: string }[]
  cloneId?: string
  foreign?: boolean
  owners?: string[][]
  noOwner?: boolean
  followed?: boolean
}

/** SHA-256 (FIPS 180-4), the test's own, written apart from the mod's, so that the test engine checks the mod's proofs by a second implementation. */
function sha256(data: Uint8Array): Uint8Array {
  const k = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
    0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
    0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ])
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19])
  const length = Math.ceil((data.length + 9) / 64) * 64
  const padded = new Uint8Array(length)
  padded.set(data)
  padded[data.length] = 0x80
  new DataView(padded.buffer).setUint32(length - 4, data.length * 8)
  const w = new Uint32Array(64)
  const rotr = (x: number, n: number) => (x >>> n) | (x << (32 - n))
  for (let at = 0; at < length; at += 64) {
    const view = new DataView(padded.buffer, at, 64)
    for (let i = 0; i < 16; i++) w[i] = view.getUint32(i * 4)
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15]!, 7) ^ rotr(w[i - 15]!, 18) ^ (w[i - 15]! >>> 3)
      const s1 = rotr(w[i - 2]!, 17) ^ rotr(w[i - 2]!, 19) ^ (w[i - 2]! >>> 10)
      w[i] = w[i - 16]! + s0 + w[i - 7]! + s1
    }
    let [a, b, c, d, e, f, g, hh] = h as unknown as number[]
    for (let i = 0; i < 64; i++) {
      const t1 = (hh! + (rotr(e!, 6) ^ rotr(e!, 11) ^ rotr(e!, 25)) + ((e! & f!) ^ (~e! & g!)) + k[i]! + w[i]!) >>> 0
      const t2 = ((rotr(a!, 2) ^ rotr(a!, 13) ^ rotr(a!, 22)) + ((a! & b!) ^ (a! & c!) ^ (b! & c!))) >>> 0
      hh = g; g = f; f = e; e = (d! + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0
    }
    h[0] += a!; h[1] += b!; h[2] += c!; h[3] += d!; h[4] += e!; h[5] += f!; h[6] += g!; h[7] += hh!
  }
  const out = new Uint8Array(32)
  for (let i = 0; i < 8; i++) new DataView(out.buffer).setUint32(i * 4, h[i]!)
  return out
}

/** `text`'s UTF-8 bytes in hexadecimal: a key RFC 4231 gives as text. */
function toHexOf(text: string): string {
  return Array.from(new TextEncoder().encode(text), (byte) => byte.toString(16).padStart(2, '0')).join('')
}

/** HMAC-SHA256 by RFC 2104 over the test's own SHA-256, held to RFC 4231 and to Python's `hmac` in a test below. */
function hmacHex(keyHex: string, message: string): string {
  return hmacHexBytes(keyHex, new TextEncoder().encode(message))
}

/** HMAC-SHA256 of `text` under a key of at most 64 bytes, given in hexadecimal. */
function hmacHexBytes(keyHex: string, text: Uint8Array): string {
  const block = new Uint8Array(64)
  block.set(Uint8Array.from(keyHex.match(/../g) ?? [], (pair) => parseInt(pair, 16)))
  const inner = sha256(new Uint8Array([...block.map((byte) => byte ^ 0x36), ...text]))
  const outer = sha256(new Uint8Array([...block.map((byte) => byte ^ 0x5c), ...inner]))
  return Array.from(outer, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

const DONE = { stderr: '', isStdoutTruncated: false, isStderrTruncated: false }
/** The host's PATH: an empty entry and two relative ones, which name the session's folder, then two absolute ones. */
const HOST_PATH = ':.:bin:/usr/local/bin:/usr/bin'
/** The programs the host holds by default: git and the test's opener, each in `/usr/bin`, and one of each in the
 * session's folder, which a bare name would reach through PATH's empty or relative entries. */
const PROGRAMS = ['/usr/bin/git', '/usr/bin/opener', `${ROOT}/git`, `${ROOT}/opener`, `${ROOT}/bin/git`, 'git', 'opener', 'bin/git']
/** The program by which a POSIX host tells whose a file is. */
const OWNER_PROGRAMS = ['/usr/bin/test', '/bin/test']
/** Directories named as programs, in a PATH directory before the one holding the program. */
const DIRECTORIES = ['/usr/local/bin/git', '/usr/local/bin/opener']

/** The world's POSIX path that `path` names when the kit hands it as a Windows host reads it, on the current drive
 * with backslashes (`/usr/bin/git` as `C:\\usr\\bin\\git`), as it does every path of the `fs` hooks there; null for
 * any other path. */
function onWindowsDrive(path: string): string | null {
  return /^[A-Za-z]:\\/.test(path) ? path.slice(2).replaceAll('\\', '/') : null
}

/** The host beneath the plugin: git, the files, the engine's HTTP API, and the engine drawing the reply's text. */
function world(on: On, w: World): void {
  mock.env(on, { PATH: HOST_PATH, ...w.env })
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('session.info', () => ({ value: { transcriptPath: '/t', platform: w.platform ?? 'linux', isHosted: false } }))
  on('classic.PostToolBatch', () => ({}))
  on('fs.stat', (_, e) => {
    // The kit hands a path it does not read as absolute (a relative one, a Windows one on a POSIX host) joined to the
    // plugin's folder: such a file is held at any folder's end. On a Windows host it hands a POSIX one on the current
    // drive (`onWindowsDrive`), which is the world's file it names.
    const files = [...(w.files ?? PROGRAMS), ...(w.noOwner === true ? [] : OWNER_PROGRAMS)]
    const named = [e.path, onWindowsDrive(e.path)].filter((path) => path !== null)
    const joined = files.some((file) => !file.startsWith('/') && e.path.endsWith(`/${file}`))
    const kind = named.some((path) => files.includes(path)) ? 'file'
      : named.some((path) => DIRECTORIES.includes(path)) ? 'dir' : joined ? 'file' : null
    if (kind === null) throw new Error(`ENOENT: ${e.path}`)
    return { value: { kind, size: 1, mtimeMs: 0, isLink: false } }
  })
  on('ui.toast', (_, e) => {
    w.toasts?.push(e.text)
    return { value: undefined }
  })
  on('process.run', (_, e) => {
    if (OWNER_PROGRAMS.includes(e.argv[0] ?? '')) {
      w.owners?.push([...e.argv])
      const mine = e.argv[1] === '-O' && e.argv[2] === ENGINE_JSON && w.foreign !== true
      return { value: { ...DONE, exitCode: mine ? 0 : 1, stdout: '' } }
    }
    if (!/[\\/]git(?:\.exe)?$/.test(e.argv[0] ?? '')) {
      w.ran.push([...e.argv])
      return { value: { ...DONE, exitCode: 0, stdout: '' } }
    }
    w.gits?.push(e.argv[0] ?? '')
    return { value: w.isClone ? { ...DONE, exitCode: 0, stdout: `${ROOT}\n${GITDIR}\n` } : { ...DONE, exitCode: 128, stdout: '' } }
  })
  on('fs.exists', (_, e) => {
    const path = onWindowsDrive(e.path) ?? e.path
    return { value: path === `${ROOT}/.tessera/registries.toml` || ((path === ENGINE_JSON || path === CLONE_ID_FILE) && w.engine) }
  })
  on('fs.read', (_, e) => {
    if ((onWindowsDrive(e.path) ?? e.path) === CLONE_ID_FILE) return { value: `${CLONE_ID}\n2049 131\n` }
    const key = w.followed === true ? FOREIGN_KEY : KEY
    w.followed = false
    return { value: JSON.stringify({ port: PORT, key, build: 'b', api: 1 }) }
  })
  on('http.fetch', async (_, e) => {
    const path = e.url.slice(`http://127.0.0.1:${PORT}`.length)
    w.paths?.push(path)
    if (!w.engine) throw new Error('ECONNREFUSED')
    if (w.lateMs !== undefined) await w.clock?.sleep(w.lateMs)
    const headers = e.init?.headers ?? {}
    const nonce = headers['X-Tessera-Nonce'] ?? ''
    const unproven = w.squatter === true || (w.unprovenLinks === true && path === '/v1/text-links')
    if (unproven) w.received?.push(e.init?.body ?? '')
    const named = headers['X-Tessera-Git-Dir'] ?? ''
    if (decodeURIComponent(named) !== GITDIR) {
      return { value: { status: 403, ok: false, headers: {}, text: JSON.stringify({ error: { code: 'E-ENGINE-UNREACHABLE' } }) } }
    }
    const clone = `${w.cloneId ?? CLONE_ID}\n${named}`
    if (!unproven && headers.Authorization !== `Tessera ${hmacHex(KEY, `tessera client\n${nonce}\n${clone}\n${e.init?.method ?? 'GET'}\n${path}`)}`) {
      return { value: { status: 403, ok: false, headers: {}, text: JSON.stringify({ error: { code: 'E-ENGINE-UNREACHABLE' } }) } }
    }
    const proof: Record<string, string> = unproven ? {} : { 'x-tessera-proof': hmacHex(KEY, `tessera engine\n${nonce}\n${clone}`) }
    if (path === '/v1/door') return { value: { status: 200, ok: true, headers: proof, text: JSON.stringify({ mcp: 'open', coordinate: 'c' }) } }
    if (path !== '/v1/text-links') {
      return { value: { status: 404, ok: false, headers: proof, text: JSON.stringify({ error: { code: 'E-CLI-USAGE' } }) } }
    }
    const { text, units } = JSON.parse(e.init?.body ?? '{}') as { text: string; units: string }
    w.bodies?.push(JSON.parse(e.init?.body ?? '{}'))
    if (units !== 'utf-16') throw new Error(`the mod indexes JavaScript strings: units must be utf-16, got ${units}`)
    w.texts?.push(text)
    const links = []
    for (const m of text.matchAll(CITATION)) {
      w.asked.push(m[0])
      const found = RESOLVED[m[0]]
      const broken = BROKEN[m[0]]
      const start = m.index ?? 0
      const span = { address: m[0], start, end: start + m[0].length }
      if (found !== undefined) {
        links.push({
          ...span,
          kind: 'opens',
          card: { address: m[0], path: found.path },
          definition: { path: found.path, line: found.line, character: 0 },
        })
      } else if (broken !== undefined) {
        links.push({ ...span, kind: broken, card: null, definition: null })
      }
    }
    return { value: { status: 200, ok: true, headers: proof, text: JSON.stringify({ coordinate: 'c', links }) } }
  })
  on('ui.render', ($, e) => {
    const { Markdown } = $.ui.resolve(e)
    return <Markdown text={(e.props as { text: string }).text} />
  })
}

async function drawnText(ui: { find: (q: { type: string }) => Promise<{ text: string } | undefined> }): Promise<string> {
  return (await ui.find({ type: 'Markdown' }))?.text ?? '(nothing drawn)'
}

const TEXT = [
  'The warm graph is QA-225, measured in QG-21.2; QA-9999 was never allocated.',
  'In a code span: `QA-225`. A link the model wrote: [QA-225](https://example.com/x).',
  '```',
  'QA-225 inside a fence',
  '```',
].join('\n')

const LINKED = [
  `The warm graph is [QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727), measured in [QG-21.2](file://${ROOT}/docs/user-guide/registries/021-inside.md#104); QA-9999 was never allocated.`,
  'In a code span: `QA-225`. A link the model wrote: [QA-225](https://example.com/x).',
  '```',
  'QA-225 inside a fence',
  '```',
].join('\n')

test('a reply drawn before the answers is linked as soon as they land, prose only', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: TEXT, isFirstOfReply: true } })
  await clock.settle()

  const text = await drawnText(ui)
  expect(text, `drawn:\n${text}\nexpected:\n${LINKED}`).toBe(LINKED)
  expect(w.asked.sort(), `asked: ${w.asked.join(', ')}`).toEqual(['QA-225', 'QA-9999', 'QG-21.2'])
  await ui.unmount()
})

test('a line is asked once while fresh, and again after a batch of tool calls', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  // Scrolling draws the row again, with the same text: its line is fresh, and the engine is not asked again.
  await ui.redraw({ text: 'See QA-225.', isFirstOfReply: true })
  await clock.settle()
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual(['See QA-225.'])

  await $.classic.PostToolBatch({ tool_calls: [{ tool_name: 'Edit', tool_input: {}, tool_use_id: 'toolu_1' }] })
  await ui.redraw({ text: 'See QA-225.', isFirstOfReply: true })
  await clock.settle()
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual(['See QA-225.', 'See QA-225.'])
  expect(await drawnText(ui)).toContain(`[QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727)`)
  await ui.unmount()
})

test('outside a Tessera clone every drawing is the engine own, and no engine is asked', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: false, engine: true, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: '/elsewhere', surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe('See QA-225.')
  expect(w.asked, `asked: ${w.asked.join(', ')}`).toEqual([])
  await ui.unmount()
})

test('an engine started mid-session is found at a later drawing, and the reply is linked then', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: false, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui), 'no engine: the drawing is the engine own').toBe('See QA-225.')

  w.engine = true
  await clock.advance(2_500)
  await clock.settle()
  await ui.redraw({ text: 'See QA-225. More text streamed.', isFirstOfReply: true })
  await clock.settle()
  const text = await drawnText(ui)
  expect(text, `drawn: ${text}`).toBe(`See [QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727). More text streamed.`)
  await ui.unmount()
})

test('the streamed text asks for a line once it is complete, before any drawing, and passes every chunk on', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  world(on, w)
  const chunks = ['The warm graph is QA-2', '25, measured in QG-21', '.2; done.\nAnd QA-1', ' at the end.']
  on('classic.MessageDisplay', () => ({}))
  on('turn.step', async function* (_, e) {
    for (const [i, text] of chunks.entries()) yield { kind: 'text' as const, index: 0, text, ref: i }
    return { turnId: e.turnId, index: e.index, answer: chunks.join(''), toolUses: [], stopReason: 'end_turn' as const, usage: null }
  })
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const seen: string[] = []
  const stream = $.turn.step({ turnId: 't', index: 0, model: 'm', messageCount: 1 })
  for await (const chunk of stream) if (chunk.kind === 'text') seen.push(chunk.text)
  await clock.settle()

  expect(seen, 'chunks pass unchanged').toEqual(chunks)
  // Each line whole, never a line cut by a chunk: the completed line at its newline, the last one when the stream ends.
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual(['The warm graph is QA-225, measured in QG-21.2; done.', 'And QA-1 at the end.'])

  // The flush that draws the first line finds its answer in, and draws it linked without asking again.
  const drawn = (await $.classic.MessageDisplay(flush(0, 'The warm graph is QA-225, measured in QG-21.2; done.\n'))).displayContent
  expect(drawn, `drawn: ${drawn}`).toBe(
    `The warm graph is [QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727), measured in [QG-21.2](file://${ROOT}/docs/user-guide/registries/021-inside.md#104); done.\n`,
  )
  expect(w.texts?.length, `texts sent: ${JSON.stringify(w.texts)}`).toBe(2)
})

test('with openWith, a plain click on a citation runs the command at its file and line', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-1.', isFirstOfReply: true } })
  await clock.settle()
  const href = `file://${ROOT}/docs/a%20file%231.md#7`
  expect(await drawnText(ui)).toBe(`See [QA-1](${href}).`)
  await ui.press({ key: `tessera-${REPLY.requestId}`, link: { href } })
  expect(w.ran, `ran: ${JSON.stringify(w.ran)}`).toEqual([['/usr/bin/opener', '-g', `${ROOT}/docs/a file#1.md:7`]])
  await ui.unmount()
})

test('git is run by the file an absolute directory of PATH holds, never by its name, which can reach the project folder', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], gits: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  expect(w.gits, `git run as: ${JSON.stringify(w.gits)}`).toEqual(['/usr/bin/git'])
  expect(w.ran, `ran: ${JSON.stringify(w.ran)}`).toEqual([])
})

test('with git only in the project folder and PATH entries that name it, no git is run and the mod stays silent', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], gits: [], env: { PATH: ':.:bin' } }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-1.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe('See QA-1.')
  await ui.unmount()
  expect({ gits: w.gits, ran: w.ran, asked: w.asked }).toEqual({ gits: [], ran: [], asked: [] })
})

test('on Windows, git is the git.exe of an absolute PATH directory, never a .cmd or one a relative entry names', async ($, on) => {
  const clock = mock.clock(on)
  const files = ['C:\\Tools\\git.cmd', 'C:\\Git\\cmd\\git.exe', 'git.exe', 'bin\\git.exe', 'C:git.exe', 'C:\\git.exe', '\\rooted\\git.exe', '\\rooted\\bin\\git.exe']
  const w: World = { isClone: true, engine: true, asked: [], ran: [], gits: [], platform: 'windows', files,
                     env: { PATH: ';.;bin;C:;\\rooted;\\rooted\\bin;C:\\Tools;C:\\Git\\cmd\\;C:\\Other' } }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  expect(w.gits, `git run as: ${JSON.stringify(w.gits)}`).toEqual(['C:\\Git\\cmd\\git.exe'])
})

test('with openWith a relative path, a click runs nothing and says why in a toast', { options: { openWith: './opener -g' } }, async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], toasts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-1.', isFirstOfReply: true } })
  await clock.settle()
  const href = `file://${ROOT}/docs/a%20file%231.md#7`
  await ui.press({ key: `tessera-${REPLY.requestId}`, link: { href } })
  await clock.settle()
  await ui.unmount()
  expect(w.ran, `ran: ${JSON.stringify(w.ran)}`).toEqual([])
  expect(w.toasts, `toasts: ${JSON.stringify(w.toasts)}`).toEqual([
    'tessera: openWith names ./opener, which is neither an absolute path nor in an absolute directory of PATH',
  ])
})

/** One flush of a streaming reply, as Claude Code raises `MessageDisplay`. */
function flush(index: number, delta: string, final = false) {
  return { hook_event_name: 'MessageDisplay' as const, session_id: 's', transcript_path: '/t', cwd: ROOT, turn_id: 'turn-1', message_id: 'm-1', index, final, delta }
}

test('streamed lines are drawn linked, a fence opened by one flush and closed by a later one stays text', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  on('classic.MessageDisplay', () => ({}))
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const AC = `[QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727)`
  const UG = `[QG-21.2](file://${ROOT}/docs/user-guide/registries/021-inside.md#104)`
  const drawn: (string | undefined)[] = []
  for (const [i, delta, final] of [
    [0, 'See QA-225 and `QA-225`.\n```\n', false],
    [1, 'QA-225 inside the fence\n```\nThen QG-21.2 and QA-9999.\n', false],
    [2, '', true],
  ] as const) {
    drawn.push((await $.classic.MessageDisplay(flush(i, delta, final))).displayContent)
  }
  const expected = [`See ${AC} and \`QA-225\`.\n\`\`\`\n`, `QA-225 inside the fence\n\`\`\`\nThen ${UG} and QA-9999.\n`, undefined]
  expect(drawn, `drawn: ${JSON.stringify(drawn, null, 1)}`).toEqual(expected)
})

test('a flush waits at most a quarter second for a late engine, then draws its lines as they came', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], lateMs: 1_000, clock }
  world(on, w)
  on('classic.MessageDisplay', () => ({}))
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const pending = $.classic.MessageDisplay(flush(0, 'See QA-225.\n'))
  await clock.advance(249)
  let settled = false
  void pending.then(() => (settled = true))
  await clock.settle()
  expect(settled, 'still waiting at 249 ms').toBe(false)
  await clock.advance(1)
  const result = await pending
  expect(result.displayContent, `drawn: ${result.displayContent}`).toBeUndefined()
  await clock.advance(1_000)
})

test('with openWith, a reply whose streamed lines were linked is drawn ended as the mod Markdown, each citation pressable', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  on('classic.MessageDisplay', () => ({}))
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  // The streamed lines are drawn linked; the ended reply's text is what they were drawn with.
  const streamed = (await $.classic.MessageDisplay(flush(0, 'See QA-225 and QG-21.2, not `QA-225`.', true))).displayContent ?? ''
  const AC = `file://${ROOT}/docs/acceptance-criteria.md#2727`
  const UG = `file://${ROOT}/docs/user-guide/registries/021-inside.md#104`
  expect(streamed, `streamed: ${streamed}`).toBe(`See [QA-225](${AC}) and [QG-21.2](${UG}), not \`QA-225\`.`)

  const ui = await $.ui.mount({ ...REPLY, props: { text: streamed, isFirstOfReply: true } })
  await clock.settle()
  const own = await ui.find({ type: 'Markdown', key: `tessera-${REPLY.requestId}` })
  expect(own?.text, `the ended reply must be the mod's own Markdown (with onLinkPress); drawn: ${JSON.stringify(await ui.drawn())}`).toBe(streamed)
  await ui.press({ key: `tessera-${REPLY.requestId}`, link: { href: AC } })
  await ui.press({ key: `tessera-${REPLY.requestId}`, link: { href: UG } })
  expect(w.ran, `ran: ${JSON.stringify(w.ran)}`).toEqual([
    ['/usr/bin/opener', '-g', `${ROOT}/docs/acceptance-criteria.md:2727`],
    ['/usr/bin/opener', '-g', `${ROOT}/docs/user-guide/registries/021-inside.md:104`],
  ])
  await ui.unmount()
})

test('a link the model wrote to another place stays the model one, even with an address for a label', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const elsewhere = '[QA-225](file:///elsewhere/x.md#3)'
  const text = `See ${elsewhere} and [QA-225 notes](file:///work/clone/docs/acceptance-criteria.md#1).`
  const ui = await $.ui.mount({ ...REPLY, props: { text, isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe(text)
  // A link elsewhere is blanked; a link into the clone is read as its label, and the engine's span does not cover it whole.
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual([`See ${' '.repeat(elsewhere.length)} and QA-225 notes.`])
  await ui.unmount()
})

/** Draws `See QA-1.` once its answer is in, under the test's options, and returns the drawn text. */
async function drawnUnder($: Parameters<Parameters<typeof test>[1]>[0], on: On, w: World): Promise<string> {
  const clock = mock.clock(on)
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-1.', isFirstOfReply: true } })
  await clock.settle()
  const text = await drawnText(ui)
  await ui.unmount()
  return text
}

const PATH = `${ROOT}/docs/a%20file%231.md`

test('the target is the file on this host, each path segment escaped, the line as #line', async ($, on) => {
  const text = await drawnUnder($, on, { isClone: true, engine: true, asked: [], ran: [] })
  expect(text, `drawn: ${text}`).toBe(`See [QA-1](file://${PATH}#7).`)
})

/** The mod's drawing of an ended reply under openWith: its gutter's text and its Markdown's text. */
async function rowOf($: Parameters<Parameters<typeof test>[1]>[0], on: On, w: World, isFirstOfReply: boolean): Promise<{ gutter: string; text: string; tree: string }> {
  const clock = mock.clock(on)
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply } })
  await clock.settle()
  const tree = JSON.stringify(await ui.drawn())
  const gutter = (await ui.find({ type: 'Text' }))?.text ?? '(no gutter)'
  const text = (await ui.find({ type: 'Markdown', key: `tessera-${REPLY.requestId}` }))?.text ?? '(no Markdown of the mod)'
  await ui.unmount()
  return { gutter, text, tree }
}

test('with openWith, the ended reply keeps Claude Code bullet before its first block, in a two-cell gutter', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const first = await rowOf($, on, { isClone: true, engine: true, asked: [], ran: [] }, true)
  expect(first.gutter, `drawn: ${first.tree}`).toBe('\u25CF')
  expect(first.text, `drawn: ${first.tree}`).toBe(`See [QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727).`)
  expect(first.tree, 'the gutter is two cells wide').toContain('"width":2')
})

test('with openWith, a block that does not open a reply is drawn with no gutter, as Claude Code draws it', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const later = await rowOf($, on, { isClone: true, engine: true, asked: [], ran: [] }, false)
  expect(later.gutter, `drawn: ${later.tree}`).toBe('(no gutter)')
  expect(later.text, `drawn: ${later.tree}`).toBe(`See [QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727).`)
})

test('with openWith on macOS, the bullet is the glyph Claude Code draws there', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const row = await rowOf($, on, { isClone: true, engine: true, asked: [], ran: [], platform: 'macos' }, true)
  expect(row.gutter, `drawn: ${row.tree}`).toBe('\u23FA')
})

test('in a terminal Tessera VS Code extension links, an address is coloured as a link with no target, streamed and ended', { options: { openWith: 'opener -g' } }, async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], paths: [], texts: [], env: { TESSERA_TERMINAL_LINKS: 'editor' } }
  world(on, w)
  on('classic.MessageDisplay', () => ({}))
  const chunks = ['See QA-225 and `QA-225`.\n', 'And QG-21.2 or QA-9999.']
  on('turn.step', async function* (_, e) {
    for (const [i, text] of chunks.entries()) yield { kind: 'text' as const, index: 0, text, ref: i }
    return { turnId: e.turnId, index: e.index, answer: chunks.join(''), toolUses: [], stopReason: 'end_turn' as const, usage: null }
  })
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const seen: string[] = []
  for await (const chunk of $.turn.step({ turnId: 't', index: 0, model: 'm', messageCount: 1 })) if (chunk.kind === 'text') seen.push(chunk.text)
  await clock.settle()
  expect(seen, 'chunks pass unchanged').toEqual(chunks)
  const streamed = (await $.classic.MessageDisplay(flush(0, 'See QA-225 and `QA-225`.\n'))).displayContent
  // An empty target: Claude Code draws the label in its link colour and writes no OSC 8 hyperlink, so VS Code's
  // pointer and ctrl-click stay the extension's.
  expect(streamed, `streamed: ${streamed}`).toBe('See [QA-225]() and `QA-225`.\n')

  // The ended reply holds what the streamed lines were drawn with: the mod's empty-target links, read back as their
  // labels, so its line is the line the engine already answered.
  const ended = `${streamed}And QG-21.2 or QA-9999.`
  const ui = await $.ui.mount({ ...REPLY, props: { text: ended, isFirstOfReply: true } })
  await clock.settle()
  const drawn = await drawnText(ui)
  expect(drawn, `drawn: ${JSON.stringify(await ui.drawn())}`).toBe('See [QA-225]() and `QA-225`.\nAnd [QG-21.2]() or QA-9999.')
  expect(await ui.find({ type: 'Markdown', key: `tessera-${REPLY.requestId}` }), 'openWith draws nothing of its own here').toBeUndefined()
  expect(drawn.includes('file:'), 'no hyperlink target').toBe(false)
  expect(w.paths?.every((path, i) => path === (i % 2 === 0 ? '/v1/door' : '/v1/text-links')), `engine paths called: ${JSON.stringify(w.paths)}`).toBe(true)
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual([`See QA-225 and ${' '.repeat('`QA-225`'.length)}.`, 'And QG-21.2 or QA-9999.'])
  await ui.unmount()
})

test('outside VS Code (the variable unset, or set to another value) the mod links as ever', async ($, on) => {
  const text = await drawnUnder($, on, { isClone: true, engine: true, asked: [], ran: [], env: { TESSERA_TERMINAL_LINKS: 'other' } })
  expect(text, `drawn: ${text}`).toBe(`See [QA-1](file://${PATH}#7).`)
})

test('the engine is told the session environment, by the names a git reads that the host can give, and the clone', async ($, on) => {
  // ADR-3.2.2, AC-draft-6aa761-1: a request that lacks either is refused; the host gives one variable for each name asked.
  const env = { HOME: '/home/someone', XDG_CONFIG_HOME: '/home/someone/.config', GIT_CONFIG_GLOBAL: '/home/someone/git' }
  const w: World = { isClone: true, engine: true, asked: [], ran: [], bodies: [], env }
  await drawnUnder($, on, w)
  expect(w.bodies?.length, 'one request').toBe(1)
  expect(w.bodies?.[0]?.worktree).toBe(ROOT)
  expect(w.bodies?.[0]?.environment).toEqual({ PATH: HOST_PATH, ...env })
})

test('the engine finds and places the addresses: one /v1/text-links request per drawing, after the door proves the key, code and fences unread', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], paths: [], texts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: TEXT, isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe(LINKED)
  expect(w.paths, `engine paths called: ${JSON.stringify(w.paths)}`).toEqual(['/v1/door', '/v1/text-links'])
  // The prose of every line outside the fence, joined by newlines; a code span and a model's link blanked to their width.
  const sent = [
    'The warm graph is QA-225, measured in QG-21.2; QA-9999 was never allocated.',
    `In a code span: ${' '.repeat('`QA-225`'.length)}. A link the model wrote: ${' '.repeat('[QA-225](https://example.com/x)'.length)}.`,
  ].join('\n')
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual([sent])
  await ui.unmount()
})

test('a link opens at the line of the definition the engine answers, after a wide character', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  // An emoji is two UTF-16 code units: the engine's offsets index the line as a JavaScript string does.
  const ui = await $.ui.mount({ ...REPLY, props: { text: '\u{1F525} `x` QG-21.2 then QA-1.', isFirstOfReply: true } })
  await clock.settle()
  const text = await drawnText(ui)
  expect(text, `drawn: ${text}`).toBe(`\u{1F525} \`x\` [QG-21.2](file://${ROOT}/docs/user-guide/registries/021-inside.md#104) then [QA-1](file://${PATH}#7).`)
  await ui.unmount()
})

test('a drawing over the 32 768 bytes the engine reads of a text is sent in requests within them, each line whole', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const filler = 'x'.repeat(20_000)
  const lines = [`QA-225 ${filler}`, `QG-21.2 ${filler}`, 'QA-1.']
  const ui = await $.ui.mount({ ...REPLY, props: { text: lines.join('\n'), isFirstOfReply: true } })
  await clock.settle()
  const bytes = (w.texts ?? []).map((text) => new TextEncoder().encode(text).length)
  expect(bytes, 'bytes of each request').toEqual([20_007, 20_008 + 1 + 5])
  expect(w.texts, 'the lines, in two requests').toEqual([lines[0], `${lines[1]}\n${lines[2]}`])
  const text = await drawnText(ui)
  expect(text.split('\n').map((line) => line.replace(filler, '…')), 'each request\'s spans land in their own line').toEqual([
    `[QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727) …`,
    `[QG-21.2](file://${ROOT}/docs/user-guide/registries/021-inside.md#104) …`,
    `[QA-1](file://${PATH}#7).`,
  ])
  await ui.unmount()
})

const AC_LINK = `[QA-225](file://${ROOT}/docs/acceptance-criteria.md#2727)`

/** Streams `chunks` through `turn.step` and one `MessageDisplay` flush per line, then mounts the ended reply from what was drawn. */
async function streamedAndEnded($: Parameters<Parameters<typeof test>[1]>[0], on: On, w: World, lines: string[]): Promise<{ streamed: string[]; ended: string }> {
  const clock = mock.clock(on)
  world(on, w)
  on('classic.MessageDisplay', () => ({}))
  const chunks = lines.map((line, i) => (i < lines.length - 1 ? `${line}\n` : line))
  on('turn.step', async function* (_, e) {
    for (const [i, text] of chunks.entries()) yield { kind: 'text' as const, index: 0, text, ref: i }
    return { turnId: e.turnId, index: e.index, answer: chunks.join(''), toolUses: [], stopReason: 'end_turn' as const, usage: null }
  })
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  for await (const chunk of $.turn.step({ turnId: 't', index: 0, model: 'm', messageCount: 1 })) void chunk
  await clock.settle()
  const streamed: string[] = []
  for (const [i, chunk] of chunks.entries()) {
    const shown = (await $.classic.MessageDisplay(flush(i, chunk, i === chunks.length - 1))).displayContent
    streamed.push(shown ?? chunk)
  }
  const ui = await $.ui.mount({ ...REPLY, props: { text: streamed.join(''), isFirstOfReply: true } })
  await clock.settle()
  const ended = await drawnText(ui)
  await ui.unmount()
  return { streamed, ended }
}

test('a retired address is in italics and a refused one plain, streamed and ended, the ended reply asking nothing again', async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  const { streamed, ended } = await streamedAndEnded($, on, w, ['See QA-225, QA-404 and QG-3.', 'Unclassified: QA-9999.'])
  const expected = [`See ${AC_LINK}, QA-404 and *QG-3*.\n`, 'Unclassified: QA-9999.']
  expect(streamed, `streamed: ${JSON.stringify(streamed)}`).toEqual(expected)
  expect(ended, `ended: ${ended}`).toBe(expected.join(''))
  // The ended reply's italics are read as their words: its lines are the lines the engine answered while they streamed.
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual(['See QA-225, QA-404 and QG-3.', 'Unclassified: QA-9999.'])
})

test('in a terminal Tessera VS Code extension links, a retired address is in italics and a refused one plain', async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], env: { TESSERA_TERMINAL_LINKS: 'editor' } }
  const { ended } = await streamedAndEnded($, on, w, ['See QA-225, QA-404 and QG-3.'])
  expect(ended, `ended: ${ended}`).toBe('See [QA-225](), QA-404 and *QG-3*.')
})

test('with markRetired off, a retired address is plain, and a refused one too, streamed and ended', { options: { markRetired: false } }, async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  const { streamed, ended } = await streamedAndEnded($, on, w, ['See QA-225, QA-404 and QG-3.'])
  expect(streamed, `streamed: ${JSON.stringify(streamed)}`).toEqual([`See ${AC_LINK}, QA-404 and QG-3.`])
  expect(ended, `ended: ${ended}`).toBe(`See ${AC_LINK}, QA-404 and QG-3.`)
})

test('with markRetired off in a terminal Tessera VS Code extension links, both stay plain', { options: { markRetired: false } }, async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], env: { TESSERA_TERMINAL_LINKS: 'editor' } }
  const { ended } = await streamedAndEnded($, on, w, ['See QA-225, QA-404 and QG-3.'])
  expect(ended, `ended: ${ended}`).toBe('See [QA-225](), QA-404 and QG-3.')
})

test('a retired address in a code span, a fence or a link the model wrote stays as written', async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  const model = '[QG-3](https://example.com/x)'
  const { ended } = await streamedAndEnded($, on, w, [`In code \`QG-3\` and \`QA-404\`, in a link ${model}, in prose QG-3.`, '```', 'QG-3 in a fence', '```'])
  expect(ended, `ended: ${ended}`).toBe(`In code \`QG-3\` and \`QA-404\`, in a link ${model}, in prose *QG-3*.\n\`\`\`\nQG-3 in a fence\n\`\`\``)
})

test('italics never fuse with the model own emphasis: a word already in italics keeps its marks, a link goes inside', async ($, on) => {
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  const line = 'Bold **QG-3**, italic *QG-3*, underscored _QG-3_, struck ~~QA-404~~ and ~~QG-3~~, italic *QA-225*.'
  const { ended } = await streamedAndEnded($, on, w, [line])
  expect(ended, `ended: ${ended}`).toBe(
    `Bold **_QG-3_**, italic *QG-3*, underscored _QG-3_, struck ~~QA-404~~ and ~~*QG-3*~~, italic *${AC_LINK}*.`,
  )
  // A word in italics is read as the word; a bold or struck one as written, its marks around the word. The ended reply
  // holds the model's italics around the mod's link, read with its stars, so that line is asked once more.
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual([
    'Bold **QG-3**, italic QG-3, underscored QG-3, struck ~~QA-404~~ and ~~QG-3~~, italic QA-225.',
    'Bold **QG-3**, italic QG-3, underscored QG-3, struck ~~QA-404~~ and ~~QG-3~~, italic *QA-225*.',
  ])
})

test('a streamed link whose address is now retired is drawn ended in italics, and one now refused plain', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  // QG-3 opened while the reply streamed; its file is gone since.
  const ui = await $.ui.mount({ ...REPLY, props: { text: `Was [QG-3](file://${ROOT}/docs/x.md#3), now gone.`, isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe('Was *QG-3*, now gone.')
  await ui.redraw({ text: `Was [QA-404](file://${ROOT}/docs/y.md#4), now refused.`, isFirstOfReply: true })
  await clock.settle()
  expect(await drawnText(ui)).toBe('Was QA-404, now refused.')
  await ui.unmount()
})

test('a retired address takes the italic mark no neighbour holds, and stays plain beside both', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], texts: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  // Only a link the stream drew can stand between the two marks: an address the model wrote beside a `_` is no
  // address to the engine, which reads none touching a word character. The model's `*.*` and `_._` are words in
  // italics, read as `.`, so the engine reads `.QG-3.` and answers the address retired.
  const own = `[QG-3](file://${ROOT}/docs/x.md#3)`
  const ui = await $.ui.mount({ ...REPLY, props: { text: `A *.*${own}*.* b _._${own}_._ c *.*${own}_._ d _._${own}*.*`, isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui)).toBe('A *.*_QG-3_*.* b _._*QG-3*_._ c *.*QG-3_._ d _._QG-3*.*')
  expect(w.texts, `texts sent: ${JSON.stringify(w.texts)}`).toEqual(['A .QG-3. b .QG-3. c .QG-3. d .QG-3.'])
  await ui.unmount()
})

// -- the client authenticates its engine (AC-241) -----------------------------------------------------------------------

test('the test engine computes HMAC-SHA256 as RFC 4231 and Python do', async () => {
  // RFC 4231, section 4, test cases 1 to 4 (HMAC-SHA-256).
  expect(hmacHex('0b'.repeat(20), 'Hi There'), 'RFC 4231, test case 1').toBe('b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7')
  expect(hmacHex(toHexOf('Jefe'), 'what do ya want for nothing?'), 'RFC 4231, test case 2').toBe('5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843')
  expect(hmacHexBytes('aa'.repeat(20), new Uint8Array(50).fill(0xdd)), 'RFC 4231, test case 3').toBe('773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe')
  expect(hmacHexBytes('0102030405060708090a0b0c0d0e0f10111213141516171819', new Uint8Array(50).fill(0xcd)), 'RFC 4231, test case 4').toBe('82558a389a443c0ea4cc819899f2083a85f0faa3e578f8077a2e3ff46729665b')
  // Python 3.12: hmac.new(bytes.fromhex('6b' * 32), message.encode(), hashlib.sha256).hexdigest()
  // The `<git dir>` both proofs carry is the X-Tessera-Git-Dir value as sent: here GITDIR as encodeURIComponent writes it.
  const named = encodeURIComponent(GITDIR)
  expect(named).toBe('%2Fwork%2Fclone%2F.git')
  expect(hmacHex(KEY, `tessera engine\n${'00'.repeat(16)}\n${CLONE_ID}\n${named}`)).toBe('dcef618154c1d3c1b9eeb56523993b6d5c5292b5b844d86ea59069ca0220907b')
  expect(hmacHex(KEY, `tessera client\n${'00'.repeat(16)}\n${CLONE_ID}\n${named}\nPOST\n/v1/text-links`)).toBe('a979b407070b0fa171232acf578e0f8092b47d21684be43947ef349de706a7a9')
})

test('a peer on the engine port that does not prove the key receives no text and draws no link', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, squatter: true, asked: [], ran: [], paths: [], texts: [], received: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui), 'no link drawn from the squatter').toBe('See QA-225.')
  expect(w.paths, `paths sent: ${JSON.stringify(w.paths)}`).toEqual(['/v1/door'])
  expect(w.received, `bodies received: ${JSON.stringify(w.received)}`).toEqual([''])
  expect(w.texts, 'no text reached the squatter').toEqual([])
  await ui.unmount()
})

test('the engine of another clone, holding the key engine.json names, receives no text and draws no link', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, cloneId: 'f'.repeat(32), asked: [], ran: [], paths: [], texts: [], received: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui), 'no link drawn from another clone\'s engine').toBe('See QA-225.')
  expect(w.paths, `paths sent: ${JSON.stringify(w.paths)}`).toEqual(['/v1/door'])
  expect(w.texts, 'no text reached another clone\'s engine').toEqual([])
  await ui.unmount()
})

/** What reaches the engine of a session whose host is `w`, and what its reply shows. */
async function contacted($: Parameters<Parameters<typeof test>[1]>[0], on: On, w: World): Promise<string> {
  const clock = mock.clock(on)
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  const drawn = await drawnText(ui)
  await ui.unmount()
  return drawn
}

test('on Linux, an engine whose engine.json belongs to another account is not contacted, is sent no variable and draws no link', async ($, on) => {
  const w: World = { isClone: true, engine: true, foreign: true, asked: [], ran: [], paths: [], bodies: [], owners: [] }
  expect(await contacted($, on, w)).toBe('See QA-225.')
  expect({ paths: w.paths, bodies: w.bodies }).toEqual({ paths: [], bodies: [] })
  expect(w.owners?.[0]).toEqual(['/usr/bin/test', '-O', ENGINE_JSON])
})

test('on macOS, an engine whose engine.json belongs to another account is not contacted, is sent no variable and draws no link', async ($, on) => {
  const w: World = { isClone: true, engine: true, foreign: true, platform: 'macos', asked: [], ran: [], paths: [], bodies: [], owners: [] }
  expect(await contacted($, on, w)).toBe('See QA-225.')
  expect({ paths: w.paths, bodies: w.bodies }).toEqual({ paths: [], bodies: [] })
  expect(w.owners?.[0]).toEqual(['/usr/bin/test', '-O', ENGINE_JSON])
})

test('an engine.json of another account that the session\'s own engine replaces before the owner is asked is not contacted', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, followed: true, asked: [], ran: [], paths: [], bodies: [], owners: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(w.owners, 'the premise: the owner is asked, and the file is by then the session\'s').toEqual([['/usr/bin/test', '-O', ENGINE_JSON]])
  expect({ paths: w.paths, bodies: w.bodies }, 'the engine first read is contacted').toEqual({ paths: [], bodies: [] })
  await clock.advance(2_500)
  await clock.settle()
  await ui.redraw({ text: 'See QA-225. More.', isFirstOfReply: true })
  await clock.settle()
  expect(await drawnText(ui), 'the session\'s own engine draws the links').toContain('](file://')
  await ui.unmount()
})

test('an engine whose account the host cannot tell is not contacted', async ($, on) => {
  const w: World = { isClone: true, engine: true, noOwner: true, asked: [], ran: [], paths: [], bodies: [] }
  expect(await contacted($, on, w)).toBe('See QA-225.')
  expect({ paths: w.paths, bodies: w.bodies }).toEqual({ paths: [], bodies: [] })
})

test('the account of an engine is asked once, not at each request', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, asked: [], ran: [], paths: [], owners: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()
  for (const text of ['See QA-225.', 'And QG-21.2.']) {
    const ui = await $.ui.mount({ ...REPLY, requestId: text, props: { text, isFirstOfReply: true } })
    await clock.settle()
    expect(await drawnText(ui)).toContain('](file://')
    await ui.unmount()
  }
  expect(w.paths).toEqual(['/v1/door', '/v1/text-links', '/v1/door', '/v1/text-links'])
  expect(w.owners).toEqual([['/usr/bin/test', '-O', ENGINE_JSON]])
})

test('on Windows, where no program is run for it, the engine whose engine.json the session can read is asked', async ($, on) => {
  const w: World = { isClone: true, engine: true, platform: 'windows', env: { PATH: 'C:\\Git\\cmd' }, files: ['C:\\Git\\cmd\\git.exe'], asked: [], ran: [], paths: [], owners: [] }
  expect(await contacted($, on, w)).toContain('](file://')
  expect({ paths: w.paths, owners: w.owners }).toEqual({ paths: ['/v1/door', '/v1/text-links'], owners: [] })
})

test('an answer to the text that does not prove the key draws no link, though the door proved it', async ($, on) => {
  const clock = mock.clock(on)
  const w: World = { isClone: true, engine: true, unprovenLinks: true, asked: [], ran: [], paths: [], texts: [], received: [] }
  world(on, w)
  await $.session.start({ cwd: ROOT, surface: 'terminal', isInteractive: true })
  await clock.settle()

  const ui = await $.ui.mount({ ...REPLY, props: { text: 'See QA-225.', isFirstOfReply: true } })
  await clock.settle()
  expect(await drawnText(ui), 'no link drawn from an unproven answer').toBe('See QA-225.')
  expect(w.paths, `paths sent: ${JSON.stringify(w.paths)}`).toEqual(['/v1/door', '/v1/text-links'])
  await ui.unmount()
})
