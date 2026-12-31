# 1. Time, triggers and envelopes

A drum machine does two things. It decides *when* something is hit, and it decides *what that sounds like*. This chapter builds the smallest version of both, ending with a sine wave that goes "thump" on the beat. Everything later in the tutorial is a refinement of it.

## What mimium gives you

A mimium program defines a function called `dsp`. The audio system calls it 48,000 times per second, and each call returns one sample for the left speaker and one for the right, each between -1 and 1. There is no loop for you to write and no buffer to fill.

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

`pos` counts 8th notes, including the fraction. Each 8th note holds two 16ths, and `swing` says where in the 8th note the second one begins. At 0.5 it begins exactly halfway, which is a straight rhythm. At 0.66 it begins two thirds of the way through, which is a triplet shuffle. The function returns the number of the current 16th note: 0, 1, 2, 3 and so on, for as long as the program runs.

## A trigger

`step16` tells you which step you are in, for every one of the 6,000 samples that step lasts. A drum needs to know the moment the step *begins*. That moment is a **trigger**: a signal that is 1 for a single sample and 0 the rest of the time.

```rust
pub fn tick(step){
    let s = step + 1
    s != mem(s)
}
```

`mem(s)` is the value `s` had one sample ago. The comparison is true only on the sample where the step number changes. `mem` starts out as 0, so the `+ 1` makes the very first sample count as a change as well. Without it the first beat of your pattern would be silent.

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

Here is the central idea of the tutorial. A drum does not need to know what time it is. It needs to know **how long ago it was hit**. Call that `t`. At the moment of the hit `t` is 0, and it grows by one sample's worth of time on every call until the next hit resets it.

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

`since` converts the count to seconds. Before the first trigger it reports 1000 seconds, an enormous time. That detail matters: every envelope you will build fades towards silence as `t` grows, so a voice that has never been hit is automatically silent.

Each place in your program that calls a function gets its own private `self`. Two drums calling `since` do not share a counter.

## Envelopes are functions of `t`

An **envelope** is a shape over time that you multiply something by, most often loudness. Because you have `t`, an envelope needs no state at all. It is ordinary arithmetic.

```rust
pub fn decay(t, time){
    exp(-t / time)
}
```

This is exponential decay, the shape of almost everything that is struck and left to ring. It starts at 1 and loses the same *proportion* of its level in each equal stretch of time. After `time` seconds it is at 37%. After about seven times that, it is a thousandth of where it began (60 dB down), which is silence for practical purposes. A useful rule of thumb: the sound you hear lasts roughly four to five times the `time` you set.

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

Each sample the phase advances by `freq / samplerate` and wraps around at 1. On a trigger it jumps back to 0. That reset is important for drums: it means every hit starts at the same point of the waveform, so every hit sounds the same. A sine wave starts at zero when its phase is 0, so the sound also begins without a jump, which would be heard as a click.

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

- Change `60` to `45`, then to `120`. Pitch is the first thing that tells the ear what size the drum is.
- Change `0.15` to `0.03`, then to `0.6`. Length is the second.

## A pattern, with velocity

Hitting on every beat is not a rhythm. Write the bar out as a list with one number per 16th note. Zero means rest. Any other number means hit, and its size is how hard: the **velocity**.

`examples/03_pattern.mmm`:

```rust
// One bar of 16th notes. 0 is a rest, anything else is how hard to hit.
let pattern = [1, 0, 0, 0.4,  0, 0, 1, 0,  0, 0.4, 1, 0,  0, 0, 0.7, 0.4]
```

The helper `hit` reads the pattern at the current step, but only on the tick:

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

`latch` returns `x` at the moment of the trigger and its own previous value otherwise. It is a sample-and-hold, and you will use it again in chapter 8 to freeze any knob at its value for the current note.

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
