# 4. Hi-hats

A cymbal is the hardest percussion sound to synthesize, because a struck metal plate vibrates at hundreds of unrelated frequencies at once. This chapter starts with the cheap answer, then builds the one that analog drum machines made famous: six square waves and two filters.

Play `examples/07_hats.mmm`. It has four bars, one per stage.

## Stage 1: noise

The quick way to make a hi-hat is white noise with the bottom removed:

```rust
fn hat_noise(x){
    let t = since(x > 0)
    highpass(white!(), 7000, 0.7) * decay(t, 0.03)
}
```

It works, and plenty of synth patches do exactly this. But it sounds like "tss", a puff of air. Real hats have a *ring* to them, a sense of metal. Noise is equally random at every frequency, so it has no ring at all.

## Stage 2: six square waves

Metal rings because it has many strong, definite frequencies that do not line up into a musical note. You can imitate that with a handful of oscillators tuned so that none is a simple multiple of another.

Square waves are the right choice. A sine wave has one frequency. A square wave has its fundamental plus a long ladder of odd harmonics above it (3, 5, 7, 9 times the fundamental and onwards). Six square waves at unrelated pitches give you six ladders that rarely coincide, adding up to well over a hundred separate frequencies in the treble.

From `examples/drumlib.mmm`:

```rust
pub fn square(ph){
    if (ph < 0.5) 1 else -1
}
```

```rust
pub fn metal6(f1, f2, f3, f4, f5, f6){
    let a = square(phase(f1, 0)) + square(phase(f2, 0)) + square(phase(f3, 0))
    let b = square(phase(f4, 0)) + square(phase(f5, 0)) + square(phase(f6, 0))
    (a + b) / 6
}
```

Passing 0 as the trigger to `phase` means these oscillators are never reset. They run all the time, and each hit opens a window onto wherever they happen to be. That makes every hit very slightly different, which is one reason these hats sound alive next to a sample.

On its own the bank is not a hat:

```rust
fn hat_raw(x){
    let t = since(x > 0)
    metal6(263, 400, 431, 474, 587, 845) * decay(t, 0.03)
}
```

Bar 2 of the example plays this. It is a nasal, organ-like buzz, because the loudest parts of those square waves are their fundamentals, down between 263 and 845 Hz.

![One regular square wave, the irregular staircase made by adding six square waves, and the fine, dense wiggle left after filtering](img/04-square-bank.png)

*Thirty milliseconds of the bank. One square wave repeats exactly. Six together make a staircase with no visible pattern, and after the filters of the next section only its fastest movement is left.* These six frequencies are arbitrary; what matters is avoiding simple ratios (like 2:1 or 3:5) where their odd harmonics would regularly coincide.

## Stage 3: keep only the top

The metal is in the upper harmonics. Remove everything else:

```rust
fn sizzle(){
    let metal = metal6(263, 400, 431, 474, 587, 845)
    highpass(bandpass(metal, 8000, 1.2), 7000, 0.7) * 3
}
```

A band-pass filter centred on 8 kHz picks out the region where the harmonics are dense, and a high-pass filter after it removes what is left of the low fundamentals. The `* 3` makes up the level, since most of the signal's energy was just thrown away.

This is the same structure as the hi-hat circuits of the TR-808 and TR-606, which chapters 5 and 7 return to with their real frequencies.

The closed hat is that source with a short envelope:

```rust
pub fn closed_hat(x, time){
    let trig = x > 0
    let vel = latch(x, trig)
    sizzle() * decay(since(trig), time) * vel
}
```

Compare bars 1 and 3: the noise hat sounds like smooth hiss, whereas the metal hat has a glassy shimmer with no clear pitch.

![Three spectra. The unfiltered bank is a forest of separate lines from 263 hertz upward. After filtering, only the lines around 8 kilohertz remain. High-passed noise is a continuous smear with no lines](img/04-hat-spectra.png)

*The difference between metal and hiss. The square-wave bank is made of separate, definite frequencies (the six tallest lines on the left are the six oscillators). The filters keep the crowded top of it. Noise has no lines at all.*

**A note on aliasing.** A digital square wave written this simply is not band-limited. Its harmonics above half the sample rate (24 kHz at 48 kHz) cannot be represented and fold back down as extra inharmonic frequencies. For a bass or a lead that would be a fault. For a hi-hat it only adds more unrelated frequencies to a sound already made of them, so these examples leave it alone.

## Stage 4: open hat, and the choke

An open hi-hat is the same pair of cymbals, held apart so they ring. In synthesis terms it is the same source with a longer decay. What makes it convincing is what happens when the hat closes: the ringing stops at once. Playing a closed hat cuts off the open hat. This is called a **choke**.

```rust
pub fn open_hat(x, choke, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let t_closed = since(choke > 0)
    let shut = if (t_closed < t) decay(t_closed, 0.006) else 1
    sizzle() * decay(t, time) * shut * vel
}
```

The voice takes a second pulse signal, `choke`, which is the closed hat's hit signal. It measures two times: `t` since the open hat was struck and `t_closed` since the closed hat was struck. If the closed hat is the more recent of the two (`t_closed < t`), the open hat is multiplied by a second envelope that fades it out in a few milliseconds.

![Signal flow: six square waves go through a band-pass and a high-pass filter. The result is multiplied by a short decay for the closed hat, and separately by a long decay times the choke for the open hat](img/04-flow-hat.png)

*One source, two envelopes.*

In `dsp` the closed hat's pulse is given to both voices:

```rust
    let c = hit(closed, step, tk)
    let o = hit(open, step, tk)
```

```rust
    let e = closed_hat(c, 0.03) + open_hat(o, c, 0.3)
```

In bar 4, listen to the open hat on the "and" of beats 2 and 4. It is cut short by the next closed hat. That open-then-shut gesture is the "tss-t" of disco and house.

![An open hat ringing for more than half a second, the same hat cut off abruptly at 250 milliseconds, and the short closed hat that arrives at that moment](img/04-choke.png)

*The choke at work. The dashed line marks the closed hat's arrival.*

## Velocity is rhythm

The closed pattern in this example is not all the same height:

```rust
let closed = [1, 0, 0.5, 0,  1, 0, 0.5, 0,  1, 0, 0.5, 0,  1, 0, 0.5, 0.5]
```

Hi-hats carry the groove of a pattern, and they do it with loud and soft notes more than with which steps are filled. Make every value 1 and listen to how mechanical the bar becomes.

## Things to try

- In `sizzle`, move the band-pass from `8000` down to `4000`. The hat becomes a clangy, trashy cymbal. Up at `11000` it becomes thin and delicate.
- Raise the band-pass `q` from `1.2` to `6`. The hat narrows towards a single whistling pitch. Remember that this filter gets louder as `q` rises, so turn it down as you go.
- Give the open hat a `time` of `1.5` and remove the closed hat from the bar. You now have a ride or crash cymbal.

## The basic kit

`examples/08_basic_kit.mmm` plays the kick, snare, clap and both hats together. Its `dsp` function shows the pattern that every kit in this tutorial follows: read the hits, call the voices, mix.

```rust
fn dsp(){
    let step = step16(104, 0.56)
    let tk = tick(step)
    let ch = hit(hat_pat, step, tk)
    let k = kick(hit(kick_pat, step, tk), 50, 180, 0.22, 0.5)
    let s = snare(hit(snare_pat, step, tk), 185, 0.7, 0.11)
    let c = clap(hit(clap_pat, step, tk), 0.09)
    let h = closed_hat(ch, 0.03) + open_hat(hit(open_pat, step, tk), ch, 0.3)
    let centre = k * 0.8 + s * 0.6
    let left = tanh(centre + c * 0.7 + h * 0.2)
    let right = tanh(centre + c * 0.5 + h * 0.35)
    (left, right)
}
```

Two things about the mix carry through every kit that follows:

- **Stereo placement.** Sending a sound at equal level to left and right puts it in the centre of the stereo image. Kick and snare stay centred so the low end and backbeat anchor the mix, while tipping the balance slightly puts the clap a little to the left (`0.7` vs `0.5`) and the hats a little to the right (`0.2` vs `0.35`), giving the higher sounds room around each other.
- **Headroom and clipping.** Audio hardware expects samples between -1 and 1; anything past that gets sliced flat (**hard clipping**), which adds harsh, jagged distortion. Because mixing is just addition, voices that each stay safely below 1 can add up past it when they land on the same step (for example on step 12 here, where the snare, clap and hat all hit together). Passing the sum through `tanh` compresses loud peaks smoothly towards ±1 instead of cutting them off flat, acting as a simple soft limiter.

## What you learned

- Metallic sounds come from many unrelated frequencies, and a few square waves are a cheap source of them.
- Filtering decides which part of that mass you hear.
- Open and closed hats are one source with two envelopes, tied together by the choke.

Next: [the TR-808](05-tr808.md).
