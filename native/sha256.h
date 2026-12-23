/* SHA-256 (FIPS 180-4), and HMAC-SHA-256 (RFC 2104) under a key of 32 bytes. */

#ifndef TESSR_SHA256_H
#define TESSR_SHA256_H

#include "text.h"

enum { DIGEST = 32, BLOCK = 64 };

static u32 rotated(u32 word, u32 by) { return word >> by | word << (32 - by); }

static void block_add(u32 state[8], const u8 *block) {
    static const u32 round_constants[64] = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    u32 words[64], was[8];
    for (u32 i = 0; i < 16; i++)
        words[i] = (u32)block[4 * i] << 24 | (u32)block[4 * i + 1] << 16 | (u32)block[4 * i + 2] << 8 | block[4 * i + 3];
    for (u32 i = 16; i < 64; i++) {
        u32 early = words[i - 15], late = words[i - 2];
        words[i] = words[i - 16] + words[i - 7] + (rotated(early, 7) ^ rotated(early, 18) ^ early >> 3) +
                   (rotated(late, 17) ^ rotated(late, 19) ^ late >> 10);
    }
    for (u32 i = 0; i < 8; i++) was[i] = state[i];
    for (u32 i = 0; i < 64; i++) {
        u32 a = was[0], e = was[4];
        u32 first = was[7] + (rotated(e, 6) ^ rotated(e, 11) ^ rotated(e, 25)) + ((e & was[5]) ^ (~e & was[6])) +
                    round_constants[i] + words[i];
        u32 second = (rotated(a, 2) ^ rotated(a, 13) ^ rotated(a, 22)) + ((a & was[1]) ^ (a & was[2]) ^ (was[1] & was[2]));
        for (u32 j = 7; j > 0; j--) was[j] = was[j - 1];
        was[4] += first;
        was[0] = first + second;
    }
    for (u32 i = 0; i < 8; i++) state[i] += was[i];
}

/* The digest of `first`, one block, then `message`. */
static void digest(const u8 first[BLOCK], struct text message, u8 out[DIGEST]) {
    u32 state[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    u8 last[2 * BLOCK] = {0};
    block_add(state, first);
    usize whole = message.size / BLOCK * BLOCK, left = message.size - whole;
    for (usize i = 0; i < whole; i += BLOCK) block_add(state, message.at + i);
    for (usize i = 0; i < left; i++) last[i] = message.at[whole + i];
    last[left] = 0x80;
    usize size = left < BLOCK - 8 ? BLOCK : 2 * BLOCK;
    u64 bits = ((u64)message.size + BLOCK) * 8;
    for (u32 i = 0; i < 8; i++) last[size - 1 - i] = (u8)(bits >> (8 * i) & 0xff);
    for (usize i = 0; i < size; i += BLOCK) block_add(state, last + i);
    for (u32 i = 0; i < DIGEST; i++) out[i] = (u8)(state[i / 4] >> (24 - 8 * (i % 4)) & 0xff);
}

/* The proof of `key` for `message`, as the headers write it. */
static void proof_write(const u8 key[DIGEST], struct text message, u8 proof[PROOF]) {
    u8 inner[BLOCK], outer[BLOCK], found[DIGEST];
    for (u32 i = 0; i < BLOCK; i++) {
        u8 letter = i < DIGEST ? key[i] : 0;
        inner[i] = letter ^ 0x36;
        outer[i] = letter ^ 0x5c;
    }
    digest(inner, message, found);
    digest(outer, (struct text){found, DIGEST}, found);
    hex_write(found, DIGEST, proof);
}

#endif
