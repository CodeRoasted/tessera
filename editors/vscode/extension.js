"use strict";
// The minimal client of tessr system lsp (UG-5.2): it starts the server and forwards the standard
// requests, each terminal line VS Code asks links for, and each document version's preview spans;
// every answer, diagnostics, a terminal line's links and the preview's spans included, is the engine's.
// No Tessera logic lives here: it finds no address.
const fs = require("fs");
const path = require("path");
const vscode = require("vscode");
const { LanguageClient, LSPErrorCodes } = require("vscode-languageclient/node");
const { previewPlugin, spansOf, linkOf, carried } = require("./preview");

// The links of one terminal line (UG-5.2, terminal links): its spans, tooltips and locations.
const TERMINAL_LINKS = "tessr/terminalLinks";
// The spans of one document for the Markdown preview (UG-5.2, the Markdown preview).
const PREVIEW_SPANS = "tessr/previewSpans";
// The extension's statement, in the environment of its window's terminals, that it links them:
// Claude Code's Tessera mod reads it and draws no hyperlink of its own there: it colours each address
// that opens, so the pointer, the tooltip and the ctrl-click stay this extension's (UG-5.2, terminal links
// beside the Claude Code mod).
const DECLARED = "TESSERA_TERMINAL_LINKS";
const EDITOR = "editor";
// A request VS Code or the server cancelled (a newer line): no link, and nothing to report.
const CANCELLED = [LSPErrorCodes.RequestCancelled, LSPErrorCodes.ServerCancelled];
// The documents the language client syncs, and so the only ones whose spans are asked.
const SYNCED = [{ scheme: "file", language: "markdown" }];
// The event whose folders start the server, as the manifest declares it.
const CONTAINS = "workspaceContains:";
const REFRESH = "markdown.preview.refresh";

let client;
// The client once its server runs; undefined before, and where it never starts.
let running;
// Per document (its URI as VS Code writes it), what the preview needs: the version last asked, the request in
// flight, whether a newer version waits for it to settle, the spans kept for one exact text, and what the last
// parse of that text used.
const documents = new Map();

function activate(context) {
  const declaration = context.environmentVariableCollection;
  declaration.description = "Tessera links the registry addresses this terminal prints (ctrl-click opens them).";
  declaration.clear();
  // The Markdown extension activates every extension that contributes a markdown-it plugin when it first parses a
  // document, and a contributed command activates its extension, whatever `activationEvents` says: so the server
  // starts only where the manifest's own event would have activated the extension, its glob searched in each folder,
  // at its root or below it (UG-5.2, where the extension starts). Which documents the server answers for stays the
  // server's (ADR-25.2.1).
  const contained = (context.extension.packageJSON.activationEvents || [])
    .filter((event) => event.startsWith(CONTAINS))
    .map((event) => event.slice(CONTAINS.length));
  const startWhere = (folders) => {
    for (const folder of folders) {
      for (const glob of contained) {
        vscode.workspace.findFiles(new vscode.RelativePattern(folder, glob), undefined, 1).then(
          (found) => (found.length > 0 ? start(context) : undefined),
          () => undefined
        );
      }
    }
  };
  context.subscriptions.push(
    vscode.commands.registerCommand("tessera.brief", brief),
    vscode.workspace.onDidChangeWorkspaceFolders((event) => startWhere(event.added)),
    vscode.workspace.onDidChangeTextDocument(carry),
    vscode.workspace.onDidCloseTextDocument(forget)
  );
  startWhere(vscode.workspace.workspaceFolders || []);
  // Returned at once: the Markdown extension waits on every plugin's activation before it parses any document.
  return { extendMarkdownIt: (md) => md.use(previewPlugin({ spansFor, rendered })) };
}

// Whether a PATH entry, or a command, names a place no working directory can move: on Windows a drive or UNC root
// with a root path (`C:bin` and `\\bin` hang on the current directory or drive), elsewhere a path from `/`.
function absolute(entry, windows) {
  return windows ? /^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/]+[^\\/])/.test(entry) : entry.startsWith("/");
}

// The file `tessera.command` names, as an absolute path: an absolute command as written; a bare name looked up in
// the absolute directories of `PATH` alone, as `<name>.exe` on Windows, never a `.bat` or `.cmd`; anything else, a
// relative path, none. Started by a bare name, the server would be looked up by Node in its working directory first
// on Windows, which is the workspace's folder.
function program(command) {
  const windows = process.platform === "win32";
  if (absolute(command, windows)) {
    return command;
  }
  if (/[\\/]/.test(command)) {
    return undefined;
  }
  const paths = windows ? path.win32 : path.posix;
  for (const entry of (process.env.PATH || "").split(windows ? ";" : ":")) {
    if (!absolute(entry, windows)) {
      continue;
    }
    const candidate = paths.join(entry, windows ? `${command}.exe` : command);
    try {
      fs.accessSync(candidate, windows ? fs.constants.F_OK : fs.constants.X_OK);
      if (fs.statSync(candidate).isFile()) {
        return candidate;
      }
    } catch {
      // Not in this directory, or not executable: the next one.
    }
  }
  return undefined;
}

// Starts the server once; a server that fails to start leaves the terminals undeclared, its failure shown by the
// language client itself, and one whose command names no file is not started, the reason shown.
function start(context) {
  if (client !== undefined) {
    return;
  }
  const setting = vscode.workspace.getConfiguration("tessera").get("command", "tessr");
  const command = program(setting);
  if (command === undefined) {
    vscode.window.showErrorMessage(
      `Tessera: tessera.command "${setting}" names no tessr: set it to an absolute path, or put tessr in an ` +
        "absolute directory of PATH."
    );
    return;
  }
  client = new LanguageClient(
    "tessera",
    "Tessera",
    { command, args: ["system", "lsp"] },
    { documentSelector: SYNCED, middleware: { provideDocumentSemanticTokens: afterTokens } }
  );
  context.subscriptions.push(vscode.window.registerTerminalLinkProvider({ provideTerminalLinks, handleTerminalLink }));
  const declaration = context.environmentVariableCollection;
  // Declared once the server runs, so the statement is true.
  client.start().then(
    () => {
      running = client;
      declaration.replace(DECLARED, EDITOR);
    },
    () => declaration.clear()
  );
}

async function brief() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || running === undefined) {
    return;
  }
  const text = await running.sendRequest("workspace/executeCommand", {
    command: "tessr.brief",
    arguments: [
      running.code2ProtocolConverter.asUri(editor.document.uri),
      running.code2ProtocolConverter.asPosition(editor.selection.active),
    ],
  });
  if (typeof text === "string") {
    const document = await vscode.workspace.openTextDocument({ content: text, language: "plaintext" });
    await vscode.window.showTextDocument(document, { preview: true, viewColumn: vscode.ViewColumn.Beside });
  }
}

// -- The Markdown preview (UG-5.2): when the spans are asked, and what is kept ---------------------------------

function stateOf(uri) {
  let state = documents.get(uri);
  if (state === undefined) {
    state = { asked: undefined, inflight: null, waiting: false, kept: null, rendered: null };
    documents.set(uri, state);
  }
  return state;
}

// The editor's tokens of a version have answered: the engine's warm graph holds that version and its
// classification, so the spans are asked now, for that version (ADR-25.2.4).
async function afterTokens(document, token, next) {
  const version = document.version;
  const tokens = await next(document, token);
  if (document.version === version && !token.isCancellationRequested) {
    ask(document);
  }
  return tokens;
}

// Asks the spans of the version the document holds, once per version and one request in flight per document: a
// newer version cancels the request in flight and is asked once it has settled.
function ask(document) {
  if (running === undefined || document.isClosed || vscode.languages.match(SYNCED, document) === 0) {
    return;
  }
  const state = stateOf(document.uri.toString());
  if (state.asked === document.version) {
    return;
  }
  if (state.inflight !== null) {
    state.waiting = true;
    state.inflight.source.cancel();
    return;
  }
  state.asked = document.version;
  send(document, state, document.version, document.getText());
}

// One request for `version`, whose text is `text`, read together with it. An answer is kept under that text only
// when it names that version. An answer ServerCancelled for the version the document still holds (another buffer of
// its clone changed) is asked again; any other cancellation is dropped, and any other failure written to the output
// channel.
function send(document, state, version, text) {
  const source = new vscode.CancellationTokenSource();
  const request = { version, source };
  state.inflight = request;
  const uri = running.code2ProtocolConverter.asUri(document.uri);
  // Whether this request is still the document's own and was not cancelled; either way it is no longer in flight.
  const settled = () => {
    const current = state.inflight === request && !source.token.isCancellationRequested;
    if (state.inflight === request) {
      state.inflight = null;
    }
    source.dispose();
    return current;
  };
  running.sendRequest(PREVIEW_SPANS, { textDocument: { uri } }, source.token).then(
    (answer) => {
      if (settled() && answer && answer.version === version) {
        keep(state, version, text, spansOf(answer.ranges, text, (definition) => linkOf(uri, definition)));
      }
      next(document, state);
    },
    (error) => {
      const code = error && error.code;
      const current = settled();
      if (current && code === LSPErrorCodes.ServerCancelled && document.version === version) {
        send(document, state, version, text);
        return;
      }
      if (current && !CANCELLED.includes(code)) {
        running.outputChannel.appendLine(
          `${PREVIEW_SPANS} failed (${uri}): ${error && error.message ? error.message : String(error)}`
        );
      }
      next(document, state);
    }
  );
}

// A newer version that waited for the request in flight is asked now.
function next(document, state) {
  if (state.waiting && state.inflight === null && documents.get(document.uri.toString()) === state) {
    state.waiting = false;
    ask(document);
  }
}

// Keeps the spans of one text, and makes the preview parse again when they differ from what its last parse of that
// text used, or no parse of it used any.
function keep(state, version, text, spans) {
  state.kept = { version, text, spans };
  const signature = JSON.stringify(spans);
  if (!(state.rendered !== null && state.rendered.text === text && state.rendered.signature === signature)) {
    vscode.commands.executeCommand(REFRESH);
  }
}

// Between an edit and its answer, the kept spans are carried through the edit, as the editor carries its tokens.
function carry(event) {
  const state = documents.get(event.document.uri.toString());
  if (state === undefined || state.kept === null || event.contentChanges.length === 0) {
    return;
  }
  if (state.kept.version === event.document.version - 1) {
    state.kept = {
      version: event.document.version,
      text: event.document.getText(),
      spans: carried(state.kept.spans, event.contentChanges),
    };
  }
}

function forget(document) {
  const uri = document.uri.toString();
  const state = documents.get(uri);
  if (state !== undefined) {
    documents.delete(uri);
    const inflight = state.inflight;
    state.inflight = null;
    if (inflight !== null) {
      inflight.source.cancel();
    }
  }
}

function keptFor(src) {
  for (const state of documents.values()) {
    if (state.kept !== null && state.kept.text === src) {
      return state;
    }
  }
  return undefined;
}

// The plugin's view of the kept answers: the spans of exactly this text, or null.
function spansFor(src) {
  const state = keptFor(src);
  return state === undefined ? null : state.kept.spans;
}

// A parse used these spans for this text; a text with none kept is asked, at that render, for the open document
// that holds it.
function rendered(src, spans) {
  const signature = JSON.stringify(spans);
  const state = keptFor(src);
  if (state !== undefined) {
    state.rendered = { text: src, signature };
    return;
  }
  if (running === undefined) {
    return;
  }
  const document = vscode.workspace.textDocuments.find(
    (candidate) => vscode.languages.match(SYNCED, candidate) > 0 && candidate.getText() === src
  );
  if (document !== undefined) {
    stateOf(document.uri.toString()).rendered = { text: src, signature };
    ask(document);
  }
}

// -- Terminal links (UG-5.2) ------------------------------------------------------------------------------------

// The directory a terminal's line is read in: the one shell integration reports, else the one the
// terminal was created in; undefined with neither, and the server then decides (UG-5.2).
function directoryOf(terminal) {
  const reported = terminal.shellIntegration ? terminal.shellIntegration.cwd : undefined;
  if (reported) {
    return reported;
  }
  const created = terminal.creationOptions ? terminal.creationOptions.cwd : undefined;
  return typeof created === "string" && created !== "" ? vscode.Uri.file(created) : created || undefined;
}

// The server's links of one terminal line, as VS Code's TerminalLinks; `token` cancels the request
// ($/cancelRequest) when VS Code asks for the terminal's next line or closes it. Without a known
// directory the request carries no `cwd`. A request that fails or is cancelled gives the line no link;
// a failure, not a cancellation, is written to the output channel.
async function provideTerminalLinks(context, token) {
  const directory = directoryOf(context.terminal);
  const params = { text: context.line };
  if (directory !== undefined) {
    params.cwd = client.code2ProtocolConverter.asUri(directory);
  }
  let answer;
  try {
    answer = await client.sendRequest(TERMINAL_LINKS, params, token);
  } catch (error) {
    if (!token.isCancellationRequested && !CANCELLED.includes(error && error.code)) {
      client.outputChannel.appendLine(
        `${TERMINAL_LINKS} failed (cwd ${params.cwd === undefined ? "unknown" : params.cwd}): ${
          error && error.message ? error.message : String(error)
        }`
      );
    }
    return [];
  }
  return answer.links.map((link) => ({
    startIndex: link.start,
    length: link.end - link.start,
    tooltip: link.tooltip,
    location: link.location,
  }));
}

// Opens a link's location as go to definition does: the file at the definition's line, in a normal tab. A file already
// open keeps its tab's scroll, where the selection alone can stay out of view, so the line is revealed too: centred
// when it is outside the view, left where it is when it is already shown.
async function handleTerminalLink(link) {
  const location = client.protocol2CodeConverter.asLocation(link.location);
  const editor = await vscode.window.showTextDocument(location.uri, { selection: location.range, preview: false });
  editor.revealRange(location.range, vscode.TextEditorRevealType.InCenterIfOutsideViewport);
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
