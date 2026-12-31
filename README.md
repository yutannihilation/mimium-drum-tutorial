# Designing drum sounds with mimium

A step-by-step tutorial on building a drum synthesizer from nothing. You start with a click, turn it into a kick, a snare, a clap and hi-hats, then see how the same handful of ideas produce the sounds of the Roland TR-808, TR-909 and TR-606, and a modern FM kit in the spirit of Elektron's machines. The last two chapters before the cheat sheet turn to rhythm: a breakbeat with ghost notes, and the chopped, half-random drums of jungle.

It is written in [mimium](https://mimium.org/en/), a small language where a sound is a function that returns one number per sample. Most of the tutorial is about sound design, and for eight chapters it uses only as much sequencing as you need to hear a beat. Chapters 9 and 10 are about the sequencing.

You should be comfortable reading code. You do not need to know signal processing or mimium; each idea is explained when it first appears.

## What you need

- mimium 4.2.0 or later (`mimium-cli --version`). The examples are tested on 4.2.0 with both the WASM and the VM backend. Installation is covered in the [mimium documentation](https://mimium.org/en/docs/getting_started/install/).
- Headphones or speakers that reach below 60 Hz. Laptop speakers cannot reproduce a kick drum's body, and you will not hear what half of this tutorial is describing.

## How to listen

Play any numbered file in `examples/`:

```bash
mimium-cli examples/04_kick.mmm
```

A small window titled "mimium guitools" opens, and the sound plays for as long as that window is open. Close the window to stop. While it plays, edit the file and save: mimium recompiles and swaps the new sound in without stopping the audio, so you can turn a number and hear the result within a second. That loop of changing one value and listening is how you learn this.

To render a file to numbers instead of sound, for plotting or measuring:

```bash
mimium-cli examples/04_kick.mmm --output kick.csv --times 96000
```

`--times` is the number of samples, so 96000 is two seconds at 48 kHz.

## Chapters

| | Chapter | What you build |
|---|---|---|
| 1 | [Time, triggers and envelopes](docs/01-time-and-envelopes.md) | A clock, a pattern, and the first drum |
| 2 | [The kick](docs/02-kick.md) | Pitch sweep, body, click, saturation |
| 3 | [Snare and clap](docs/03-snare-and-clap.md) | Tone plus noise, filters, a burst envelope |
| 4 | [Hi-hats](docs/04-hats.md) | Metallic noise from six square waves, open and closed, choking |
| 5 | [The TR-808](docs/05-tr808.md) | Ringing resonators and the full 808 voice list |
| 6 | [The TR-909](docs/06-tr909.md) | Swept oscillators, two-band noise, 6-bit hats |
| 7 | [The TR-606](docs/07-tr606.md) | The small, dry kit |
| 8 | [A modern digital kit](docs/08-modern.md) | FM voices, track effects, parameter locks, a master bus |
| 9 | [A breakbeat and its ghost notes](docs/09-breakbeat.md) | Velocity that changes the tone, hits between the steps, a four-bar break that plays like a record |
| 10 | [Jungle](docs/10-jungle.md) | Chopping, rolls, pitch, repeatable chance, stutter and reverse, sub bass |
| 11 | [Cheat sheet](docs/11-cheat-sheet.md) | Starting values, and how to design your own machine |

Chapters 1 to 4 build on each other. After that, read the machines in any order. Chapters 9 and 10 belong together and borrow two tools from chapter 8.

## How the examples are organised

Everything lives flat in `examples/`, because mimium finds your own modules next to the file that uses them.

- **Numbered files** (`01_tick.mmm` to `19_jungle.mmm`) are the ones you run. Several of them play a sound in stages, one bar per stage, so you can hear what each step adds.
- **Module files** hold the finished pieces:
    - `drumlib.mmm`: the toolkit (clock, envelopes, oscillators, resonator, filters)
    - `basickit.mmm`: the voices from chapters 2 to 4
    - `tr808.mmm`, `tr909.mmm`, `tr606.mmm`, `modern.mmm`: one module per machine
    - `breakkit.mmm`: the breakbeat of chapter 9, its kit and its patterns
    - `jungle.mmm`: the chance and glitch tools of chapter 10

Every code block in the chapters is copied from one of these files, so what you read is what runs.

The plots in `docs/img/` are drawn from the examples' rendered output by `tools/figures.py`. The two exceptions are the oscillator-bank chart in chapter 7, which is read from the code, and the signal-flow diagrams, which the script draws by hand. After changing an example, regenerate them with `uv run tools/figures.py` (this needs [uv](https://docs.astral.sh/uv/), which fetches numpy and matplotlib for the script).

## Three ideas the whole tutorial rests on

1. **A hit is a pulse.** The sequencer produces a signal that is zero almost all the time and, for a single sample, jumps to the velocity of the note. Every voice takes that one signal as its first argument.
2. **A drum is a function of the time since it was hit.** A voice measures how long ago its pulse arrived and computes everything from that: how loud it is, how high its pitch is, how bright it is.
3. **A voice is a function whose arguments are its knobs.** `bd808(x, tone, time)` has the same controls as the front panel it imitates.

![Boxes in a row joined by arrows: pattern, hit pulse x, unpack x into trig vel and t, sources, envelopes made from t, sound](docs/img/01-flow-voice.png)

*The path every voice follows.*

## mimium pitfalls worth knowing

Each of these was reproduced on mimium 4.2.0.

- **`self` is the function's own previous return value**, nothing else. If you need to remember something that is not what the function returns, put it in a small helper function whose return value is exactly that thing.
- **Do not name a parameter `div`.** The program compiles and then fails at run time. `mod` and `stage` are keywords and fail at compile time, as a parameter or as a `let`. Pick other names.
- **Put braces around an `if` branch that starts with a parenthesis.** `if (a) (b - 1) / c else d` is read as calling `(a)` with the argument `(b - 1)`. Write `if (a) { (b - 1) / c } else { d }`.
- **Annotate arguments whose type cannot be worked out from arithmetic.** A function like `fn latch(x, trig){ if (trig) x else self }` crashes the compiler if nothing in the program calls it. `x:float` fixes it.
- **Do not ask `delay` for zero samples.** `delay(size, x, 0)` returns the oldest sample in its memory, `size` samples old, not the current one. Keep the time at 1 or more.
- **The library's `bandpass` gets louder as `q` rises.** Its gain at the centre frequency is `q`, so a sharp filter needs turning down.
- **Do not pass `--no-gui` when you want to listen.** Playback lasts as long as the mimium window is open, so without the window the command starts the audio and returns at once.
- **Keep your module files in the same folder** as the file that uses them, and do not give one the name of a standard library module such as `osc.mmm`. The standard library wins.

## How faithful are the classic machines?

They are recipes, not circuit simulations. Each one follows the structure that published analyses describe (which parts make the sound, at which frequencies, shaped by which envelopes), and leaves out component-level behaviour. A number that comes from a source is cited where it appears in the chapter. Every other number in the code (decay times, filter settings, levels) was chosen for this tutorial. The 909's hi-hats and cymbals are 6-bit samples on the real machine, so that part can only be an impression. The breakbeat in chapters 9 and 10 is synthesized too. It has the outline of the Amen break as described in prose, and it is not a transcription or a sample of it.

All measurements quoted in the chapters were taken from rendered output, and so are the plots of sound. The signal-flow diagrams are drawn by hand to match the code.

## Sources

- mimium documentation: <https://mimium.org/en/docs/>
- K. J. Werner, J. S. Abel, J. O. Smith III, "A Physically-Informed, Circuit-Bendable, Digital Model of the Roland TR-808 Bass Drum Circuit", DAFx-14, 2014. <https://dafx14.fau.de/papers/dafx14_kurt_james_werner_a_physically_informed,_ci.pdf>
- K. J. Werner, J. S. Abel, J. O. Smith, "The TR-808 Cymbal: a Physically-Informed, Circuit-Bendable, Digital Model", ICMC-SMC 2014. <https://speech.di.uoa.gr/ICMC-SMC-2014/images/VOL_2/1453.pdf>
- Gordon Reid, "Synth Secrets", Sound On Sound: [Practical Bass Drum Synthesis](https://www.soundonsound.com/techniques/practical-bass-drum-synthesis), [Synthesizing Drums: The Snare Drum](https://www.soundonsound.com/techniques/synthesizing-drums-snare-drum), [Practical Snare Drum Synthesis](https://www.soundonsound.com/techniques/practical-snare-drum-synthesis), [Practical Cymbal Synthesis](https://www.soundonsound.com/techniques/practical-cymbal-synthesis)
- 0b5vr, notes on the TR-808 summarising the service manual's tuning chart: <https://scrapbox.io/0b5vr/TR-808>
- Baratatronix, "Roland 606 Cymbal and Hi-hat Synthesis": <https://www.baratatronix.com/blog/606-cymbal-and-hi-hat-synthesis>
- Lemus, "ro-drums-606", measurements of TR-606 units: <https://lemus.discourse.group/t/ro-drums-606-0-1-0-the-roland-tr-606-drumatix/144>
- Syntexis, "Roland TR-606 bass drum schematic": <http://syntexisblog.blogspot.com/2010/05/roland-tr-606-bass-drum-schematic.html>
- Zoë Blade, notebook entry on the TR-606: <https://notebook.zoeblade.com/TR-606.html>
- Wikipedia: [Amen break](https://en.wikipedia.org/wiki/Amen_break), [Jungle music](https://en.wikipedia.org/wiki/Jungle_music), [Drum and bass](https://en.wikipedia.org/wiki/Drum_and_bass), [Ghost note](https://en.wikipedia.org/wiki/Ghost_note), [Drum rudiment](https://en.wikipedia.org/wiki/Drum_rudiment), [Akai S900](https://en.wikipedia.org/wiki/Akai_S900)
- Elektron, [Model:Cycles User Manual](https://elektron.se/wp-content/uploads/2024/09/Model-Cycles-User-Manual_ENG_OS1.13_210602.pdf) and [Analog Rytm MKII User Manual](https://elektron.se/wp-content/uploads/2024/09/AnalogRytmMKIIUserManual_ENG_OS1.70_231122.pdf)
