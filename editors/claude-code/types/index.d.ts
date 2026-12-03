/** Where a link opens: the cited file, absolute, and the line of the address's definition. */
export type Link = { file: string; line: number }

/** How the engine classifies an address that opens nothing (UG-5.1, what reads grey or red): refused where `check` refuses it, retired where its retired entry's file or row is gone. */
export type Broken = 'refused' | 'retired'

/**
 * An address the engine placed in a line: its span, in UTF-16 code units of
 * the line's key, and its kind; one that opens carries where.
 */
export type Spot = { start: number; end: number } & ((Link & { kind: 'opens' }) | { kind: Broken })

declare module 'claude-code' {
  interface PluginState {
    'tessera-citation-links': {
      /** Per line, by the text the engine read (its key): the addresses `/v1/text-links` answered, none when it found none. */
      spots: StateFamily<Spot[]>
    }
  }
}
