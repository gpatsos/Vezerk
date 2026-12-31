<div align="center">

# VEZERK 64

**A talking robot maze shooter for the Commodore 64 with the Magic Voice module**

![VEZERK 64 title screen](docs/screenshots/title.png)

*Break into the robot base. Steal the data. Get out before it blows up.*

**[Download vezerk64_real.d64](https://github.com/gpatsos/Vezerk/raw/main/c64/build/vezerk64_real.d64)**

</div>

---

Version 1.2 (2026). This is the C64 version of [VEZERK](../README.md), the game for the
Commodore 364. The robots talk through the **Magic Voice** module, which has
the same speech chip (Toshiba T6721A) as the 364. Without the module the game
works too: the robots then only show their subtitles.

New in version 1.2:

- it runs at the **same speed on PAL and NTSC** machines (on NTSC it was 20 % too
  fast), and the title shows which one it is;
- the title music has the right pitch on NTSC;
- the game keeps its pace with many robots and the machine gun, too.

The disk of version 1.1 is still in the
[release 1.1](https://github.com/gpatsos/Vezerk/releases/tag/v1.1).

What the C64 version has of its own:

- hardware sprites, with more detailed robots and a more detailed you;
- sound effects made for the SID;
- the title music "Mandalena" in two SID versions;
- the laser can burn **new doors into the outer walls** of a room;
- a **machine gun** with 100 shots (new in 1.1, as on the 364);
- a visible shield, and a gun that pulses red while you have laser shots;
- a fast loader for the 1541 and 1571.

| | |
| :---: | :---: |
| ![The laser opens the outer wall](docs/screenshots/laser.png) | ![You with the shield](docs/screenshots/shield.png) |
| The laser opens a new way into the next room | The shield |
| ![The robots: four kinds](docs/screenshots/robots.png) | ![The map of the base](docs/screenshots/map.png) |
| Four kinds of robots | The map: the walking figure is you |

## Start

1. Get the disk image [`vezerk64_real.d64`](build/vezerk64_real.d64).
2. Plug in the Magic Voice, then type `LOAD"*",8,1` and `RUN`.

> **Version 1.1 was tested on a real C64C (NTSC) with a real Magic Voice.**
> Version 1.2 has the same words and speech driver, but was only tested in VICE
> (PAL and NTSC) and in a 6502 simulator so far. Neither was tested on a real
> PAL C64. Feedback is welcome.
>
> The words are made
> for the real speech chip. VICE's speech chip does not behave like the real
> one: there the speech of this disk sounds wrong. For VICE, build the disk
> with its own words: see [Building](#building).

## Controls

| Key | Action |
| :--- | :--- |
| Joystick (either port) or the cursor keys | walk (two directions: diagonally) |
| Fire or SPACE | shoot ahead |
| Fire + direction | shoot that way, standing still |
| M | the map of the base |
| Cursor keys or joystick on the title screen | the other music version |
| F on the title screen | the font: bold or thin (it stays for the game) |

## The mission

1. Find the **terminal**, in the room farthest from the entrance.
2. Walk into it to steal the data. That starts the **self-destruct**.
3. Get back to the exit at the bottom of room E9 before the countdown ends.
   The time left counts as a bonus. Then the next base waits, with harder
   robots.

Don't touch the walls, they are electrified. And don't stay too long in a room:
the spark comes for you.

| Robot | Points | How it fights |
| :--- | ---: | :--- |
| Drone (purple) | 50 | slow, never shoots |
| Guard (yellow) | 100 | shoots now and then |
| Hunter (orange) | 200 | quicker, shoots often |
| Killer (red) | 500 | fast, shoots almost every time it sees you |

| Power-up | What it does |
| :--- | :--- |
| Gem | 500 points |
| Ray gun | 50 laser shots: the beam destroys every robot in its way and burns holes into walls. Shoot at an outer wall where a door would be, and it opens a new way into the next room |
| Machine gun | 100 quick shots: hold fire. The weapon you took last shoots first |
| Heart | an extra life |
| Map | shows the whole base |
| EMP | freezes all robots in the room for 8 seconds |
| Shield | takes one hit |
| Time capsule | 20 more seconds to escape |

## Building

You need the whole project, not only this folder: the loading picture and
the packer come from the folder above. Levels, texts and tunes are in `data/`. Install [cc65](https://cc65.github.io/), VICE 3.x (`c1541`) and Python 3
with Pillow and py65 (`pip install pillow py65`), then:

```
set CC65=C:\path\to\cc65
set VICE=C:\path\to\GTK3VICE-3.11-win64
build_real.bat
```

It writes `build\vezerk64_real.d64`, the disk for the real module. `build.bat`
writes `build\vezerk64.d64` with the words for VICE 3.11. In VICE (x64sc) switch
on the Magic Voice cartridge (it needs the ROM image of the module, which is not
included here) and type `LOAD"*",8,1` and `RUN` by hand: autostart does not work
with the module.

| File | What is in it |
| :--- | :--- |
| `vezerk64.s` | start, interrupt, input |
| `game.s`, `title.s` | the game and the title screen |
| `sprites.s` | the sprites |
| `sound64.s`, `music64.s` | effects and music on the SID |
| `speech64.s`, `queue.s` | the speech driver and the sentences |
| `logo64.s`, `fast64.s`, `depack64.s` | the loading screen, the fast loader and the unpacker |
| `gen_game.py` | takes over the data of the Plus/4 version, draws the sprites |
| `data/` | levels, texts and tunes, made by the Plus/4 version |
| `words/vice_slow.prg` | the 30 robot words for VICE |
| `words/real_clean.prg` | the 30 robot words for a real Magic Voice |
| `tools/` | the packer, the disk layout, the simulator and the tests |

The fast loader is for the 1541, 1570 and 1571; from other drives the game
loads the normal way. Copy the whole disk, not only the files: the sectors of
the game are laid out for the loader.

### Tests

The tests play the game in a 6502 simulator (`tools/c64sim.py`, on py65). Build
the game with `build.bat` first.

```
python tools\test_mission.py walk build\test 4660
python tools\test_outer.py
python tools\test_gun.py
```

## Credits

- **"Mandalena"** is a traditional Greek song, public domain. The arrangements
  are new.
- The robot voice was spoken by the [Piper](https://github.com/rhasspy/piper)
  text-to-speech engine and then encoded for the T6721A.
- Developed with the help of [Claude Code](https://claude.com/claude-code).

## License

© 2026 Georgios Patsos (George's Channel), [CC BY-NC 4.0](../LICENSE), like the
Plus/4 version.
