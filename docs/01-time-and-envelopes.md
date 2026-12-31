# 1. Time, triggers and envelopes

A drum machine does two things. It decides *when* something is hit, and it decides *what that sounds like*. This chapter builds the smallest version of both, ending with a sine wave that goes "thump" on the beat. Everything later in the tutorial is a refinement of it.

## What mimium gives you

A mimium program defines a function called `dsp`. The audio system calls it once per sample (typically 48,000 times per second), and each call returns one sample for the left speaker and one for the right, each between -1 and 1. There is no loop for you to write and no buffer to fill.

Two built-in values tell you where you are in time:

- `now` is the number of samples since the program started.
- `samplerate` is how many samples make one second (normally 48000).

So `now / samplerate` is the time in seconds.

## A clock

A beat is a regular count. At 120 beats per minute there are 2 beats per second, and each beat divides into four 16th notes, the grid nearly all drum patterns are written on. Counting 16th notes is a matter of multiplying time by the right number and rounding down.

From `examples/drumlib.mmm`:

```rust
pub fn step16(bpm, swing){
    let pos = now * bpm * 2 / (60 * samplerate)
    let pair = floor(pos)
    let late = if (pos - pair >= swing) 1 else 0
    pair * 2 + late
}
```

`pos` counts 8th notes, including the fractional part. Each 8th note holds two 16ths, and `swing` says where in the 8th note the second one begins. At 0.5 it begins halfway through, giving a straight rhythm; at 0.66 it begins two-thirds of the way through, giving a triplet shuffle. The function returns the index of the current 16th note (0, 1, 2, 3, ...) for as long as the program runs. The `pub` keyword exports the function so other files can import it.

## A trigger

`step16` tells you which step you are in for every one of the 6,000 samples that step lasts (at 120 BPM and 48 kHz). A drum needs to know the moment the step *begins*. That moment is a **trigger**: a signal that is 1 for a single sample and 0 the rest of the time.

```rust
pub fn tick(step){
    let s = step + 1
    s != mem(s)
}
```

`mem(s)` is the value `s` had one sample ago. In mimium, comparisons return `1` for true and `0` for false (and `if` treats any non-zero value as true), so `s != mem(s)` produces `1` only on the sample where the step number changes. Because `mem` starts at 0, the `+ 1` makes the very first sample count as a change too; without it the first beat of your pattern would be silent.

Play `examples/01_tick.mmm` to hear the clock as a stream of tiny clicks:

```rust
fn dsp(){
    let step = step16(120, 0.5)
    let click = tick(step) * 0.5
    (click, click)
}
```

A single sample at 0.5 surrounded by zeros is the shortest sound there is. It contains every frequency at once, which is why it sounds like a dry tick.

## Time since the trigger

Instead of tracking absolute time, a drum voice mainly needs to know **how long ago it was hit**. Call that `t`. At the moment of the hit `t` is 0, and it grows by one sample's worth of time on every call until the next hit resets it.

```rust
fn count_since(trig){
    if (trig) 1 else if (self > 0) self + 1 else 0
}

// Seconds since the last trigger. Before the first trigger it returns a
// very long time, so every envelope built on it starts out silent.
pub fn since(trig){
    let n = count_since(trig)
    if (n > 0) { (n - 1) / samplerate } else { 1000 }
}
```

This is the first use of `self`, mimium's way of giving a function memory. Inside a function, `self` is whatever that same function returned on the previous sample, starting at 0. `count_since` restarts at 1 on a trigger and otherwise adds 1 to its previous value. The value 0 is kept to mean "never triggered yet".

`since` converts the count to seconds. Before the first trigger it reports 1000 seconds, a long enough time that any decay envelope evaluates to effectively zero. As a result, a voice that has never been hit starts out silent.

Each place in your program that calls a function gets its own private `self`. Two drums calling `since` do not share a counter.

## Envelopes are functions of `t`

An **envelope** is a curve over time that you multiply something by, most often loudness. Because `t` is already available, an envelope needs no internal state of its own, just plain arithmetic.

```rust
pub fn decay(t, time){
    exp(-t / time)
}
```

This is exponential decay, the shape of almost everything that is struck and left to ring. It starts at 1 and loses the same *proportion* of its level in each equal stretch of time. After `time` seconds it is at 37%. After about seven times that, it is a thousandth of where it began (60 dB down), which is silence for practical purposes. A useful rule of thumb: the sound you hear lasts roughly four to five times the `time` you set.

Decibels (**dB**) appear throughout this tutorial and on most of the plots, because human hearing judges loudness by *ratios*, not differences. Halving an amplitude drops it by about 6 dB, dividing it by 10 drops it by 20 dB, and dividing it by 1,000 drops it by 60 dB. Because `exp(-t / time)` shrinks by the same ratio in every equal stretch of time, it falls by a steady number of decibels per second and sounds like a smooth, even fade. A straight-line fade would drop slowly in decibels at first and then plunge at the very end, sounding as if the note were cut off early.

Two more shapes appear later:

```rust
pub fn ramp(t, time){
    min(t / time, 1)
}

// 1 for the first `time` seconds, then 0.
pub fn pulse(t, time){
    if (t < time) 1 else 0
}
```

`ramp` rises in a straight line from 0 to 1, for sounds that should swell in. `pulse` is fully on for a moment and then off.

![Three plots against time with a trigger every half second: a sawtooth of time since the trigger, three decay curves of different lengths, and a ramp and a pulse](img/01-envelopes.png)

*A trigger every half second. `since` climbs and resets. Everything below it is arithmetic on that one number.*

## An oscillator that restarts

To get a tone you need something that repeats. A **phase** is a number that climbs from 0 to 1 over and over, `freq` times per second:

```rust
pub fn phase(freq, trig){
    if (trig) 0 else (self + freq / samplerate) % 1
}

pub fn sine(ph){
    sin(ph * 2 * PI())
}
```

Each sample the phase advances by `freq / samplerate` and wraps around at 1. On a trigger it jumps back to 0. Resetting the phase makes every hit start from the same point in the waveform so consecutive hits sound consistent. Starting a sine wave from silence at phase 0 also avoids a sudden jump in amplitude, which would sound like a click.

Keeping the phase separate from the waveform pays off later. The same phase can drive a sine or a square, and because the frequency is added up sample by sample, you can change it while the oscillator runs. That is how pitch sweeps work in the next chapter.

## The first drum

Now put the pieces together. `examples/02_thump.mmm`:

```rust
fn thump(trig){
    let t = since(trig)
    sine(phase(60, trig)) * decay(t, 0.15)
}

fn dsp(){
    let step = step16(120, 0.5)
    let trig = tick(step) && (step % 4 == 0)
    let out = thump(trig) * 0.8
    (out, out)
}
```

`thump` is a 60 Hz sine wave multiplied by a decaying envelope. `dsp` triggers it when a step begins *and* the step number is a multiple of 4, which is once per beat.

![A steady sine wave, a falling envelope curve, and their product: a sine wave that shrinks inside the envelope](img/01-thump.png)

*The first drum, taken apart. The envelope is drawn again over the result, where it forms the outline the sine wave shrinks into.*

That is a drum. It is soft and round, closer to a felt mallet on a floor tom than to a kick, and chapter 2 fixes that. Try these while it plays:

- Change `60` to `45`, then to `120` to hear how pitch shapes the perceived size of the drum.
- Change `0.15` to `0.03`, then to `0.6` to hear how decay length changes the feel.

## A pattern, with velocity

To write a rhythm more interesting than hitting on every beat, list one number per 16th note. Zero means a rest; any positive number means a hit, and its size sets how hard the drum is struck: the **velocity**.

`examples/03_pattern.mmm`:

```rust
// One bar of 16th notes. 0 is a rest, anything else is how hard to hit.
let pattern = [1, 0, 0, 0.4,  0, 0, 1, 0,  0, 0.4, 1, 0,  0, 0, 0.7, 0.4]
```

The helper `hit` reads the pattern (`[float]` means a list of numbers) at the current step, but only on the tick:

```rust
pub fn hit(pattern:[float], step, tk){
    if (tk) pattern[step % len(pattern)] else 0
}
```

The result is one signal that carries both facts a drum needs. It is 0 nearly all the time. On the first sample of a step that has a note, it is that note's velocity. **A hit is a pulse whose height is how hard you struck.** `step % len(pattern)` makes the pattern loop, whatever its length.

![Four stacked plots over one bar: a staircase of step numbers, sixteen equal trigger pulses, seven hit pulses of differing heights, and the same seven with three of them shifted later](img/01-clock.png)

*The pattern from `03_pattern.mmm` at 120 BPM, from the clock down to the hits. The bottom row is the same pattern with swing: the pulses on odd steps arrive late, the ones on even steps do not move.*

A voice then unpacks the pulse. This opening is the same in every voice in the tutorial:

```rust
fn thump(x){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    sine(phase(60, trig)) * decay(t, 0.15) * vel
}
```

`trig` is the trigger. `vel` has to outlive the one sample the pulse lasts, so `latch` holds on to it:

```rust
pub fn latch(x:float, trig){
    if (trig) x else self
}
```

`latch` returns `x` at the moment of the trigger and its own previous value otherwise. The `:float` type annotation is needed because `latch` does no arithmetic on `x` for the compiler to infer its type from. It works as a sample-and-hold, and you will use it again in chapter 8 to freeze any knob at its value for the current note.

![Boxes in a row joined by arrows: pattern, hit pulse x, unpack x into trig vel and t, sources, envelopes made from t, sound](img/01-flow-voice.png)

*The path every voice in this tutorial follows.*

The `dsp` function of `03_pattern.mmm` also turns the swing up:

```rust
fn dsp(){
    let step = step16(110, 0.62)
    let x = hit(pattern, step, tick(step))
    let out = thump(x) * 0.8
    (out, out)
}
```

Set the `0.62` back to `0.5` and listen to the rhythm straighten.

## What you have

- A clock (`step16`), a trigger (`tick`) and a pattern reader (`hit`). That is the whole sequencer for the next six chapters.
- `since`, which turns a trigger into "time since the hit".
- Envelopes that are plain functions of that time.
- An oscillator that restarts on the hit.

Next: [the kick](02-kick.md).
