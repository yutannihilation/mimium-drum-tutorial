# 2. The kick

The thump from chapter 1 has the right pitch and no punch. This chapter adds the three things that turn it into a kick drum: a pitch that falls, a click at the front, and a little saturation. Play `examples/04_kick.mmm` while you read. It cycles through three bars, one per stage, so you can hear each addition.

<div class="mimium-example" data-file="04_kick.mmm"></div>

## What a kick drum does

When a beater strikes a bass drum head, three things happen within a tenth of a second:

1. The beater's impact makes a short, bright **click**.
2. The head is stretched tight by the blow, so for an instant it vibrates at a higher pitch. As it relaxes, the **pitch falls** to the drum's resting note.
3. The head keeps vibrating at that low note while the sound **dies away**.

A synthesized kick is those three events, each with its own envelope.

![Signal flow: a pitch envelope drives a sine oscillator, which is multiplied by an amp envelope. White noise goes through a high-pass filter and is multiplied by a click envelope. The two are added, then pass through overdrive](img/02-flow-kick.png)

*Where this chapter is heading. The top row is the body, the bottom row the click.*

## Stage 1: the thump

This is where chapter 1 left off, a 50 Hz sine wave with a volume envelope:

```rust
fn kick_thump(x){
    let trig = x > 0
    let t = since(trig)
    sine(phase(50, trig)) * decay(t, 0.2)
}
```

It is all body. On small speakers it nearly disappears, because there is nothing in it above 50 Hz for them to reproduce.

## Stage 2: the pitch sweep

Make the frequency itself follow an envelope. It starts high and decays towards the resting pitch:

```rust
fn kick_sweep(x){
    let trig = x > 0
    let t = since(trig)
    let freq = 50 + 180 * decay(t, 0.03)
    sine(phase(freq, trig)) * decay(t, 0.2)
}
```

At the instant of the hit, `decay` is 1 and the frequency is 50 + 180 = 230 Hz. Thirty milliseconds later the extra 180 Hz has shrunk to 37% of itself, and after 150 ms the oscillator is at 50 Hz for practical purposes.

This one line is most of what makes a kick sound like a kick. The fast drop is heard as impact more than as a change of note, and because the first few cycles are at 100 to 200 Hz, the drum is now audible on speakers that cannot reach 50 Hz.

The pitch envelope has two controls, and they do different jobs:

| Change | You hear |
|---|---|
| More depth (`180` towards `400`) | A harder, more aggressive attack |
| Less depth (`180` towards `40`) | A soft, deep, subby kick |
| Shorter time (`0.03` towards `0.008`) | A tight "tick" at the front |
| Longer time (`0.03` towards `0.1`) | An audible downward "pew", the disco tom and laser sound |

## Stage 3: click and saturation

The finished voice lives in `examples/basickit.mmm`:

```rust
pub fn kick(x, tune, sweep, time, click){
    let trig = x > 0
    let vel = latch(x, trig)
    let t = since(trig)
    let freq = tune + sweep * decay(t, 0.03)
    let body = sine(phase(freq, trig)) * decay(t, time)
    let beater = hp1(white!(), 1500) * decay(t, 0.004) * click
    overdrive(body + beater, 1.5) * 0.9 * vel
}
```

Two lines are new.

**The beater** is a burst of noise lasting a few milliseconds. `white!()` comes from mimium's `noise` library and produces a random value between -1 and 1 on every sample: white noise, a hiss containing all frequencies equally. `hp1` is a gentle high-pass filter from the toolkit that removes the part of the noise below 1500 Hz, leaving only the bright part. Its envelope has a `time` of 4 ms, so it is gone before you can hear it as hiss. What remains is a tick that tells the ear exactly when the drum was struck.

**Overdrive** bends the waveform:

```rust
pub fn overdrive(x, amount){
    tanh(x * amount) / tanh(amount)
}
```

`tanh` is a soft clipper. Small values pass through almost unchanged and large values are squeezed towards 1. A sine wave pushed into it comes out with flatter peaks, which adds harmonics above the fundamental. A kick with harmonics is louder to the ear at the same peak level, and it carries on small speakers. The division by `tanh(amount)` makes a full-scale input come out at full scale whatever the amount, so the peaks do not move when you turn the knob. Everything below the peaks is lifted towards them, so the sound does get denser and louder to the ear.

![Left: output against input for no overdrive (a straight line) and for amounts 1.5 and 5 (increasingly S-shaped curves). Right: a sine wave whose peaks get flatter as the amount rises](img/02-overdrive.png)

*Left: the curve itself. The steeper it is through the middle, the more quiet parts are lifted. Right: what that does to a sine wave. At 5 it is most of the way to a square wave.*

Because the sum of body and beater goes into the overdrive together, the two are pressed into one sound instead of sitting side by side.

![Waveforms of the three kick stages over 150 milliseconds, and their measured pitch. Stage 1 is an evenly spaced sine. Stages 2 and 3 start with tightly packed cycles that spread out, and their pitch falls from about 200 hertz to 50](img/02-kick-stages.png)

*The three stages of `04_kick.mmm`. You can read the pitch sweep straight off the waveform: the cycles of stages 2 and 3 start narrow and widen. In stage 3 the fuzz on the first cycle is the beater.*

## The knobs

`dsp` in `04_kick.mmm` calls the finished kick like this:

```rust
    let c = kick(x, 50, 180, 0.2, 0.5)
```

| Argument | Value here | Try |
|---|---|---|
| `tune` | 50 Hz | 40 for a deep sub kick, 65 for a tight, knocking one |
| `sweep` | 180 Hz | 60 for soft, 400 for hard |
| `time` | 0.2 s | 0.08 for a short punch, 0.6 for a long boom |
| `click` | 0.5 | 0 for a pillowy kick, 1 for a clicky one |

## The pattern at the end of the bar

The pattern in this example has one quieter note:

```rust
let pattern = [1, 0, 0, 0,  1, 0, 0, 0,  1, 0, 0, 0,  1, 0, 0.6, 0]
```

The 0.6 lands while the previous kick is still ringing. Because `phase` resets on every trigger, the waveform jumps from wherever it was back to zero. With a short kick you will not notice. With `time` at 0.6 you may hear a small tick on that note. Drum machines differ in how they handle this, and it is part of each one's character. Chapter 5 shows a kind of oscillator that never has to jump.

## What you learned

- A falling pitch envelope is what turns a tone into an impact.
- A few milliseconds of filtered noise marks the attack.
- Soft clipping adds harmonics and makes a low sound audible everywhere.

Next: [snare and clap](03-snare-and-clap.md).
