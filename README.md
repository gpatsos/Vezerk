<div align="center">

# VEZERK

**A talking robot maze shooter for the Commodore 364**

Version 1.2 (2026)

![VEZERK title screen](docs/screenshots/title.png)

*Break into the robot base. Steal the data. Get out before it blows up.*

| Version | Download | |
| :--- | :--- | :--- |
| **Commodore 364 / Plus/4** | [vezerk.d64](https://github.com/gpatsos/Vezerk/raw/main/build/vezerk.d64) | this page |
| **Commodore 64 + Magic Voice** | [vezerk64_real.d64](https://github.com/gpatsos/Vezerk/raw/main/c64/build/vezerk64_real.d64) | [the C64 page](c64/README.md) |

</div>

---

The **Commodore 364** was the Plus/4's big brother, shown in 1984 and
never sold: the same machine with a built-in speech chip, the Toshiba
**T6721A** (also found in the Magic Voice module for the C64). Only
prototypes exist.

VEZERK is a new game for it. The robots talk to you, with **new words**
that were never in the chip's built-in vocabulary. We made them with our
own speech encoder, turned into chip data byte by byte. The
finished words are in [`words/`](words).

As far as we know, this may be the first time since 1984 that new words
have been made for this speech chip (December 2026), and VEZERK the
first game made for the Commodore 364.

There is now also a **[version for the Commodore 64](c64/README.md)** with the
Magic Voice module. Its version 1.1 was tested on a real C64C (NTSC) with a real
Magic Voice; version 1.2 not yet on real hardware: feedback is welcome.

## New in version 1.2

Both versions, Commodore 364 and C64:

- **Right on PAL and NTSC:** the game finds out which kind of machine it runs
  on, and the title screen shows it ("PAL" or "NTSC" at the right).
- **The same speed on both:** on NTSC machines the game ran 20 % too fast.
  Game, music and effects now keep the same pace everywhere.

Commodore 364 / Plus/4:

- The picture is no longer moved down on NTSC machines.
- **New robot words,** made for the real speech chip, the same as on the C64.
  In an emulator they need YAPE 1.4.1 or newer; older ones play them wrong.

C64: the title music has the right pitch on NTSC, and the game keeps its pace
with many robots and the machine gun, too.

The disks of version 1.1 are still there:
[release 1.1](https://github.com/gpatsos/Vezerk/releases/tag/v1.1).

## New in version 1.1

- **New graphics in the rooms:** bigger robots, spark and player in
  multicolour that glide over the screen instead of jumping from character
  to character. No colour clash with the walls, no flicker.
- **Machine gun:** a new weapon with 100 shots. Hold fire.
- **New ways out:** the laser also burns doors into the outer walls of a
  room. Shoot at the place where a door would be.
- The shield is a ring around you, and you see the gun in your hand while
  you have laser shots.
- A robot only gets you when it really touches you, to the pixel.
- You hear your footsteps.

## Features

- **Robots that talk:** "INTRUDER ALERT", "HUMANOID DETECTED", "THE
  INTRUDER MUST NOT ESCAPE", "CHICKEN, FIGHT LIKE A ROBOT"... Sentences are
  put together at random from 30 words and shown as subtitles, word by
  word, while they are spoken.
- **A whole base to explore:** 10 x 10 rooms with electrified walls. Find
  the terminal, steal the data and run back to the exit before the
  self-destruct countdown runs out.
- **4 kinds of robots,** from the slow drone that never shoots to the
  killer that aims fast and almost never rests.
- **8 power-ups:** gems, a laser that burns holes into walls, a machine
  gun, extra lives, a map of the base, an EMP, a shield and time capsules.
- **Title music:** the Greek traditional song "Mandalena", in a
  Vangelis-style synth version and a traditional zeibekiko version, with
  the robot cutting in now and then. With a SID card (at `$FD40`) both
  also play on the SID in their own three-voice arrangements, the
  traditional one with an emulated bouzouki.
- **Every room is generated,** but always the same when you come back.
  The robots you left alive are still waiting.
- Runs on a plain Plus/4 or a C16 with 64 KB RAM too: without the speech chip, the robots
  only show their subtitles. The title screen tells you once, for a few
  seconds: "SPEECH CHIP: ON" or "NO SPEECH CHIP - SUBTITLES ONLY".

## Screenshots

| | |
| :---: | :---: |
| ![The mission briefing](docs/screenshots/briefing.png) | ![The robots: four kinds](docs/screenshots/robots.png) |
| The mission briefing | Four kinds of robots, each with its own colour |
| ![The machine gun](docs/screenshots/gun.png) | ![The laser burns a hole into the wall](docs/screenshots/laser.png) |
| The machine gun: 100 shots | The laser burns through walls |
| ![EMP: the robots are frozen](docs/screenshots/emp.png) | ![Shield](docs/screenshots/shield.png) |
| EMP: the robots stand still | The shield takes one hit |
| ![The map of the base](docs/screenshots/map.png) | ![The countdown is running](docs/screenshots/countdown.png) |
| The map of the base, here with the map power-up | The countdown is running |

## How to play

1. Get the disk image `vezerk.d64` from the
   [latest release](https://github.com/gpatsos/Vezerk/releases/latest)
   (or [`build/vezerk.d64`](build/vezerk.d64) here).
2. Start [YAPE](http://yape.plus4.net/) 1.4.1 or newer and switch it to the
   **V364** machine (that one has the speech chip).
3. Attach the disk. It starts on its own.

Without the speech chip the robots are silent (the subtitles still
show).

Version 1.2 was tested in VICE (PAL and NTSC) and in a 6502 simulator, version
1.1 also in YAPE, version 1.0 also on a real Plus/4. We recommend YAPE: it is the emulator with the V364 speech chip. With its SID card switched
on (at `$FD40`) you also hear the SID versions of the title music.

### Controls

| Key | Action |
| :--- | :--- |
| Joystick in port 1 or the cursor keys | walk (two directions: diagonally) |
| Fire or SPACE | shoot ahead |
| Fire + direction | shoot that way, standing still |
| M | the map of the base |
| Cursor keys or joystick on the title screen | switch the music version (with a SID card also the SID versions); right / down the next, left / up the one before |
| F on the title screen | switch the font: bold or thin (it stays for the game) |

### The mission

1. Find the **terminal**. It is in the room farthest from the entrance.
2. Walk into it to steal the data. That starts the **self-destruct**.
   Every room fills up with robots again.
3. Get back to the exit at the bottom of room E9 before the countdown
   ends. The time left counts as a bonus. Then the next base waits, with
   harder robots.

Don't touch the walls, they are electrified. And don't stay too long in a
room: the spark comes for you.

### The robots

| | Kind | Points | How it fights |
| :---: | :--- | ---: | :--- |
| purple | Drone | 50 | slow, never shoots |
| yellow | Guard | 100 | shoots now and then |
| orange | Hunter | 200 | quicker, shoots often |
| red | Killer | 500 | fast, shoots almost every time it sees you |

The deeper you get, the more hunters and killers there are.

### Power-ups

| Power-up | What it does |
| :--- | :--- |
| Gem | 500 points |
| Ray gun | 50 laser shots: the beam destroys every robot in its way and burns a hole into the next wall, in an outer wall a new door |
| Machine gun | 100 quick shots: hold fire. The weapon you took last is used first |
| Heart | an extra life |
| Map | shows the whole base, with all rooms, doors and power-ups |
| EMP | freezes all robots in the room for 8 seconds; their shots vanish |
| Shield | takes one hit, whatever it is; a robot that runs into it is destroyed |
| Time capsule | 20 more seconds to escape (kept for later if taken before the alarm) |

## Building

Everything needed is in this folder. You only have to install (Windows):

- [cc65](https://cc65.github.io/) (assembler and linker);
- [VICE](https://vice-emu.sourceforge.io/) 3.x (`c1541` and `petcat` make
  the disk; the colour palette is read from its `PLUS4` folder);
- Python 3 with Pillow and py65: `pip install pillow py65`.

Tell `build.bat` where cc65 and VICE are, if they are not in `c:\cc65`
and `D:\Emulatoren\GTK3VICE-3.6.1-win64`:

```
set CC65=C:\path\to\cc65
set VICE=C:\path\to\GTK3VICE-3.6.1-win64
build.bat
```

It generates the graphics, music and word tables (`gen_vezerk.py`),
assembles the game (`vezerk.s` with the figures `figures.s`, the speech driver `speech.s` and the SID player `sid.s`), packs
it and writes `build/vezerk.d64`.

`build.bat test` makes `build/vezerk_test.d64`: there the keys 1 to 8 give you
the power-ups.

| Folder | What is in it |
| :--- | :--- |
| `words/` | the 30 robot words, already encoded for the T6721A (`vocab.prg`) |
| `tools/common/` | the loading screen and the packer (shared Plus/4 tools) |
| `tools/` | the simulator and the tests |
| `docs/` | technical notes and screenshots |
| `c64/` | the C64 version (its own [`build.bat`](c64/README.md#building)) |

### Tests

The game runs in a 6502 simulator (`tools/vzsim.py`, on py65) with the
raster interrupt, keyboard, joystick and speech chip modelled. The tests
play it: they walk whole missions, check every room for a way out, listen
to every note of the music, and try out each robot and power-up.

```
python tools/test_mission.py
python tools/test_powerups.py
```

All tests are listed in the [technical notes](docs/TECHNICAL.md).

## How it works

The [technical notes](docs/TECHNICAL.md) describe everything in detail:
the speech driver, the room generator, the music player, the memory map,
the robot kinds and all the tests.

[New words for the T6721A](docs/SPEECH.md) explains how the robot words
were made and how the 364 sends them to the speech chip.

## Credits

- **"Mandalena"** (Άιντε, Μανταλιώ και Μανταλένα) is a traditional Greek
  song, public domain. Both arrangements are new.
- The robot voice was spoken by the [Piper](https://github.com/rhasspy/piper)
  text-to-speech engine and then encoded for the T6721A.
- Built with [cc65](https://cc65.github.io/), tested in
  [YAPE](http://yape.plus4.net/) and with [py65](https://github.com/mnaberez/py65).
- Developed with the help of [Claude Code](https://claude.com/claude-code)
  (Claude Opus 5.5).

## Download: Voice Demos for the 364 and the C64

The same speech chip can also **sing and play music**. This demo disk, one
for each machine, shows it: the Greek carols "Kalin Esperan" (Christmas) and "Archiminia"
(New Year) in a child's voice, "Daisy Bell" as a robot and with a human
voice, a set of instruments, and a keyboard to play them yourself.

New on the 364 disk (December 31, 2026): the New Year carol, sounds made for
the real speech chip, a band on the TED or on a SID card (key T), and it
runs right on PAL and NTSC machines.

The C64 disk is for a **real Magic Voice module**. It has the same songs and
sounds, with the SID as the band (key T turns it on and off), for PAL and NTSC.
In VICE the singing sounds wrong. Without the module only the band plays.

| Machine | Disk | Start |
| :--- | :--- | :--- |
| Commodore 364 | **[364voicedemos.d64](https://github.com/gpatsos/Vezerk/raw/main/demo/364voicedemos.d64)** | `LOAD"VOICE DEMOS",8` and `RUN`, or attach it in YAPE 1.4.1 or newer (V364 machine) |
| Commodore 64 + Magic Voice | **[64voicedemos.d64](https://github.com/gpatsos/Vezerk/raw/main/demo/64voicedemos.d64)** | `LOAD"*",8,1` and `RUN` |

**Neither disk has been tested on real hardware yet.** If you try one, please
tell us how it sounds!

How the sounds are made is explained in
[New words for the T6721A](docs/SPEECH.md#demo-disk-the-chip-sings).

## License

© 2026 Georgios Patsos (George's Channel).

[CC BY-NC 4.0](LICENSE): you may play, share and change it, as long as you
name the author and do not use it commercially. The song "Mandalena"
itself is traditional and public domain.
