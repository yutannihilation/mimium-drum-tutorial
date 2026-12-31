# 3. Snare and clap

The kick was mostly a tone. A snare combines a tone and noise in roughly equal parts, and a clap is noise alone, shaped by a multi-burst envelope. This chapter introduces filters, which shape the frequency balance of noise.

## The snare is two instruments

A snare drum is a shallow drum with a set of metal wires stretched across its bottom head. Hitting it produces two sounds at the same time:

- the **head**, which rings briefly at a definite pitch, like a small tom
- the **wires**, which rattle against the bottom head and make a burst of hiss

Play `examples/05_snare.mmm`. Bar 1 is the head alone, bar 2 the wires alone, bar 3 both.

### The head

Measurements of real snare drums show that the head's strongest motion produces two partials, at roughly 180 Hz and 330 Hz (following Gordon Reid's analysis in *Synth Secrets*). They are not a harmonic pair: 330 is not a multiple of 180. That mismatch is why a drum sounds like a drum and not like a note.

```rust
fn snare_head(x){
    let trig = x > 0
    let t = since(trig)
    sine(phase(180, trig)) * decay(t, 0.07)
        + sine(phase(330, trig)) * decay(t, 0.04) * 0.5
}
```

Two sine waves, the higher one quieter and shorter. On its own this sounds like a small tom or a knock on a cardboard box.

### The wires, and your first filter

White noise on its own is a harsh, full-range hiss. Snare wires are bright, with little low content. To get from one to the other you remove the low frequencies with a **high-pass filter**, which lets through everything above its cutoff frequency.

```rust
fn snare_wires(x){
    let t = since(x > 0)
    highpass(white!(), 1800, 0.8) * decay(t, 0.11)
}
```

`highpass(signal, cutoff, q)` comes from mimium's `filter` library, along with `lowpass` and `bandpass`. The second argument is the cutoff in Hz. On a high-pass or low-pass filter, the third argument, `q`, controls resonance at the cutoff: around 0.7 gives a smooth roll-off, and higher values add a peak at the cutoff frequency that you hear as a whistle or ring. Here frequencies below 1800 Hz are rolled off.

![Four spectra side by side: flat white noise, the same with everything below 1800 hertz rolled off, the same again with the top rolled off above 8500 hertz, and a peak centred on 1300 hertz](img/03-noise-filters.png)

*What each filter leaves of white noise. Frequency runs left to right, low to high. The third panel is the snare's wires in the finished voice, the fourth is the band-pass filter the clap uses later in this chapter.*

The envelope is longer than the head's. In a real snare the wires keep rattling after the head has stopped.

![Three waveforms over 250 milliseconds: a tone that fades quickly, a burst of noise that fades more slowly, and the finished snare combining them](img/03-snare-parts.png)

*The head, the wires, and the finished snare from `basickit.mmm`.*

### The finished snare

From `examples/basickit.mmm`:

```rust
pub fn snare(x, tune, snappy, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let bend = 1 + 0.4 * decay(t, 0.008)
    let head = sine(phase(tune * bend, trig)) * decay(t, 0.07)
             + sine(phase(tune * 1.83 * bend, trig)) * decay(t, 0.04) * 0.5
    let hiss = lowpass(highpass(white!(), 1800, 0.8), 8500, 0.7)
    let wires = hiss * decay(t, time)
    (head * 0.45 + wires * snappy * 0.55) * vel
}
```

Three refinements over the stages:

- **`bend`** is a small, fast pitch sweep, the same trick as the kick's but only 40% above the resting pitch and with an 8 ms decay time, adding a brief stick impact.
- **The second partial is a ratio** (1.83, which is 330 / 180) of `tune`, so one knob moves the whole drum.
- **A low-pass filter at 8.5 kHz follows the high-pass.** Two filters in a row leave a band, here from 1.8 to 8.5 kHz. Without the low-pass the top octave of the noise dominates and the snare sounds thin and fizzy.

![Signal flow: two sine oscillators, each with its own decay, are added to form the head. White noise goes through a high-pass and a low-pass filter and its own decay to form the wires. Head and wires are added](img/03-flow-snare.png)

*The finished snare as a diagram.*

| Argument | Value in the example | Try |
|---|---|---|
| `tune` | 185 Hz | 150 for a fat, deep snare, 240 for a tight piccolo |
| `snappy` | 0.7 | 0.2 for a tom-like thud, 1 for mostly wires |
| `time` | 0.11 s | 0.05 for a dry, clipped hit, 0.25 for a loose rattle |

The balance between head and wires is the main decision in any snare. Lean towards the head for a fat, acoustic-sounding drum. Lean towards the wires for a sharper, more electronic one.

## The clap

A real hand clap is never a single sharp impulse: several hands strike slightly out of sync, and the room adds a short tail. Those closely spaced bursts are what the ear reads as clapping hands.

Play `examples/06_clap.mmm`. Bar 1 is a single burst, which sounds like a snare with no drum. Bar 2 is the finished clap.

```rust
fn clap_single(x){
    let t = since(x > 0)
    bandpass(white!(), 1300, 1.6) * decay(t, 0.02)
}
```

A **band-pass filter** keeps a region around its centre frequency and attenuates what is above and below. Clapping hands are loudest between about 1 and 2 kHz, so the filter sits at 1300 Hz. On `bandpass`, higher values of `q` narrow the pass band around the centre frequency. One quirk of mimium's `filter` library is worth keeping in mind: `bandpass` has a gain of `q` at its centre frequency, so raising `q` also makes the signal louder and you will need to turn the output down to compensate.

The finished voice changes only the envelope:

```rust
pub fn clap(x, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let hands = if (t < 0.033) decay(t % 0.011, 0.004) else 0
    let room = if (t < 0.033) 0 else decay(t - 0.033, time)
    let body = bandpass(white!(), 1300, 1.6)
    body * (hands + room * 0.7) * vel
}
```

This is where having `t` as an ordinary number pays off.

- **`hands`** covers the first 33 ms. `t % 0.011` is the remainder after dividing `t` by 11 ms, so it runs from 0 up to 11 ms and starts over, three times. Feeding that into `decay` gives three sharp bursts, 11 ms apart.
- **`room`** takes over after 33 ms. `t - 0.033` shifts the clock to start at that point, so a fourth, longer decay begins where the bursts end.

![A single short noise burst, then an envelope with three sharp spikes eleven milliseconds apart followed by a slow tail, then noise shaped by that envelope](img/03-clap.png)

*One burst, the clap's envelope, and the finished clap.*

Things to try:

- Spread the hands out: change `0.011` to `0.02` and both `0.033`s to `0.06`, keeping the window three bursts long. The claps separate into slow, deliberate applause. With `0.005` and `0.015` they fuse into a single smeared hit.
- Change `1300` to `900` for a bigger, lower clap, or to `2000` for a small, snappy one.
- Raise `time` to `0.3` to put the clap in a larger room.

## What you learned

- Noise through a filter is the raw material of every unpitched percussion sound.
- High-pass, low-pass and band-pass filters choose which part of the noise is heard.
- With `t` in hand, complicated envelopes are a matter of arithmetic: `%` repeats a shape, and subtraction delays one.

Next: [hi-hats](04-hats.md).
