# 8. A modern digital kit

The classic machines gave each drum a fixed circuit and one or two knobs. Modern drum machines, with Elektron's as the best-known examples, take a different approach: every track is a small synthesizer with a deep sound engine followed by its own effects, and the sequencer can change any knob on any step. The sounds are harder, stranger, and constantly shifting from step to step.

This chapter builds a kit on those lines. It is not a model of any one product. It borrows three ideas that Elektron's manuals document:

- **FM as the sound source.** The Model:Cycles manual describes the machine as an FM-based groovebox whose engine is arranged into six "machines" (Kick, Snare, Metal, Perc, Tone and Chord), each controlled by a few macro knobs that move several internal parameters at once.
- **A fixed chain of effects on every track.** The Analog Rytm MKII's signal path runs each voice through overdrive, then a multimode filter with its own envelope, then the amplifier, with one LFO per voice, sends to a delay and a reverb, and a distortion and a compressor on the master.
- **Parameter locks.** Any step can carry its own value for any parameter. Both manuals also describe retrigs, the Model:Cycles has a Chance parameter, and the Rytm has conditional locks.

The voices are in `examples/modern.mmm`. Play `examples/13_fm.mmm` and `examples/14_modern_kit.mmm`.

## FM in one line

FM stands for frequency modulation: one oscillator (the **modulator**) wobbles the pitch of another (the **carrier**), fast enough that you hear a change of tone rather than vibrato. In digital synthesizers it is normally implemented as phase modulation, adding the modulator to the carrier's phase so the base pitch stays stable.

```rust
pub fn fm(ph, push){
    sin(ph * 2 * PI() + push)
}
```

`ph` is a phase from chapter 1. `push` is how far the phase is shoved forwards or backwards, in radians. With `push` at 0 this is a plain sine wave. Feed another sine wave into `push` and the carrier's waveform is bent out of shape, which creates new frequencies around it.

Two numbers decide what you get:

- **The ratio** between the modulator's frequency and the carrier's. Whole numbers (1, 2, 3) put the new frequencies on harmonics, and the sound stays pitched: wood, skin, plucked strings. Anything else (1.41, 2.76) scatters them, and the sound becomes metal: bells, gongs, clangs.
- **The depth**, how large `push` gets. Low depth is nearly a sine. High depth is bright and dense.

![A grid of waveforms and spectra for a 220 hertz carrier at three depths and two ratios. With ratio 2 the added frequencies are evenly spaced. With ratio 1.41 they are irregular. More depth adds more of them](img/08-fm-grid.png)

*Ratio and depth. Each waveform has its spectrum to the right. At depth 0 both are a plain sine: one line. With a ratio of 2 the new frequencies land at even spacings, and the waveform repeats. With 1.41 they land irregularly, and it does not.*

For drums the important move is to put an **envelope on the depth**. A sound that starts deeply modulated and clears to a sine within a few milliseconds has a bright, complicated attack and a pure tail, which is what happens when you hit almost anything.

```rust
pub fn fm_perc(x, tune, ratio, color, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let freq = tune * (1 + 0.3 * decay(t, 0.01))
    let bite = sine(phase(freq * ratio, trig)) * decay(t, time * 0.3) * color * 5
    fm(phase(freq, trig), bite) * decay(t, time) * vel
}
```

`bite` is the modulator: a sine at `ratio` times the carrier's pitch, with a depth that decays in a third of the note's length. `color` is the macro knob. It scales the depth from nothing to 5 radians.

`examples/13_fm.mmm` plays this one voice at one pitch and changes only `ratio` and `color` from step to step. In sixteen steps it goes from a soft tom through wood blocks to bells and a metallic clank.

![A spectrogram of one FM percussion hit: many horizontal lines at the start, the upper ones fading first, until only the lowest remains](img/08-fm-perc.png)

*One hit of `fm_perc` with a non-whole ratio. The envelope on the depth is visible directly: the hit starts with more than a dozen frequencies, and they drop out from the top until only the carrier is left.*

## The four machines

### Kick

```rust
pub fn fm_kick(x, tune, sweep, color, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let freq = tune * (1 + sweep * 6 * decay(t, 0.025))
    let knock = sine(phase(freq * 1.5, trig)) * decay(t, 0.015) * color * 6
    fm(phase(freq, trig), knock) * decay(t, time) * vel
}
```

The skeleton is the kick from chapter 2: a sine with a pitch sweep and a volume envelope. The click is different. Instead of adding noise, a modulator roughens the first 15 ms of the sine itself. Because the attack and the body come from the same oscillator, they stay tied together when you change the pitch. At `color` 0 this is a clean sub kick; turning `color` up roughens the attack with harmonic distortion.

The sweep is now a multiple of the tuning, where chapter 2 added a fixed number of Hz. With the sweep in proportion, the kick keeps its shape when a parameter lock changes its pitch.

### Snare

```rust
pub fn fm_snare(x, tune, color, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let freq = tune * (1 + 0.5 * decay(t, 0.012))
    // Shaking the phase with slowed-down noise spreads the tone out into
    // hiss on either side of the same pitch.
    let rattle = lp1(white!(), 1500) * color * 20 * decay(t, time)
    let body = fm(phase(freq, trig), rattle) * decay(t, time * 0.6)
    let fizz = fm(phase(freq * 7.1, trig), rattle * 3) * decay(t, time)
    (body * 0.65 + fizz * color * 0.35) * vel
}
```

Here the modulator is **noise**, smoothed first by the one-pole low-pass `lp1` so that it wanders instead of jumping randomly from sample to sample. Pushing a sine wave's phase with a wandering signal spreads a skirt of noise around its pitch; the harder it is pushed, the wider and louder that noise becomes relative to the tone. One knob, `color`, therefore sweeps the drum from a pure tone, through a tone wrapped in noise, to a dense noisy burst with the tone still sitting underneath. The only filter is on the modulator, not on the audio output. A second carrier 7.1 times higher gets the same treatment further up, brightening the snap.

The smoothing matters. Raw white noise jumps to an unrelated value on every sample, and a phase shaken that way gives the tone plus ordinary flat noise, with no band at all.

![Three spectra of the FM snare. At color 0 a single peak at 190 hertz. At 0.3 the same peak standing on a broad skirt of noise. At 1 a broad noise spectrum sloping gently downward, with the tone still standing above it](img/08-fm-snare.png)

*`fm_snare` at three settings of `color`.*

### Metal

```rust
pub fn fm_metal(x, tune, color, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let depth = (1 + color * 9) * (0.4 + 0.6 * decay(t, time * 0.5))
    let a = fm(phase(tune, 0), sine(phase(tune * 1.4142, 0)) * depth)
    let b = fm(phase(tune * 2.76, 0), sine(phase(tune * 4.33, 0)) * depth)
    highpass(a + b, tune * 6, 0.7) * decay(t, time) * vel * 0.4
}
```

Two FM pairs, all four frequencies unrelated to each other. Chapter 4 needed six square waves and two filters to get a mass of unrelated frequencies. Deep FM with non-whole ratios produces the same kind of mass from four sine waves. With `tune` around 900 and a short `time` it is a hi-hat. Around 250 with a long `time` it is a gong.

## The track effects

Every track of the kit can pass through the same chain: overdrive, filter with an envelope, and a lo-fi stage.

![Signal flow: a voice passes through overdrive, a multimode filter with its own envelope, and downsample into the mixer, which also takes a delay send. After the mixer come overdrive and glue](img/08-flow-track.png)

*A track and the master bus. Compare it with the Analog Rytm's signal path described at the top of this chapter.*

```rust
pub fn track_fx(sig, t, gain, cutoff, sweep, mode, rate){
    let dirty = overdrive(sig, gain)
    let moving = cutoff + sweep * decay(t, 0.08)
    let filtered = multimode(dirty, moving, 1.5, mode)
    downsample(filtered, rate) * 0.7
}
```

`overdrive` is from chapter 2 and `downsample` from chapter 6. The new piece is the filter.

### A filter with three outputs

The library filters from chapter 3 each do one job. A **state variable filter** computes low-pass, band-pass and high-pass at the same time from one pair of stored values, and it stays well behaved when its cutoff moves quickly, which is what a filter envelope on a drum demands.

```rust
fn svf_core(x, cutoff, q){
    let (s1, s2, low, band, high) = self
    let g = tan(PI() * min(cutoff, samplerate * 0.45) / samplerate)
    let k = 1 / q
    let a1 = 1 / (1 + g * (g + k))
    let a2 = g * a1
    let a3 = g * a2
    let v3 = x - s2
    let v1 = a1 * s1 + a2 * v3
    let v2 = s2 + a2 * s1 + a3 * v3
    (2 * v1 - s1, 2 * v2 - s2, v2, v1, x - k * v1 - v2)
}
```

You do not need to follow the algebra. This is a standard design, the trapezoidal (or zero-delay-feedback) state variable filter, in the form given by Andrew Simper of Cytomic in a [2013 technical paper](https://cytomic.com/files/dsp/SvfLinearTrapOptimised2.pdf). What matters is the shape of the function: `s1` and `s2` are its memory, and the last three values it returns are the low, band and high outputs.

`multimode` then blends them with one knob:

```rust
pub fn multimode(x, cutoff, q, mode){
    let (s1, s2, low, band, high) = svf_core(x, cutoff, q)
    let lo_amt = max(1 - mode * 2, 0)
    let hi_amt = max(mode * 2 - 1, 0)
    let bp_amt = 1 - lo_amt - hi_amt
    low * lo_amt + band * bp_amt + high * hi_amt
}
```

`mode` at 0 is a low-pass, at 0.5 a band-pass, at 1 a high-pass, and it fades smoothly between them.

![Three gain curves against frequency with the cutoff at 1000 hertz: one flat below it and falling above, one peaked at it, one rising to it and flat above](img/08-multimode.png)

*Frequency response at the three named settings of `mode`, measured from an impulse. The small bump at the cutoff comes from the `q` of 1.5.*

In `track_fx` the cutoff is `cutoff + sweep * decay(t, 0.08)`: the filter jumps open on every hit and falls back towards `cutoff` with an 80 ms decay time. On the kick in the kit, that lets the roughened attack through and then closes down to leave only the low body.

## Parameter locks

This is the idea that changes how drum programming feels. A **parameter lock** fixes a knob to a given value for one step only. In this tutorial's terms it is a second pattern, holding knob values instead of velocities, read with the same step counter.

From `examples/14_modern_kit.mmm`:

```rust
let kick_pat   = [1, 0, 0, 0,  1, 0, 0, 0.6,  1, 0, 0, 0,  1, 0, 0.6, 0]
let kick_tune  = [45, 45, 45, 45,  45, 45, 45, 60,  45, 45, 45, 45,  45, 45, 68, 45]
```

```rust
    let kx = hit(kick_pat, step, tk)
    let kick_dry = fm_kick(kx, latch(kick_tune[i], kx > 0), 0.6, 0.5, 0.28)
    let kick = track_fx(kick_dry, since(kx > 0), 1.5, 180, 4000, 0, 48000)
```

`i` is `step % 16`. `latch` takes the value from `kick_tune` at the moment the kick is struck and holds it for the whole note. Without the latch, the pitch would jump in the middle of a note when the sequencer moved to the next step. The two quiet kicks are tuned up to 60 and 68 Hz, so the kick drum plays a small bass line.

Any argument of any voice can be locked this way. The perc track locks its pitch on every step and becomes a melody:

```rust
let perc_note  = [330, 330, 330, 330,  330, 330, 440, 440,  440, 262, 262, 262,  392, 392, 392, 660]
```

## Probability and retrigs

Two more sequencer features, each a few lines.

**Probability** lets a hit through only some of the time:

```rust
pub fn chance(x, p){
    let roll = latch(noise(), x > 0)
    if (roll < p) x else 0
}
```

`noise()` from the library is a random number between 0 and 1. On each incoming hit the function takes one, and passes the hit on only if the number is below `p`. Wrapped around a hit signal with a pattern of odds, it makes ghost notes that come and go:

```rust
    let sx = chance(hit(snare_pat, step, tk), snare_odds[i])
```

The pattern varies on its own from bar to bar without having to write out a longer sequence.

**Retrig** turns one hit into a burst:

```rust
pub fn retrig(x, n:float, bpm){
    let trig = x > 0
    let vel = latch(x, trig)
    let count = latch(n, trig)
    let sub = floor(since(trig) * count * bpm / 15)
    let again = trig || ((sub + 1) != mem(sub + 1))
    if (again && sub < count) vel else 0
}
```

A 16th note lasts `15 / bpm` seconds. `count` is the number of repeats as it stood at the hit, held by `latch` so that a different value on the following step cannot disturb a roll that is under way. `sub` counts how many `count`-ths of a 16th note have passed since the hit, and the function emits a pulse each time that number changes, using the same change detector as `tick` in chapter 1. The `trig ||` in front makes sure the original hit always gets through. It is needed, for one, when `count` is 1 and one hit follows another on the very next step: `sub` is then 0 both before and after the new hit, and the change detector alone would miss it. With `n` at 1 the function passes every hit through unchanged. With `n` at 4 you get four hits inside one step: the rattling hat roll of trap and footwork.

```rust
let hat_rolls  = [1, 1, 1, 1,  1, 1, 1, 2,  1, 1, 1, 1,  1, 1, 1, 4]
```

```rust
    let hx = retrig(hit(hat_pat, step, tk), hat_rolls[i], bpm)
```

The number of repeats is itself a parameter lock.

![Four plots: kick hits over one bar, the kick's tuning stepping up to 60 and 68 hertz on two of them, hat hits with one step doubled and one quadrupled, and snare hits over four bars where some programmed quiet notes are missing](img/08-sequencer.png)

*The sequencer features of `14_modern_kit.mmm`. In the bottom row, an empty circle is a note that was programmed and did not play.*

## An LFO

An LFO (low-frequency oscillator) is an oscillator too slow to hear, used to move a knob for you. You already have everything needed:

```rust
    let lfo = sine(phase(0.2, 0)) * 0.5 + 0.5
    let hat = fm_metal(hx, 900, 0.3 + lfo * 0.6, 0.04)
```

A sine at 0.2 Hz takes five seconds per cycle. Scaled to run between 0 and 1, it sweeps the hat's `color` so the hats slowly brighten and darken over a little under three bars. Choosing a modulation cycle that does not line up with the bar length keeps a one-bar loop from feeling repetitive.

## Sends and the master bus

The perc track is copied into a delay from mimium's library, timed to three 16th notes:

```rust
    let (echo_l, echo_r) = pingpong_delay((perc * 0.5, 0), 45 / bpm, 0.45, 1, 1)
```

`pingpong_delay` takes a stereo pair, a delay time in seconds, a feedback amount, a stereo width and a wet/dry mix. With the mix at 1 it returns only the echoes, which are added to the mixer alongside the dry sound. That arrangement is a **send**: the effect sits beside the mixer and each track decides how much of itself to feed it.

Then everything is summed and passed through the master bus:

```rust
    let centre = kick * 1.1 + snare * 0.6
    let left = centre + hat * 0.2 + perc * 0.3 + echo_l * 0.4
    let right = centre + hat * 0.3 + perc * 0.2 + echo_r * 0.4
    let bus_l = glue(overdrive(left, 1.5), 0.25, 0.7)
    let bus_r = glue(overdrive(right, 1.5), 0.25, 0.7)
    (tanh(bus_l), tanh(bus_r))
```

Overdrive on the whole mix makes the drums distort *together*: when the kick hits, it uses up the headroom and everything else is squeezed for a moment. Then comes a compressor:

```rust
pub fn glue(sig, thresh, amount){
    let level = lp1(abs(sig), 12)
    let over = max(level - thresh, 0)
    sig / (1 + over * amount * 4)
}
```

A **compressor** turns the volume down when the signal is loud. `level` follows the loudness of the mix: `abs` makes the signal positive and a very low low-pass filter smooths it into a slowly moving curve. `over` is how far that curve is above the threshold, and the signal is divided by something that grows with it.

Because the level follower is slow, the very start of each kick gets through before the gain comes down, and the gain takes a moment to recover afterwards. You hear the hats and echoes duck after every kick and swell back. That breathing is the "pump" of modern dance music. Set `amount` to 0 in both calls to hear the mix without it.

![The mix before the compressor, the gain the compressor applies, dipping by several decibels at each kick and recovering between them, and the mix after it](img/08-pump.png)

*One bar of the kit through `glue`. The middle plot is the pump: the gain drops by about 6 dB within a few tens of milliseconds of each kick and climbs back until the next one.*

## Things to try

- In `13_fm.mmm`, set every `ratio` to 1 and listen to `color` alone. Then set every `color` to 0.5 and listen to `ratio` alone.
- Lock a different knob. Add a `kick_color` pattern and feed it to `fm_kick` through `latch`.
- Give the snare a `track_fx` with `mode` at 0.5 and `rate` at 6000 for a crushed, boxy snare.
- Change the LFO rate to `7`. At that speed the slow sweep turns into a rapid flutter on every hat.
- Change the delay time from `45 / bpm` to `30 / bpm` (two 16ths) or `60 / bpm` (a quarter note).

Next: [a breakbeat and its ghost notes](09-breakbeat.md).
