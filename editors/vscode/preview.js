"use strict";
// The Markdown preview's half of Tessera (UG-5.2, the Markdown preview): a markdown-it plugin that places the spans
// tessr system lsp classified (`tessr/previewSpans`) in the exact text they were computed for, and parses no address. It
// parses the text as VS Code does (the clean tokens, which render), parses a copy with Private Use Area markers at the
// server's offsets (the marked tokens, which only locate), and per inline token adopts the marked children, the
// markers turned into its own tokens, only when, less those tokens, they equal the clean children exactly; otherwise
// that inline keeps the clean children and shows no colour. So the HTML, less this plugin's elements, is VS Code's
// own, and every failure is a missing colour, never a changed document. It requires nothing of VS Code: the extension
// hands it the kept answers (`store`), and Node runs it as is.

// An open marker is U+E000 then two index characters in U+E100..U+E4FF (2^20 spans), a close marker U+E001.
const OPEN = 0xe000;
const CLOSE = 0xe001;
const INDEX = 0xe100;
const INDICES = 0x400;
const MARKER = /[-]/;
// A range's class, by the server's flags; a range with none is a citation (UGD-5, Tessera's own requests).
const KINDS = ["declaration", "refused", "retired"];

// The span list of one answer, as offsets into `text`: each range `{line, start, end}` (line zero-based, offsets in
// UTF-16 code units of that line, as the server answers) becomes `{start, end, kind, href?}`. Lines end at CR LF,
// LF or CR, as the server and LSP split them. `hrefOf(definition)` is the link an opening citation renders, or
// undefined. A range outside its line, or overlapping the one before, is dropped: a missing colour.
function spansOf(ranges, text, hrefOf) {
  const starts = [0];
  const ends = [];
  const breaks = /\r\n|\r|\n/g;
  for (let found = breaks.exec(text); found; found = breaks.exec(text)) {
    ends.push(found.index);
    starts.push(found.index + found[0].length);
  }
  ends.push(text.length);
  const spans = [];
  for (const range of [...ranges].sort((a, b) => a.line - b.line || a.start - b.start)) {
    if (!(range.line >= 0 && range.line < starts.length && range.start >= 0 && range.start < range.end)) {
      continue;
    }
    const start = starts[range.line] + range.start;
    const end = starts[range.line] + range.end;
    if (end > ends[range.line] || (spans.length && start < spans[spans.length - 1].end)) {
      continue;
    }
    const kind = KINDS.find((name) => range[name]) || "cite";
    const span = { start, end, kind };
    const href = kind === "cite" && range.definition ? hrefOf(range.definition) : undefined;
    if (href !== undefined) {
      span.href = href;
    }
    spans.push(span);
  }
  return spans;
}

// The link an opening citation of the document `uri` renders: the definition's file, relative to the document's
// directory, and `#L<n>`, `n` its line counted from one (the plugin's line anchors). Both are URIs as LSP writes them;
// a definition of another scheme or authority has no link, and the citation renders a span.
function linkOf(uri, definition) {
  const from = new URL(uri);
  const to = new URL(definition.uri);
  if (from.protocol !== to.protocol || from.host !== to.host) {
    return undefined;
  }
  const segments = (url) => decodeURIComponent(url.pathname).replace(/^\/([A-Za-z]):/, (_, drive) => `/${drive.toLowerCase()}:`)
    .split("/");
  const directory = segments(from).slice(0, -1);
  const target = segments(to);
  let shared = 0;
  while (shared < directory.length && shared < target.length - 1 && directory[shared] === target[shared]) {
    shared += 1;
  }
  const relative = [...directory.slice(shared).map(() => ".."), ...target.slice(shared)].join("/");
  return `${relative}#L${definition.range.start.line + 1}`;
}

// The spans carried through one edit of their text, as the editor carries its semantic tokens: a span after a change
// shifts by the change's length, a span the change touches or reaches is dropped. `changes` are VS Code's
// `contentChanges` (`rangeOffset`, `rangeLength`, `text`), each measured in the text before the edit.
function carried(spans, changes) {
  let out = spans;
  for (const change of [...changes].sort((a, b) => b.rangeOffset - a.rangeOffset)) {
    const from = change.rangeOffset;
    const to = from + change.rangeLength;
    const delta = change.text.length - change.rangeLength;
    out = out.flatMap((span) => {
      if (to < span.start) {
        return [{ ...span, start: span.start + delta, end: span.end + delta }];
      }
      return from > span.end ? [span] : [];
    });
  }
  return out;
}

function inject(text, spans) {
  const parts = [];
  let at = 0;
  spans.forEach((span, index) => {
    parts.push(text.slice(at, span.start), String.fromCharCode(OPEN, INDEX + (index >> 10), INDEX + (index & 0x3ff)),
      text.slice(span.start, span.end), String.fromCharCode(CLOSE));
    at = span.end;
  });
  parts.push(text.slice(at));
  return parts.join("");
}

function marked(token) {
  return MARKER.test(token.content) || MARKER.test(token.info) ||
    (token.attrs || []).some(([, value]) => MARKER.test(value)) || (token.children || []).some(marked);
}

// The marked children of one inline as `converted` (markers turned into tessera_open and tessera_close tokens) and
// `projected` (what they must equal among the clean children); null when a marker stands anywhere but in a text
// token, or an open marker and its close fall in different tokens.
function convert(Token, children, spans) {
  const converted = [];
  const projected = [];
  let inLink = 0;
  let open = null;
  for (const child of children) {
    if (child.type === "link_open") {
      inLink += 1;
    } else if (child.type === "link_close") {
      inLink -= 1;
    }
    if (child.type !== "text" || !MARKER.test(child.content)) {
      if (marked(child) || open !== null) {
        return null;
      }
      converted.push(child);
      projected.push(child);
      continue;
    }
    const content = child.content;
    let run = "";
    let clean = "";
    const flush = () => {
      if (run) {
        const text = new Token("text", "", 0);
        text.content = run;
        converted.push(text);
        clean += run;
        run = "";
      }
    };
    for (let i = 0; i < content.length; i++) {
      const code = content.charCodeAt(i);
      if (code === OPEN) {
        const high = content.charCodeAt(i + 1) - INDEX;
        const low = content.charCodeAt(i + 2) - INDEX;
        if (open !== null || !(high >= 0 && high < INDICES && low >= 0 && low < INDICES)) {
          return null;
        }
        flush();
        open = spans[(high << 10) | low];
        if (open === undefined) {
          return null;
        }
        const token = new Token("tessera_open", open.href !== undefined && !inLink ? "a" : "span", 1);
        token.meta = { span: open };
        converted.push(token);
        i += 2;
      } else if (code === CLOSE) {
        if (open === null) {
          return null;
        }
        flush();
        const opened = converted.findLast((token) => token.type === "tessera_open");
        converted.push(new Token("tessera_close", opened.tag, -1));
        open = null;
      } else if (code >= INDEX && code < INDEX + INDICES) {
        return null;
      } else {
        run += content[i];
      }
    }
    if (open !== null) {
      return null;
    }
    flush();
    projected.push({ type: "text", content: clean, joined: true });
  }
  return { converted, projected };
}

function same(projected, clean) {
  if (projected.length !== clean.length) {
    return false;
  }
  return projected.every((a, i) => {
    const b = clean[i];
    if (a.type !== b.type || a.content !== b.content) {
      return false;
    }
    return a.joined || (a.tag === b.tag && a.markup === b.markup && a.info === b.info && a.nesting === b.nesting &&
      JSON.stringify(a.attrs) === JSON.stringify(b.attrs) && JSON.stringify(a.children) === JSON.stringify(b.children));
  });
}

// The tokens of `src` with the kept spans placed where the marked parse agrees with the clean one.
function placed(md, parse, src, env, spans) {
  const clean = parse(src, env);
  if (!spans.length || MARKER.test(src)) {
    return clean;
  }
  const locating = parse(inject(src, spans), { ...env, references: {} });
  if (locating.length !== clean.length ||
      clean.some((token, i) => token.type !== locating[i].type || String(token.map) !== String(locating[i].map))) {
    return clean;
  }
  const Token = md.core.State.prototype.Token;
  clean.forEach((token, i) => {
    if (token.type === "inline" && token.content !== locating[i].content) {
      const got = convert(Token, locating[i].children, spans);
      if (got !== null && same(got.projected, token.children)) {
        token.children = got.converted;
      }
    }
  });
  return clean;
}

// The plugin. `store.spansFor(src)` answers the spans kept for exactly this text, or null when none is kept;
// `store.rendered(src, spans)` hears which spans (null for none) each parse of a text used.
function previewPlugin(store) {
  return (md) => {
    const parse = md.parse.bind(md);
    md.parse = (src, env) => {
      const spans = store.spansFor(src);
      store.rendered(src, spans);
      return spans === null ? parse(src, env) : placed(md, parse, src, env, spans);
    };
    // A line anchor in every heading and every table row's first cell, whatever the spans, so that a definition's
    // link `<path>#L<n>` has its target from the first render: `n` is the line, counted from one.
    md.core.ruler.push("tessera_anchors", (state) => {
      const tokens = state.tokens;
      for (let i = 1; i < tokens.length; i++) {
        const parent = tokens[i - 1];
        if (tokens[i].type !== "inline") {
          continue;
        }
        const row = (parent.type === "th_open" || parent.type === "td_open") && i > 1 && tokens[i - 2].type === "tr_open"
          ? tokens[i - 2] : null;
        const at = parent.type === "heading_open" ? parent.map : row ? row.map : null;
        if (at) {
          const anchor = new state.Token("tessera_anchor", "span", 0);
          anchor.meta = { line: at[0] };
          tokens[i].children.unshift(anchor);
        }
      }
    });
    md.renderer.rules.tessera_anchor = (tokens, idx) => {
      const line = tokens[idx].meta.line;
      return `<span class="code-line tessera-line" data-line="${line}" id="L${line + 1}"></span>`;
    };
    md.renderer.rules.tessera_open = (tokens, idx) => {
      const token = tokens[idx];
      const kind = `tessera-${token.meta.span.kind}`;
      if (token.tag === "a") {
        const href = md.utils.escapeHtml(md.normalizeLink(token.meta.span.href));
        return `<a class="${kind}" href="${href}" data-href="${href}">`;
      }
      return `<span class="${kind}">`;
    };
    md.renderer.rules.tessera_close = (tokens, idx) => `</${tokens[idx].tag}>`;
    return md;
  };
}

module.exports = { previewPlugin, spansOf, linkOf, carried };
