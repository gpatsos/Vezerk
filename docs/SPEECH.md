# New words for the Toshiba T6721A

How the robot words of VEZERK were made, how the original words are
stored, and how the Commodore 364 sends a word to the speech chip.

The overview of the game is in the [README](../README.md), everything
else about the program is in the [technical notes](TECHNICAL.md).

- [The chip](#the-chip)
- [The vocabulary file](#the-vocabulary-file)
- [The frames](#the-frames)
- [How the original words are compressed](#how-the-original-words-are-compressed)
- [How we made new words](#how-we-made-new-words)
- [Demo disk: the chip sings](#demo-disk-the-chip-sings)
- [How the 364 sends a word to the chip](#how-the-364-sends-a-word-to-the-chip)
- [If something goes wrong](#if-something-goes-wrong)
- [What was tested](#what-was-tested)

## The chip

The T6721A does not play samples. It is an LPC (linear prediction)
synthesizer, a small model of the human voice: a sound source (pulses for
voiced sounds, noise for sounds like "s" and "f") goes through a filter
with up to 10 stages.

Every 20 ms it gets a new **frame**: how loud, which pitch, and the filter
values k1 to k10. Making a word means turning a recording into a stream of
such frames.

The chip was used in the Commodore 364 (V364) and in the Magic Voice
module for the C64.

## The vocabulary file

A vocabulary is a table of pointers followed by the words. The two header
fields and the pointers are **big endian**.

| Offset | Size | Content |
| :--- | :--- | :--- |
| +0 | 2 bytes | 4 + 2 x N: size of the header and the pointers |
| +2 | 2 bytes | offset of the codebook (compressed words only, else 0) |
| +4 | N x 2 bytes | offset of each word from the start of the table |
| then | | the words |

[`words/vocab.prg`](../words) is such a file with 30 words. It loads to
`$6000` and also works from the BASIC of the V364:

```basic
LOAD"VOCAB",8,1
VOC(24576)
SAY 1024
```

Our first word is `SAY 1024`, the second `SAY 1025` and so on. (On a C64
with Magic Voice, own words start at `SAY 256`.)

### One word

```
header byte | zero byte | frames ... | end code | $FF $FF
```

The **header byte**:

| Bits | Meaning |
| :--- | :--- |
| 0-3 | CONDITION2 of the chip; `$A` = 96 bits per frame, 20 ms, 10 filter stages, no repeat |
| 4-5 | bits 2-3 of CONDITION1 |
| 6-7 | `00` = raw frames, anything else = compressed |

Our words use `$0A`: raw. Most original words use `$4A`: the same chip
settings, but compressed.

The **zero byte** must follow the header of a raw word. For compressed
words the ROM driver sends it by itself. Without it only a short hiss is
heard.

## The frames

The fields are packed without gaps, lowest bit first.

| Frame | Fields (bits) | Size |
| :--- | :--- | :--- |
| Voiced | energy 7, pitch 7, k1-k3 10 each, k4-k6 8 each, k7-k10 7 each | 96 bits |
| Unvoiced | energy 7, pitch 7 (= 0), k1-k3 10 each, k4 8 | 52 bits |
| Silence | as voiced, with energy 1 and pitch `$7E` | 96 bits |
| End of speech | energy 0, then a 1 bit | 8 bits |

- **Energy**: linear, 0 to 127. **Use 126 at most:** in our tests a real chip
  (Magic Voice on a C64C) stopped in the middle of words that contained 127.
  The emulators do not show this. The original words use 126 often and 127
  almost never.
- **Pitch**: the length of one period in samples at 8 kHz. 40 is 200 Hz;
  the robots speak with a constant 90, about 89 Hz.
- **k1-k10**: signed fractions, two's complement divided by 2^(bits - 1).
  For vowels k1 is about -0.9.

A voiced frame takes 12 bytes, so one second of speech needs about
600 bytes.

**Example:** the first word in `vocab.prg` starts with `0A 00 01 3F`.
`0A` is the header and `00` the zero byte. `01 3F` starts a silent frame:
read as `$3F01`, the lowest 7 bits are the energy 1 and the next 7 bits
are the pitch `$7E`.

## How the original words are compressed

This was read from the unpacker in the Magic Voice ROM (251476, routine
at `$A21E`). About 11 KB in the ROM become about 96 KB of data for the
chip, roughly 8:1. Most of that comes from a **codebook** of ready-made
sounds; **Huffman codes** shorten what is left.

For each frame the ROM stores only what changed:

1. **Command code**: flags that say which of the next items follow.
2. **Pitch change**: a step up or down from the last pitch.
3. **Energy change**: a step up or down in a volume table.
4. **Sound number**: a codebook entry that replaces all filter values. If
   the sound stays the same, nothing is stored.

Each item is a Huffman code: common values have short bit patterns, rare
values long ones.

| Built-in codebook | Address | Entries | Bytes each |
| :--- | :--- | :--- | :--- |
| Voiced sounds (k1-k10) | `$A585` | 199 | 11 |
| Unvoiced sounds (k1-k4) | `$AE12` | 16 | 5 |

The 6502 unpacks all this and rebuilds the full frames. The T6721A only
ever gets raw frames. A vocabulary can also bring its own codebook for
voiced sounds: that is the second field in its header.

In the game our words are not compressed. That costs memory, but
every frame keeps its own filter values.

### Example: the start of "zero"

Word 0 of the Magic Voice ROM is "zero". It begins with these bytes:

```
4A D1 FE D7 C1 66 10 7D B2 ...
```

`4A` is the header. The rest is one long row of bits, lowest bit of each
byte first: `D1` is read as `10001011`, `FE` as `01111111`. Cut into
Huffman codes, the first six frames look like this:

| Frame | Bits in the ROM | Meaning | Size |
| :--- | :--- | :--- | :--- |
| 1 | `10001` `0110111` `11111110` `101` | new sound, pitch down, energy up: sound 70, -21, +3 | 23 bits |
| 2 | `110000` `0110110` `0` `1100` | new sound, pitch up, energy up: sound 85, +1, +4 | 18 bits |
| 3 | `00` | nothing changes | 2 bits |
| 4 | `0100` `0101111` | new sound: sound 102 | 11 bits |
| 5 | `10010` `0` | energy up: +1 | 6 bits |
| 6 | `110111` `0` `0` | pitch down, energy down: -1, -1 | 8 bits |

The first code of each frame is the command code. It says which codes
follow, always in the order sound, pitch, energy.

The 6502 starts with pitch 64 and energy step 0, applies the changes and
looks the rest up. This is what it sends to the chip:

| Frame | Pitch | Energy step | Energy | k1-k10 | Size |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 64 - 21 = 43 | 0 + 3 = 3 | 3 | sound 70 | 96 bits |
| 2 | 43 + 1 = 44 | 3 + 4 = 7 | 8 | sound 85 | 96 bits |
| 3 | 44 | 7 | 8 | sound 85 | 96 bits |
| 4 | 44 | 7 | 8 | sound 102 | 96 bits |
| 5 | 44 | 7 + 1 = 8 | 10 | sound 102 | 96 bits |
| 6 | 44 - 1 = 43 | 8 - 1 = 7 | 8 | sound 102 | 96 bits |

So 68 bits become 576. The two ideas are easy to see here:

- **Codebook:** "sound 102" takes 7 bits instead of the 82 bits of
  k1 to k10, and frames 5 and 6 use it again for free.
- **Huffman:** the smallest pitch step (1) is by far the most common, so
  its code is a single bit. The rare step of 21 takes 8 bits.

The whole word takes 53 bytes in the ROM. As raw frames, the way our own
words are stored, it would take about 350.

## How we made new words

1. **Source**: each word was spoken by the text-to-speech engine
   [Piper](https://github.com/rhasspy/piper) with a male voice, a little
   slower than normal. Low voices were understood much better.
2. **Prepare**: convert to 8 kHz mono, cut the silence at both ends.
3. **Analyse**: for every 20 ms, autocorrelation and the Levinson
   recursion give k1 to k10.
4. **Pitch**: the YIN method finds the period and decides whether the
   frame is voiced or unvoiced.
5. **Robot voice**: every voiced frame gets the same pitch.
6. **Match the chip**: energy and filter values are fitted to what YAPE
   really plays, and the level to that of the original words.
7. **Pack**: header `$0A`, zero byte, frames, end code, `$FF $FF`.

Two details that cost us time:

- **The header.** Raw frames behind the usual `$4A` are read as command
  codes and codebook numbers and give nonsense.
- **The end must be on a byte boundary.** The 364 sends whole bytes, but
  an unvoiced frame has 52 bits, which is 6.5 bytes. After an odd number
  of them the end code sits in the middle of a byte, and YAPE plays up to
  0.7 seconds of garbage. The encoder then adds one more unvoiced frame,
  too quiet to hear.

## Demo disk: the chip sings

The disk **Commodore 364 Voice Demos** uses the same frames for music:
**[download 364voicedemos.d64](https://github.com/gpatsos/Vezerk/raw/main/demo/364voicedemos.d64)**. Attach
it in YAPE 1.4.1 or newer in V364 mode, or type `LOAD"VOICE DEMOS",8` and `RUN`.

There is also a version for the **C64 with a real Magic Voice**:
**[download 64voicedemos.d64](https://github.com/gpatsos/Vezerk/raw/main/demo/64voicedemos.d64)**, type
`LOAD"*",8,1` and `RUN`. The speech chip gets the same data, the band is the
SID. In VICE the singing sounds wrong.

| Key | What you hear | How it is made |
| :---: | :--- | :--- |
| 1, 2 | "Kalin Esperan" (Christmas) and "Archiminia" (New Year), two Greek carols, in a child's voice | artificial vowels and consonants |
| 3 | "Daisy Bell" as a robot, in memory of the computer that sang it at Bell Labs in 1961 | artificial vowels and consonants |
| 4 | "Daisy Bell" with a human voice | Piper speech, fitted to the melody |
| 5, 6 | a scale, instruments and drums | artificial sounds |
| 7 | play the instruments yourself | made while you press the key |

- **Notes:** the pitch field of a frame sets the note. The period is a
  whole number of samples at 8 kHz, so not every note is exactly in tune.
  Each song is in the key that fits best.
- **Sounds:** k1 to k10 make the vowel or the instrument, the energy field
  makes a note ring, fade or stop. Drums and hissing consonants are
  unvoiced frames.
- **Human voice:** the spoken lines were analysed as described above. Then
  the vowels were held for the length of the notes, and the pitch was
  replaced by the melody, with slides and vibrato.
- **Band:** the TED or a SID card (at `$FD40`) plays along. `T` switches
  between off, TED and SID (on the C64: off and SID), `+` and `-` change the volume.
- **PAL and NTSC:** the disk finds out which one it runs on, shows it in the
  title and tunes the band to it. The speech chip sets the tempo.

The 364 disk was only tested in YAPE and a simulator, the C64 disk in a
simulator and, for picture and start, in VICE. **Neither has been played on
a real speech chip yet.**

## How the 364 sends a word to the chip

This is how [`speech.s`](../speech.s) does it. The start of a word follows
the V364 ROM (`$80F6`).

```mermaid
flowchart TD
    A["9 command nibbles to $FD20"] --> B["First data byte to $FD22, without waiting"]
    B --> C["START, then $FD21 = 3 (interrupts on)"]
    C --> D(["The chip speaks"])
    D -->|interrupt| E{"Data request? $FD21 bit 7"}
    E -->|yes| F["Send up to 16 bytes to $FD22"]
    F --> D
    E -->|no| G{"End of speech? $FD21 bit 6 low"}
    G -->|no| D
    G -->|yes| H["Word done, interrupts off"]
```

### The registers

The chip sits behind the MOS 8706:

| Address | | Meaning |
| :--- | :--- | :--- |
| `$FD20` | write | bits 0-3 = command nibble, bit 7 = strobe |
| `$FD21` | read | bit 7 = data request, bit 6 = end of speech (low = done), bits 0-1 = interrupt flags |
| `$FD21` | write | 3 = interrupts on, 0 = off |
| `$FD22` | write | a data byte, low nibble first |

Every command nibble is written twice, first without and then with the
strobe:

```asm
sp_cmd: and #$0F
        sta $FD20
        ora #$80
        sta $FD20
        rts
```

### Starting a word

1. Read the header byte. It is not sent as data.
2. Wait until the chip is idle (`$FD21` bit 6 high), at most about 2 ms.
3. Send these nine nibbles:

   | Nibbles | Command | Meaning |
   | :--- | :--- | :--- |
   | `$2` | STOP | end any speech still running |
   | `$A` | APDN | sent as the ROM does |
   | `$4` | AAGN | sent as the ROM does |
   | `$5` `$4` | SPLD | speed 4 |
   | `$6` x | CNDT1 | x = header bits 4-5, moved to bits 2-3 |
   | `$7` x | CNDT2 | x = header bits 0-3 |

4. Send the first data byte (the zero byte) **without waiting for a data
   request**. A driver that waits here never hears from the chip.
5. Send START (`$1`).
6. Write 3 to `$FD21`: interrupts on.

### Feeding the data

At each interrupt from the chip the driver reads `$FD21`:

- **Bit 7 set:** the chip wants data. Send bytes for as long as the bit
  stays set, at most 16 at a time. Behind the end of the word send `$FF`.
- **Bit 7 clear and bit 6 low:** the word is done. Write 0 to `$FD21`;
  the next word can start.

The chip stops at the end code and does not ask for the last bytes
`$FF $FF`. The driver therefore accepts a word as complete up to 8 bytes
before its end.

The word queue, the watchdog and the check for a missing chip are
described in the [technical notes](TECHNICAL.md#speech-driver-speechs).

## If something goes wrong

| What you hear | Likely cause |
| :--- | :--- |
| Nonsense | raw frames behind a `$4A` header; use `$0A` |
| A short hiss, then nothing | the zero byte behind the header is missing |
| A word breaks off on a real chip | a frame with energy 127; use 126 at most |
| Garbage after the word | the end code is not on a byte boundary |
| Nothing | the driver waits before the first byte, or the speech chip is switched off in YAPE |

## What was tested

- The format was checked against the Magic Voice ROM: its original driver
  ran in a 6502 emulator, and all 235 built-in words decode cleanly to
  their end code.
- The first words (up to version 1.1 of the 364 game) were tested in
  [YAPE](http://yape.plus4.net/) 1.2.1 in V364 mode. A speech recognizer
  understood 18 of the 30 robot words.
- Since version 1.2 `vocab.prg` has the words of the C64 version
  (`c64/words/real_clean.prg`, put in order by `words/from_real.py`). They were
  made for the **real T6721A** and played on a real Magic Voice in a C64C.
  YAPE 1.4.1 and newer play them right too; YAPE 1.2.1 does not.
- They have not been played on a real V364 yet. If you have one, we would love
  to hear how they sound there.
