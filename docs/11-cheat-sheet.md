# 11. Cheat sheet

A summary of the building blocks, starting values for common drums, and a way of working when you design a sound of your own.

## The toolkit at a glance

All of these are in `examples/drumlib.mmm`, unless another file is named.

| Function | What it gives you | Introduced |
|---|---|---|
| `step16(bpm, swing)` | The current 16th-note number | Chapter 1 |
| `tick(step)` | A one-sample trigger when the step changes | Chapter 1 |
| `hit(pattern, step, tk)` | A pulse as tall as the pattern's velocity | Chapter 1 |
| `latch(x, trig)` | `x` frozen at the last trigger | Chapter 1 |
| `since(trig)` | Seconds since the last trigger | Chapter 1 |
| `decay(t, time)` | Exponential fall from 1 | Chapter 1 |
| `ramp(t, time)` | Straight rise from 0 to 1 | Chapter 1 |
| `pulse(t, time)` | 1 for `time` seconds, then 0 | Chapter 1 |
| `phase(freq, trig)` | A 0-to-1 phase that restarts on a trigger | Chapter 1 |
| `sine`, `square` | Waveforms read from a phase | Chapters 1, 4 |
| `overdrive(x, amount)` | Soft clipping | Chapter 2 |
| `hp1`, `lp1` | Gentle one-pole filters | Chapters 2, 5 |
| `metal6(f1 .. f6)` | Six free-running square waves | Chapter 4 |
| `ping(x, freq, time)` | A resonator that rings when struck | Chapter 5 |
| `crush(x, bits)`, `downsample(x, rate)` | Lo-fi | Chapter 6 |
| `multimode(x, cutoff, q, mode)` | Low-, band- and high-pass in one | Chapter 8 |
| `fm(ph, push)` (`modern.mmm`) | Phase-modulated sine wave | Chapter 8 |
| `glue(sig, thresh, amount)` (`modern.mmm`) | Master bus compressor | Chapter 8 |
| `chance(x, p)`, `retrig(x, n, bpm)` (`modern.mmm`) | A hit that may not happen; a hit that happens `n` times | Chapter 8 |
| `nudge(x, secs)`, `flam(x, gap)` (`breakkit.mmm`) | A hit moved late; a grace note before a hit | Chapter 9 |
| `break_loop(pos, tk, speed)` (`breakkit.mmm`) | A four-bar break, played from any position at any speed | Chapter 9 |
| `rnd(n)`, `pick(list, r)` (`jungle.mmm`) | Repeatable dice; a choice from a list | Chapter 10 |
| `stutter(sig, hold, secs)`, `rewind(sig, on)` (`jungle.mmm`) | A loop of the last moment; the sound backwards | Chapter 10 |

From mimium's own library the examples use `lowpass`, `highpass` and `bandpass` (`filter`), `white!()` and `noise()` (`noise`), and `pingpong_delay` (`delay`). `delay` itself is built in.

## The shape of every voice

```rust
fn thump(x){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    sine(phase(60, trig)) * decay(t, 0.15) * vel
}
```

Unpack the pulse into a trigger, a velocity and a time. Build one or more sources. Multiply each by an envelope made from `t`. Add them up.

## Starting values

These are the settings used in this tutorial's own voices, gathered in one place. Treat them as places to start turning knobs from, not as rules.

| Drum | Source | Pitch | Pitch sweep | Decay `time` | Noise |
|---|---|---|---|---|---|
| Kick, basic | Sine | 50 Hz | +180 Hz, decay 30 ms | 0.2 s | 4 ms of high-passed click |
| Kick, 808 style | Resonator | 49.5 Hz | +130% for 6 ms, then slight sigh | 0.05 to 0.8 s | None, a 1 ms pulse instead |
| Kick, 909 style | Sine, slightly distorted | 48 Hz | +240 Hz, decay 12 to 62 ms | 0.3 s | 5 ms of low-passed noise + 0.5 ms pulse |
| Kick, 606 style | Two resonators | 60 and 130 Hz | +11 Hz, decay 30 ms | 0.037 s | None |
| Snare | Two sines | 185 and 339 Hz | +40%, decay 8 ms | 0.07 s | 1.8 to 8.5 kHz band, 0.11 s |
| Snare, 808 style | Two resonators | 238 and 476 Hz | None | 0.045 s | 2.2 to 7 kHz band, 0.075 s |
| Tom | Resonator or sine | 90 to 185 Hz | +35%, decay 25 ms | 0.2 s | Optional low-passed tail |
| Conga | Resonator | 185 to 400 Hz | +35%, decay 25 ms | 0.09 s | None |
| Clave, block | Resonator | 1.2 to 2.5 kHz | None | 0.018 s | None |
| Clap | Band-passed noise | Centre 1 to 1.3 kHz | | Tail 0.09 s | Three or four bursts 10 ms apart |
| Closed hat | Six squares, filtered | Band 7 to 8 kHz | | 0.02 to 0.03 s | |
| Open hat | Same as closed | Same | | 0.2 to 0.35 s | |
| Cymbal | Same, two bands | 3.4 and 7.1 kHz | | 0.25 to 0.9 s | |
| Cowbell | Two squares | 540 and 800 Hz | | 0.012 s then 0.11 s | |
| Maracas | High-passed noise | Above 6 kHz | | 0.012 s, with a 12 ms rise | |

## Reading a sound by its numbers

When a sound is wrong, the fix is usually one of these.

| What you hear | What to change |
|---|---|
| Too small, too far away | Lower the pitch, lengthen the decay |
| No impact | Add or deepen a fast pitch sweep; add a click |
| Dull, lost on small speakers | Add overdrive; raise the sweep's starting pitch |
| Thin and fizzy | Low-pass the noise; lower the noise level; raise the tone's level |
| Flat, lifeless | Give different frequency bands different decay times |
| Mechanical | Vary velocity in the pattern; add swing; add probability; let velocity change the tone; move some hits late |
| A loop that wears out | Write four bars, not one; change the last bar; let chance cut it up within limits |

## Designing a voice of your own

1. **Listen for the parts.** Nearly every percussion sound splits into an attack lasting a few milliseconds and a body lasting tens or hundreds. Decide what each one is: a tone, a noise, or metal.
2. **Pick a source for each part.** Tone: `sine` with `phase`, or `ping`. Noise: `white!()` through a filter. Metal: `metal6` through filters, or `fm` with a ratio that is not a whole number.
3. **Give each part its own envelope.** Start with `decay` and one `time` per part. Reach for sums of decays, `%` and subtraction only when a single decay cannot do it.
4. **Decide what moves.** A pitch that falls, a filter that closes, an FM depth that clears. One moving thing is usually enough.
5. **Choose the knobs.** Turn the two or three numbers you kept changing into arguments. Leave the rest fixed. A voice with three good knobs is more useful than one with twelve.
6. **Place it in the kit.** Set its level against the kick. Check the sum stays below 1, or let a `tanh` at the end catch the peaks.

## Where to go from here

- **Controls.** mimium has a `Control!` macro that puts a slider on screen for any value, and `Probe!` shows a signal on an oscilloscope. Replacing a constant with a slider is the quickest way to explore a voice. See [the built-in functions page](https://mimium.org/en/docs/user_guide/built-in-function/).
- **MIDI.** The same page describes `midi_note_mono!`, which could replace the pattern reader so you can play the voices from pads.
- **Cleaner oscillators.** The square waves here alias. If you want to use them for more than cymbals, look up band-limited techniques such as PolyBLEP.
- **Closer emulation.** The papers by Werner, Abel and Smith listed in the [README](../README.md#sources) model the 808's bass drum and cymbal component by component. They are the next step if recipes are not close enough.
