/**
 * Tessera citation links (RUL-132): each address a reply cites is
 * drawn as a link to its file and the line of its definition, the address
 * itself being the link.
 *
 * Silence outside a Tessera clone: at session start the mod finds the clone
 * (git toplevel and git dir, a `.tessera/registries.toml`); with none, every
 * hook hands on unchanged.
 *
 * Colour without links inside a terminal Tessera's VS Code extension links: the extension sets
 * `TESSERA_TERMINAL_LINKS=editor` in its window's terminals, and a session
 * started with it draws each address in Claude Code's link colour with no
 * hyperlink, as a Markdown link with an empty target (`[AC-226]()`), which Claude Code draws in that colour without
 * an OSC 8 target. The extension links that terminal's text itself, its
 * pointer and its ctrl-click; a hyperlink drawn here would take the ctrl-click
 * and open on the window's local side, where a Remote-WSL file is not found.
 * There `openWith` draws nothing of its own: a plain click has no link to land
 * on.
 *
 * The engine finds and places the addresses: the mod parses none. It reads a
 * reply's Markdown into lines, and each line into prose, pieces kept as written
 * (code spans, links the model wrote), the mod's own links and words in italics.
 * It sends the engine's `/v1/text-links` a line's text with the kept pieces
 * blanked to spaces of their width and each own link's label and italic word
 * in its place, and splices a link at every span the engine answers that
 * opens, at the definition's line, and italics at every retired one. Lines of a
 * fenced block are not sent. The lines of one drawing go in one request, joined
 * by newlines, up to the 32 768 bytes the engine reads of a text.
 *
 * The engine is found on every request, never once: each request reads
 * `<git dir>/tessera/engine.json` afresh, so an engine started or stopped
 * mid-session is seen at the next drawing. The mod never starts an engine; the
 * Tessera plugin's SessionStart hook (`tessr system hint --session`) requests that
 * start. While no engine answers, the mod asks again at most every RETRY_MS,
 * and the drawing stays as Claude Code drew it.
 *
 * Two drawings carry a reply, and the mod rewrites both:
 *
 * - While the reply streams, Claude Code draws each batch of completed lines
 *   as the `MessageDisplay` event's `displayContent`; no `ui.render` is raised
 *   for it. The `turn.step` hook reads the streamed text and asks the engine
 *   for each line the moment it is complete; the `MessageDisplay` hook waits
 *   at most WAIT_MS for an answer still out, then draws the lines.
 * - Once the reply ends it is an `AssistantMessage` row, drawn through
 *   `ui.render` on every redraw (scrolling included). That hook never waits:
 *   it links what the session's `$.state` holds and asks for the rest in the
 *   background; each answer's write draws again exactly the rows that read it.
 *   Its text already holds the links the streamed lines were drawn with: a
 *   link whose target is a file of this clone at a line, or empty, is read as
 *   its label, and linked afresh when the engine answers one span over the
 *   whole label, so the ended reply is the mod's drawing (openWith's Markdown)
 *   and points at the line as it stands now. A line so read is the line as it
 *   streamed, so its answer serves both drawings.
 *
 * An answer is fresh until a batch of tool calls ends or a turn starts (either
 * may have moved a line); a stale answer is drawn while it is asked again.
 *
 * The stored reply and what the model sees are untouched: `displayContent`
 * and a `ui.render` rewrite change the drawing alone, and the `turn.step` hook
 * passes every chunk on unchanged. Addresses inside code spans, fenced blocks
 * and links the model wrote stay as written, as do addresses the engine
 * classifies not at all (a provisional id, an unbound entry's).
 *
 * Retired addresses (the editor's grey, AC-223): the engine also answers each
 * address that opens nothing with its kind, `refused` where `check` refuses
 * it and `retired` where its retired entry's file or row is gone. The mod
 * draws a retired one in italics, `*ADDR*` (`_ADDR_` beside a `*`), which
 * Claude Code 2.1.317 draws as `ESC[3m`; with the option `markRetired` off it
 * stays plain. A refused one stays plain: that version shows `~~x~~` as
 * written, tildes included (no `ESC[9m`, read in tmux), and a combining
 * stroke would travel with a copy. A word already in italics (`*x*`, `_x_`,
 * the model's or the streamed drawing's) is read as its word, its marks kept
 * as written: the ended reply holds what the streamed lines were drawn with,
 * so its line is the one the engine already answered, and an address in
 * italics is not put in italics twice; where the model's italics stand around
 * the mod's link (`*[ADDR](…)*`), that line is read with its stars and asked
 * once more. Beside both `*` and `_` an address is
 * not put in italics, so a mark never fuses with the model's own.
 *
 * Each link's target is `file://<path>#<line>`, which a ctrl-click hands to the
 * terminal; VS Code takes the line from `#<line>`, never `#L<line>`. With the
 * option `openWith` set (say "code -g"), the mod draws the ended reply itself
 * as a Markdown whose links it answers: a plain click runs
 * `<openWith> <path>:<line>` on the host instead of letting the terminal open
 * the URL. That drawing puts back the bullet Claude Code draws before a block
 * that opens a reply, in the same cells, so the reply does not move when it
 * ends. No hook can take the bullet away: a streamed reply raises no
 * `ui.render`, and Claude Code draws its bullet while it streams.
 */
import type { EngineInterface, Register } from 'claude-code'

import type { Link, Spot } from '../types'

type Clone = { root: string; gitdir: string }
/**
 * The engine `engine.json` names: its URL, the key it proves (32 bytes), and the headers every request carries; and
 * the clone both proofs bind, its clone id and its `$GIT_DIR` as `X-Tessera-Git-Dir` names it, percent-encoded, the
 * directory the engine judges by device and inode (ADR-3.2).
 */
type Engine = { url: string; key: Uint8Array; headers: Record<string, string>; cloneId: string; gitdir: string }
/** Where a text's walk stands at a line's start: inside a fenced block (and its marker) or not. */
type Fence = { inFence: boolean; mark: string }
type Flight = { since: number; done: Promise<void> }
/**
 * A piece of a line as the engine reads it: prose, read as written; kept as
 * written (a code span, a link the model wrote), read as spaces of its width;
 * a link of the mod's own, read as its label; or a word in italics, read as
 * the word. `at` is where it starts in
 * the line's key, `from` in the line as written.
 */
type Piece = { kind: 'prose' | 'kept' | 'own' | 'italic'; written: string; label: string; at: number; from: number }
/** A line the engine is asked for: its key (the text the engine reads) and its pieces. */
type Read = { key: string; pieces: Piece[] }
/** A line of a walked text: as written, and how the engine reads it (null: in a fence, or nothing to read). */
type Walked = { written: string; read: Read | null }

/** How long the mod leaves the engine alone after it did not answer. */
const RETRY_MS = 2_000
/** A request older than this no longer holds its line: a later drawing asks again. */
const FLIGHT_MS = 5_000
/** How long a streamed flush waits for an answer still out before its lines are drawn. */
const WAIT_MS = 250
/** The bytes of a text `/v1/text-links` reads (AC-227): a request's lines stay within them. */
const TEXT_BYTES = 32_768
/** The variable Tessera's VS Code extension sets in the terminals it links. */
const EDITOR_LINKS = 'editor'

const OUTSIDE: Fence = { inFence: false, mark: '' }
/** Claude Code's reply bullet, and the one it draws on macOS instead. */
const BULLET = '\u25CF'
const BULLET_MACOS = '\u23FA'

const FENCE = /^\s{0,3}(```|~~~)/
const CODE_SPAN = /(`+)(?!`)(.+?)(?<!`)\1(?!`)/g
const LINK = /\[([^\]\n]*)\]\(([^)\s]*)\)/g
/** A word in italics no like mark touches: between `*`, or between `_` not inside a word. */
const ITALIC = /(?<!\*)\*([^\s*_]+)\*(?!\*)|(?<![\w_])_([^\s*_]+)_(?![\w_])/g
/** The italic marks, the first one no neighbour holds drawn. */
const ITALICS = ['*', '_'] as const
/** A target's escaped path and line, once `file://` is taken off. */
const PATH_LINE = /^(\/[^#]*)#(\d+)$/
/** A Windows absolute path as a file URL carries it after `file://`. */
const WINDOWS_PATH = /^\/[A-Za-z]:\//
const FILE_HEAD = 'file://'
/** A key, a nonce or a proof: lowercase hexadecimal. */
const KEY_HEX = /^[0-9a-f]{64}$/
/** A clone id as `clone-id`'s first line holds it (ADR-3.2, UGD-15): 32 lowercase hexadecimal characters. */
const CLONE_ID_HEX = /^[0-9a-f]{32}$/
/** The bytes of a nonce the mod draws for each request. */
const NONCE_BYTES = 16
/** HMAC-SHA256's block, in bytes (RFC 2104): the key is padded with zeros to it. */
const HMAC_BLOCK = 64

let clone: Clone | null = null
/** True in a terminal Tessera's VS Code extension links: an address is coloured, never a hyperlink. */
let colourOnly = false
/** The option `markRetired`: retired addresses in italics; false draws them plain. */
let markRetired = true
/** The glyph Claude Code draws before a reply's first line on this host. */
let bullet = BULLET
/** Whether the engine runs on Windows, where a program is `<name>.exe` and PATH's separator `;`. */
let windows = false
/** Lines answered since the last batch of tool calls ended or turn started, by key. */
const fresh = new Set<string>()
/** Lines asked and not yet answered, by key. */
const flying = new Map<string, Flight>()
/**
 * The engine's answers this module received, as written to `$.state`. A
 * dispatch's `$.state.get` reads one moment, so a hook that waits for an
 * answer reads it here; a drawing reads `$.state`, which redraws it.
 */
const answers = new Map<string, Spot[]>()
/** Per streaming message, where its flushes' walk stands. */
const flushes = new Map<string, Fence>()
/** No engine contact before this instant: the last one found no engine. */
let quietUntil = 0
/** True while the last contact found no engine; its return redraws every reply. */
let engineDown = false
/** The `engine.json`, as read, last found to belong to the session's account: its key names one engine, asked about once. */
let owned: string | null = null

export const register: Register = (on, options) => {
  const openWith = typeof options.openWith === 'string' ? options.openWith.trim() : ''
  markRetired = options.markRetired !== false

  on('session.start', async ($, e, next) => {
    colourOnly = (await $.env.get('TESSERA_TERMINAL_LINKS')) === EDITOR_LINKS
    windows = (await $.session.info()).platform === 'windows'
    clone = await cloneAt($, e.cwd)
    if (clone !== null && openWith !== '' && !colourOnly) bullet = await bulletOf($)
    fresh.clear()
    flying.clear()
    flushes.clear()
    answers.clear()
    quietUntil = 0
    engineDown = false
    owned = null
    return next(e)
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId === undefined) fresh.clear()
    return next(e)
  })

  // Observe only: a failure here must never block the batch, so the handler hands it on.
  on('classic.PostToolBatch', ($, e, next) => {
    fresh.clear()
    return next(e)
  }).catch(($, e, next) => next(e))

  on('turn.step', async function* ($, e, next) {
    const stream = next(e)
    const at = clone
    if (e.agentId !== undefined || at === null) return yield* stream
    const own = ownTargetsOf(at)
    const pending = new Map<number, { text: string; fence: Fence }>()
    for await (const chunk of stream) {
      if (chunk.kind === 'text') {
        const held = pending.get(chunk.index) ?? { text: '', fence: OUTSIDE }
        const text = held.text + chunk.text
        const cut = text.lastIndexOf('\n')
        if (cut < 0) {
          pending.set(chunk.index, { text, fence: held.fence })
        } else {
          const scan = walk(text.slice(0, cut), held.fence, own)
          pending.set(chunk.index, { text: text.slice(cut + 1), fence: scan.end })
          const keys = keysOf(scan.lines)
          if (keys.length > 0) void ask($, keys)
        }
      }
      yield chunk
    }
    for (const held of pending.values()) {
      const keys = keysOf(walk(held.text, held.fence, own).lines)
      if (keys.length > 0) void ask($, keys)
    }
    return await stream.result
  })

  // A failure draws the lines as they came: the handler hands the flush on.
  on('classic.MessageDisplay', async ($, e, next) => {
    const below = await next(e)
    const at = clone
    if (at === null) return below
    const start = flushes.get(e.message_id) ?? OUTSIDE
    const text = below.displayContent ?? e.delta
    const scan = walk(text, start, ownTargetsOf(at))
    if (e.final) flushes.delete(e.message_id)
    else flushes.set(e.message_id, scan.end)
    const keys = keysOf(scan.lines)
    if (keys.length === 0) return below
    await Promise.race([ask($, keys), $.clock.sleep(WAIT_MS)])
    const drawing = drawnLines(scan.lines, answers)
    if (!drawing.owned) return below
    return { ...below, displayContent: drawing.text }
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const at = clone
    if (at === null || e.props.isSummary) return next(e)
    const { lines } = walk(e.props.text, OUTSIDE, ownTargetsOf(at))
    const keys = keysOf(lines)
    if (keys.length === 0) return next(e)
    // Read while drawing, each line's answer subscribes this row: its write draws the row again.
    const held = new Map<string, Spot[]>()
    for (const key of keys) {
      const { value } = await $.state.get({ plugin: 'tessera-citation-links', key: 'spots', id: key })
      if (value !== undefined) held.set(key, value)
    }
    if (keys.some((key) => !fresh.has(key))) void ask($, keys)
    const drawing = drawnLines(lines, held)
    if (!drawing.owned) return next(e)
    if (openWith === '' || colourOnly) return next({ ...e, props: { ...e.props, text: drawing.text } })

    const { Box, Text, Markdown } = $.ui.resolve(e)
    const argv = openWith.split(/\s+/)
    const markdown = (
      <Markdown
        key={`tessera-${e.requestId}`}
        text={drawing.text}
        onLinkPress={(link) => {
          const pressed = linkAt(link.href)
          if (pressed === null) return
          void opened($, argv, `${pressed.file}:${pressed.line}`)
        }}
      />
    )
    if (!e.props.isFirstOfReply) return markdown
    // Claude Code draws a block that opens a reply as its bullet in a two-cell gutter, then the text, and a streamed
    // reply that way from its first line: drawn the same here, the reply keeps its cells when this drawing takes over.
    return (
      <Box flexDirection="row">
        <Box width={2} flexShrink={0}>
          <Text color="text">{bullet}</Text>
        </Box>
        <Box flexGrow={1} flexShrink={1}>
          {markdown}
        </Box>
      </Box>
    )
  })
}

/**
 * Whether a PATH entry, or a command, names a place no working directory can move: on Windows a drive or UNC root
 * with a root path (`C:bin` and `\\bin` hang on the current directory or drive), elsewhere a path from `/`.
 */
function absolute(entry: string): boolean {
  return windows ? /^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/]+[^\\/])/.test(entry) : entry.startsWith('/')
}

/**
 * The file a command names, as an absolute path: an absolute command as written; a bare name looked up in the
 * absolute directories of PATH alone, as `<name>.exe` on Windows, never a `.bat` or `.cmd`; a relative path, or a
 * name no such directory holds, null. A command run by its bare name can be looked up in its working directory, the
 * session's, which is the project's folder.
 */
async function programOf($: EngineInterface, command: string): Promise<string | null> {
  if (absolute(command)) return command
  if (/[\\/]/.test(command)) return null
  const separator = windows ? '\\' : '/'
  for (const entry of ((await $.env.get('PATH')) ?? '').split(windows ? ';' : ':')) {
    if (!absolute(entry)) continue
    const candidate = `${entry.replace(/[\\/]+$/, '')}${separator}${command}${windows ? '.exe' : ''}`
    try {
      if ((await $.fs.stat(candidate)).kind === 'file') return candidate
    } catch {
      // Not in this directory: the next one.
    }
  }
  return null
}

/** `openWith` run on a clicked citation's `<path>:<line>`, its program found by `programOf`; a failure is a toast. */
async function opened($: EngineInterface, argv: string[], at: string): Promise<void> {
  const [command = '', ...rest] = argv
  const program = await programOf($, command)
  if (program === null) {
    $.ui.toast(`tessera: openWith names ${command}, which is neither an absolute path nor in an absolute directory of PATH`)
    return
  }
  try {
    const result = await $.process.run([program, ...rest, at])
    if (result.exitCode !== 0) $.ui.toast(`tessera: ${command} exited ${result.exitCode}: ${result.stderr.slice(0, 200)}`)
  } catch (error) {
    $.ui.toast(`tessera: could not run ${command}: ${error instanceof Error ? error.message : String(error)}`)
  }
}

/** The Tessera clone the session runs in, or null outside one, and outside one when no git is found. */
async function cloneAt($: EngineInterface, cwd: string): Promise<Clone | null> {
  const program = await programOf($, 'git')
  if (program === null) return null
  const git = await $.process.run([program, 'rev-parse', '--show-toplevel', '--absolute-git-dir'], { cwd })
  if (git.exitCode !== 0) return null
  const [root = '', gitdir = ''] = git.stdout.trim().split('\n')
  if (root === '' || gitdir === '') return null
  return (await $.fs.exists(`${root}/.tessera/registries.toml`)) ? { root, gitdir } : null
}

/**
 * The session's environment as the engine is told it (ADR-3.2.2): what git finds its programs and its configuration by,
 * each variable asked of the host by its own name, the one way the host gives one. One that is not set is not sent.
 */
async function environmentOf($: EngineInterface): Promise<Record<string, string>> {
  const asked = {
    PATH: await $.env.get('PATH'),
    HOME: await $.env.get('HOME'),
    XDG_CONFIG_HOME: await $.env.get('XDG_CONFIG_HOME'),
    GIT_CONFIG_GLOBAL: await $.env.get('GIT_CONFIG_GLOBAL'),
    ...(windows
      ? {
          USERPROFILE: await $.env.get('USERPROFILE'),
          HOMEDRIVE: await $.env.get('HOMEDRIVE'),
          HOMEPATH: await $.env.get('HOMEPATH'),
          PROGRAMDATA: await $.env.get('PROGRAMDATA'),
          SYSTEMROOT: await $.env.get('SYSTEMROOT'),
          TEMP: await $.env.get('TEMP'),
        }
      : {}),
  }
  return Object.fromEntries(Object.entries(asked).filter((held): held is [string, string] => typeof held[1] === 'string'))
}

/** The bullet Claude Code draws on this host: its macOS glyph on macOS, else its other one. */
async function bulletOf($: EngineInterface): Promise<string> {
  return (await $.session.info()).platform === 'macos' ? BULLET_MACOS : BULLET
}

/**
 * True when the `engine.json` read as `text` belongs to the session's account. The host's `$.fs.stat` names no owner, so
 * on Linux and macOS `test -O` is asked, and the file read again after it, so that the answer is about this text; no
 * program that answers is a no. On Windows nothing is asked: an engine writes the file readable by its own account alone,
 * so that the session read it is all the host can tell.
 */
async function ofThisAccount($: EngineInterface, path: string, text: string): Promise<boolean> {
  if (windows || text === owned) return true
  const program = await programOf($, 'test')
  if (program === null || (await $.process.run([program, '-O', path])).exitCode !== 0) return false
  if ((await $.fs.read(path)) !== text) return false
  owned = text
  return true
}

/**
 * The engine serving the clone now, read from its `engine.json`, with the clone id its `clone-id` holds, which both
 * proofs carry beside the clone's `$GIT_DIR` (ADR-3.2): the engine draws or checks that id at its start, so the mod
 * reads it as the engine left it and never writes it. Null when no engine is advertised, when the file names no key,
 * an engine of a build before the key, which serves this mod nothing, when no clone id is there to prove, or when the
 * file is not known to belong to the session's account (`ofThisAccount`): nothing is then sent to its engine (ADR-3.2.2).
 */
async function engineOf($: EngineInterface, at: Clone): Promise<Engine | null> {
  const path = `${at.gitdir}/tessera/engine.json`
  const idPath = `${at.gitdir}/tessera/clone-id`
  if (!(await $.fs.exists(path)) || !(await $.fs.exists(idPath))) return null
  let info: { port?: unknown; key?: unknown; build?: unknown; api?: unknown }
  let cloneId: string
  try {
    const text = await $.fs.read(path)
    if (!(await ofThisAccount($, path, text))) return null
    info = JSON.parse(text) as typeof info
    cloneId = (await $.fs.read(idPath)).split('\n')[0] ?? ''
  } catch {
    return null
  }
  if (typeof info.port !== 'number' || typeof info.key !== 'string' || !KEY_HEX.test(info.key) || typeof info.build !== 'string') return null
  if (!CLONE_ID_HEX.test(cloneId)) return null
  return {
    cloneId,
    gitdir: encodeURIComponent(at.gitdir),
    url: `http://127.0.0.1:${info.port}`,
    key: fromHex(info.key),
    headers: {
      'X-Tessera-Build': info.build,
      'X-Tessera-API': String(info.api),
      'Content-Type': 'application/json',
    },
  }
}

/**
 * One POST to the engine: its status and JSON body, or null when no engine of this clone answered.
 *
 * The client authenticates its engine: `fetch` sends a body with its headers and shows no go-ahead, so the
 * mod first sends `GET /v1/door`, which has no body, and sends the POST, on a new connection, only once that answer
 * carries the engine's proof of the key for its nonce. Each request carries the mod's proof of the key for a nonce of
 * its own; an answer that does not carry the engine's proof is taken as no engine answering.
 */
async function call($: EngineInterface, engine: Engine, path: string, body: unknown): Promise<{ status: number; json: Record<string, unknown> } | null> {
  try {
    if ((await proven($, engine, 'GET', '/v1/door', undefined)) === null) return null
    const response = await proven($, engine, 'POST', path, JSON.stringify(body))
    if (response === null) return null
    const json = JSON.parse(response.text) as Record<string, unknown>
    const error = json.error as { code?: unknown } | undefined
    // Not an answer about the text: a refused credential, another build, an engine stopping.
    if (response.status === 403 || response.status === 409 || response.status === 503) return null
    if (typeof error?.code === 'string' && error.code.startsWith('E-ENGINE')) return null
    return { status: response.status, json }
  } catch {
    return null
  }
}

/**
 * One request naming the clone's `$GIT_DIR` as git prints it, percent-encoded, in `X-Tessera-Git-Dir`, which the
 * engine judges by device and inode, with the mod's proof of the key for a nonce of its own, the clone id and that
 * header's value as sent; its answer when it carries the engine's proof for the same, else null (ADR-3.2).
 */
async function proven($: EngineInterface, engine: Engine, method: string, path: string, body: string | undefined): Promise<{ status: number; text: string } | null> {
  const nonce = toHex(crypto.getRandomValues(new Uint8Array(NONCE_BYTES)))
  const response = await $.http.fetch(`${engine.url}${path}`, {
    method,
    headers: {
      ...engine.headers,
      Authorization: `Tessera ${hmac(engine.key, `tessera client\n${nonce}\n${engine.cloneId}\n${engine.gitdir}\n${method}\n${path}`)}`,
      'X-Tessera-Nonce': nonce,
      'X-Tessera-Git-Dir': engine.gitdir,
    },
    ...(body === undefined ? {} : { body }),
  })
  return same(response.headers['x-tessera-proof'] ?? '', hmac(engine.key, `tessera engine\n${nonce}\n${engine.cloneId}\n${engine.gitdir}`)) ? response : null
}

/** The round constants of SHA-256 (FIPS 180-4, 4.2.2). */
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
  0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
  0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
  0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
  0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
  0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
])

/**
 * SHA-256 (FIPS 180-4), the mod's own and synchronous (ADR-3.4): the runtime's digest completes outside the clock by
 * which the kit settles the mod's tests (ADR-3.3, the mod's own SHA-256), so each proof is computed in the turn that
 * builds its request.
 */
function sha256(data: Uint8Array): Uint8Array {
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19])
  const length = Math.ceil((data.length + 9) / 64) * 64
  const padded = new Uint8Array(length)
  padded.set(data)
  padded[data.length] = 0x80
  const bits = new DataView(padded.buffer)
  bits.setUint32(length - 8, Math.floor(data.length / 0x20000000))
  bits.setUint32(length - 4, (data.length * 8) >>> 0)
  const w = new Uint32Array(64)
  const rotr = (x: number, n: number): number => (x >>> n) | (x << (32 - n))
  for (let at = 0; at < length; at += 64) {
    for (let i = 0; i < 16; i++) w[i] = bits.getUint32(at + i * 4)
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(w[i - 15]!, 7) ^ rotr(w[i - 15]!, 18) ^ (w[i - 15]! >>> 3)
      const s1 = rotr(w[i - 2]!, 17) ^ rotr(w[i - 2]!, 19) ^ (w[i - 2]! >>> 10)
      w[i] = w[i - 16]! + s0 + w[i - 7]! + s1
    }
    let a = h[0]!, b = h[1]!, c = h[2]!, d = h[3]!, e = h[4]!, f = h[5]!, g = h[6]!, k = h[7]!
    for (let i = 0; i < 64; i++) {
      const t1 = (k + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + SHA256_K[i]! + w[i]!) >>> 0
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0
      k = g
      g = f
      f = e
      e = (d + t1) >>> 0
      d = c
      c = b
      b = a
      a = (t1 + t2) >>> 0
    }
    h[0] += a
    h[1] += b
    h[2] += c
    h[3] += d
    h[4] += e
    h[5] += f
    h[6] += g
    h[7] += k
  }
  const out = new Uint8Array(32)
  const view = new DataView(out.buffer)
  for (let i = 0; i < 8; i++) view.setUint32(i * 4, h[i]!)
  return out
}

/** HMAC-SHA256 (RFC 2104) of `message`'s UTF-8 bytes under `key`, 32 bytes, so shorter than the block: 64 lowercase hexadecimal characters. */
function hmac(key: Uint8Array, message: string): string {
  const text = new TextEncoder().encode(message)
  const inner = new Uint8Array(HMAC_BLOCK + text.length)
  const outer = new Uint8Array(HMAC_BLOCK + 32)
  for (let i = 0; i < HMAC_BLOCK; i++) {
    inner[i] = (key[i] ?? 0) ^ 0x36
    outer[i] = (key[i] ?? 0) ^ 0x5c
  }
  inner.set(text, HMAC_BLOCK)
  outer.set(sha256(inner), HMAC_BLOCK)
  return toHex(sha256(outer))
}

/** Whether two proofs are equal, every character compared whatever the first difference. */
function same(found: string, expected: string): boolean {
  if (found.length !== expected.length) return false
  let differ = 0
  for (let i = 0; i < expected.length; i++) differ |= found.charCodeAt(i) ^ expected.charCodeAt(i)
  return differ === 0
}

function toHex(bytes: Uint8Array): string {
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
}

function fromHex(hex: string): Uint8Array {
  return Uint8Array.from(hex.match(/../g) ?? [], (pair) => parseInt(pair, 16))
}

async function unreachable($: EngineInterface): Promise<void> {
  quietUntil = (await $.clock.now()) + RETRY_MS
  engineDown = true
}

/** After a contact that found the engine: when it had been gone, every reply drawn meanwhile is drawn again. */
function reached($: EngineInterface): void {
  if (engineDown) {
    engineDown = false
    $.ui.invalidate('ui.render')
  }
}

/**
 * Asks the engine for the links of each line and writes each answer that
 * changed; settles once every line not fresh has been answered, or found no
 * engine. A line already asked is not asked twice: its request is waited on.
 */
async function ask($: EngineInterface, keys: string[]): Promise<void> {
  const at = clone
  if (at === null) return
  const now = await $.clock.now()
  const waits: Promise<void>[] = []
  const asked: string[] = []
  for (const key of keys) {
    if (fresh.has(key)) continue
    const flight = flying.get(key)
    if (flight !== undefined && now - flight.since <= FLIGHT_MS) waits.push(flight.done)
    else if (!asked.includes(key)) asked.push(key)
  }
  if (asked.length > 0 && now >= quietUntil) {
    for (const batch of batches(asked)) {
      const done = resolve($, at, batch, now)
      for (const key of batch) flying.set(key, { since: now, done })
      waits.push(done)
    }
  }
  await Promise.all(waits)
}

/** The lines in requests of at most TEXT_BYTES once joined by newlines; a longer line goes alone, and the engine reads its start. */
function batches(keys: string[]): string[][] {
  const encoder = new TextEncoder()
  const out: string[][] = []
  let batch: string[] = []
  let bytes = 0
  for (const key of keys) {
    const size = encoder.encode(key).length
    const joined = batch.length === 0 ? size : bytes + 1 + size
    if (batch.length > 0 && joined > TEXT_BYTES) {
      out.push(batch)
      batch = [key]
      bytes = size
    } else {
      batch.push(key)
      bytes = joined
    }
  }
  if (batch.length > 0) out.push(batch)
  return out
}

/** One `/v1/text-links` request for these lines, joined by newlines; each line's spans written under its key. */
async function resolve($: EngineInterface, at: Clone, keys: string[], since: number): Promise<void> {
  try {
    const engine = await engineOf($, at)
    if (engine === null) {
      await unreachable($)
      return
    }
    const answer = await call($, engine, '/v1/text-links', {
      text: keys.join('\n'),
      tree: 'worktree',
      units: 'utf-16',
      environment: await environmentOf($),
      worktree: at.root,
    })
    if (answer === null || answer.status !== 200) {
      await unreachable($)
      return
    }
    const starts: number[] = []
    let offset = 0
    for (const key of keys) {
      starts.push(offset)
      offset += key.length + 1
    }
    const spots = keys.map((): Spot[] => [])
    for (const found of Array.isArray(answer.json.links) ? (answer.json.links as unknown[]) : []) {
      const { start, end, kind, definition } = found as { start?: unknown; end?: unknown; kind?: unknown; definition?: { path?: unknown; line?: unknown } | null }
      if (typeof start !== 'number' || typeof end !== 'number') continue
      const index = starts.findIndex((first, i) => first <= start && end <= first + (keys[i] ?? '').length)
      const first = starts[index]
      if (first === undefined) continue
      const span = { start: start - first, end: end - first }
      if (kind === 'refused' || kind === 'retired') {
        spots[index]?.push({ ...span, kind })
      } else if (kind === 'opens' && typeof definition?.path === 'string' && typeof definition.line === 'number') {
        spots[index]?.push({ ...span, kind, file: `${at.root}/${definition.path}`, line: definition.line })
      }
    }
    await Promise.all(
      keys.map(async (key, index) => {
        const value = spots[index] ?? []
        answers.set(key, value)
        const ref = { plugin: 'tessera-citation-links', key: 'spots', id: key } as const
        const held = await $.state.get(ref)
        if (JSON.stringify(held.value) !== JSON.stringify(value)) await $.state.set(ref, value)
        fresh.add(key)
      }),
    )
    reached($)
  } finally {
    for (const key of keys) if (flying.get(key)?.since === since) flying.delete(key)
  }
}

/**
 * A `file://` URL of the link's file, each path segment escaped, the line as
 * `#<n>`: the fragment VS Code's terminal reads a line from (`#L<n>` it does
 * not).
 */
function fileUrl(link: Link): string {
  const path = link.file.split('/').map(encodeURIComponent).join('/')
  return `${FILE_HEAD}${path.startsWith('/') ? '' : '/'}${path}#${link.line}`
}

/**
 * An address drawn as the mod's link: to its file and line, or, where the
 * editor links the terminal (`colourOnly`), with an empty target, which
 * Claude Code draws in its link colour with no hyperlink.
 */
function linkText(label: string, spot: Link): string {
  return colourOnly ? `[${label}]()` : `[${label}](${fileUrl(spot)})`
}

/** The file and line a target `fileUrl` wrote names; null for any other target. */
function linkAt(href: string): Link | null {
  if (!href.startsWith(FILE_HEAD)) return null
  const found = PATH_LINE.exec(href.slice(FILE_HEAD.length))
  if (found === null) return null
  try {
    const path = decodeURIComponent(found[1] ?? '')
    // A Windows host's own path (`file:///C:/...`) is `C:/...`.
    return { file: WINDOWS_PATH.test(path) ? path.slice(1) : path, line: Number(found[2]) }
  } catch {
    return null
  }
}

/** The start every target `fileUrl` writes into this clone shares: what tells the mod's own links from the model's. */
function ownTargetsOf(at: Clone): string {
  return fileUrl({ file: `${at.root}/`, line: 0 }).replace(/#0$/, '')
}

/** The keys of the lines a walk sends to the engine, first occurrence first. */
function keysOf(lines: Walked[]): string[] {
  const keys: string[] = []
  for (const { read } of lines) if (read !== null && !keys.includes(read.key)) keys.push(read.key)
  return keys
}

/**
 * Walks a Markdown text from `start` (whether it opens inside a fenced
 * block): each line as written and, outside fences, as the engine reads it;
 * and where the walk ends, for the text that continues it.
 */
function walk(text: string, start: Fence, ownTargets: string): { lines: Walked[]; end: Fence } {
  const lines: Walked[] = []
  let { inFence, mark } = start
  for (const line of text.split('\n')) {
    const fence = FENCE.exec(line)
    if (fence && (!inFence || fence[1] === mark)) {
      inFence = !inFence
      mark = inFence ? (fence[1] ?? '') : ''
      lines.push({ written: line, read: null })
      continue
    }
    lines.push({ written: line, read: inFence ? null : readOf(line, ownTargets) })
  }
  return { lines, end: { inFence, mark } }
}

/** A line outside fences as the engine reads it: its pieces and its key; null when the key holds no text. */
function readOf(line: string, ownTargets: string): Read | null {
  const pieces: Piece[] = []
  let at = 0
  let from = 0
  const add = (kind: 'prose' | 'kept' | 'own', written: string, label: string): void => {
    if (written === '') return
    pieces.push({ kind, written, label, at, from })
    at += label.length
    from += written.length
  }
  const marked = (piece: string): void => {
    let last = 0
    for (const found of piece.matchAll(ITALIC)) {
      const start = found.index ?? 0
      add('prose', piece.slice(last, start), piece.slice(last, start))
      const [written, starred, underscored] = found
      const label = starred ?? underscored ?? ''
      pieces.push({ kind: 'italic', written, label, at, from })
      at += label.length
      from += written.length
      last = start + written.length
    }
    add('prose', piece.slice(last), piece.slice(last))
  }
  const prose = (piece: string): void => {
    let last = 0
    for (const link of piece.matchAll(LINK)) {
      const start = link.index ?? 0
      marked(piece.slice(last, start))
      const [written, label = '', target = ''] = link
      if (label !== '' && (target === '' || (target.startsWith(ownTargets) && linkAt(target) !== null))) add('own', written, label)
      else add('kept', written, ' '.repeat(written.length))
      last = start + written.length
    }
    marked(piece.slice(last))
  }
  let last = 0
  for (const span of line.matchAll(CODE_SPAN)) {
    const start = span.index ?? 0
    prose(line.slice(last, start))
    add('kept', span[0], ' '.repeat(span[0].length))
    last = start + span[0].length
  }
  prose(line.slice(last))
  const key = pieces.map((piece) => piece.label).join('')
  return key.trim() === '' ? null : { key, pieces }
}

/**
 * An address the engine answered (`spot`), its text `label` standing between
 * `before` and `after` in the written line, as the mod draws it: a link where
 * it opens; in italics where retired, unless `markRetired` is off, the text
 * already stands in italics (`italic`), or both italic marks are beside it;
 * else plain, a refused address included.
 */
function spotText(label: string, before: string, after: string, spot: Spot, italic: boolean): string {
  if (spot.kind === 'opens') return linkText(label, spot)
  if (spot.kind !== 'retired' || !markRetired || italic) return label
  const mark = ITALICS.find((candidate) => before !== candidate && after !== candidate)
  return mark === undefined ? label : `${mark}${label}${mark}`
}

/**
 * The walked lines drawn with the spans `spots` holds (`spotText`) at each
 * span of prose or of a word in italics; an own link drawn afresh when one
 * span covers its whole label, and stays as written while its line has no
 * answer; a word in italics keeps its marks. `owned` is true when the drawing
 * holds a link or italics of the mod's.
 */
function drawnLines(lines: Walked[], spots: Map<string, Spot[]>): { text: string; owned: boolean } {
  let owned = false
  const out = lines.map(({ written, read }) => {
    if (read === null) return written
    const answered = spots.get(read.key)
    const parts: string[] = []
    for (const piece of read.pieces) {
      const end = piece.at + piece.label.length
      const inside = (answered ?? []).filter((spot) => piece.at <= spot.start && spot.end <= end)
      if (piece.kind === 'kept') {
        parts.push(piece.written)
      } else if (piece.kind === 'own') {
        const whole = inside.find((spot) => spot.start === piece.at && spot.end === end)
        if (whole === undefined) {
          parts.push(piece.written)
          if (answered === undefined) owned = true
        } else {
          // The label stands where the own link stood, between that link's neighbours.
          const before = written[piece.from - 1] ?? ''
          parts.push(spotText(piece.label, before, written[piece.from + piece.written.length] ?? '', whole, false))
          owned = true
        }
      } else {
        // A word in italics starts after its opening mark; prose starts where it is written.
        const italic = piece.kind === 'italic'
        const offset = italic ? piece.from + (piece.written.length - piece.label.length) / 2 : piece.from
        const opening = offset - piece.from
        parts.push(piece.written.slice(0, opening))
        let last = 0
        for (const spot of inside) {
          const from = spot.start - piece.at
          const to = spot.end - piece.at
          const label = piece.label.slice(from, to)
          const drawn = spotText(label, written[offset + from - 1] ?? '', written[offset + to] ?? '', spot, italic)
          parts.push(piece.label.slice(last, from), drawn)
          last = to
          owned = owned || drawn !== label
        }
        parts.push(piece.label.slice(last), piece.written.slice(opening + piece.label.length))
      }
    }
    return parts.join('')
  })
  return { text: out.join('\n'), owned }
}
