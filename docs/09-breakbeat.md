# 9. A breakbeat and its ghost notes

The patterns so far have been a bar or two long, with every hit on the clock's steps, and how hard a drum was hit changed little except how loud it was. That is how a drum machine plays. A drummer plays quiet notes between the loud ones, lands some of them a little late, and does not repeat the same bar four times.

The clearest example is a **breakbeat**: a few bars in the middle of a record where the band stops and the drummer carries on alone. One of the most sampled is the Amen break, four bars lasting seven seconds, played by Gregory Coleman on the Winstons' "Amen, Brother" in 1969 ([Wikipedia](https://en.wikipedia.org/wiki/Amen_break)). Sampled, sped up and cut into pieces, it became the basis of the rhythms of jungle and drum and bass.

This chapter builds a break of that kind and makes it behave like a recording. [Chapter 10](10-jungle.md) cuts it up.

The code is in `examples/breakkit.mmm`. Play `examples/15_ghost_notes.mmm` and `examples/16_break.mmm`.

## Ghost notes

A **ghost note** is a note played very quietly between the main ones, usually on the snare drum ([Wikipedia](https://en.wikipedia.org/wiki/Ghost_note)). You are not meant to pick it out. It fills the space between the backbeats, and the groove sounds busier and looser without sounding louder.

`examples/15_ghost_notes.mmm` plays one snare line four ways, two bars each:

```rust
let kick_pat  = [1, 0, 0, 0,  0, 0, 0, 0,  0, 0, 1, 0,  0, 0, 0, 0]
let back_pat  = [0, 0, 0, 0,  1, 0, 0, 0,  0, 0, 0, 0,  1, 0, 0, 0]
let ghost_pat = [0, 0, 0, 0,  0, 0, 0, 1,  0, 1, 0, 0,  0, 0, 0, 1]
```

```rust
    // Part 0: the backbeat alone.
    // Part 1: the notes in between, hit as hard as the backbeat.
    // Part 2: the same notes as ghosts, at a third of the force.
    // Part 3: the ghosts a little late, and a flam on the backbeat.
```

Part 1 is what happens if you add the extra notes at full strength: the backbeat disappears into a row of equal hits. Part 2 is the same rhythm with the extra notes at 0.3, and the backbeat is back.

## A soft hit is a different sound

In most of the earlier voices velocity was a volume control: the voice multiplied its output by `vel`. Turn a recording of a hard snare hit down to a third and it still sounds like a hard hit, far away. A real drum struck softly changes character. The stick barely moves the head, so the pitch does not bend, the snare wires hardly rattle, and the sound is dull and short.

```rust
pub fn brk_snare(x, speed){
    let trig = x > 0
    let vel = latch(x, trig)
    let sp = held(speed, trig)
    let t = since(trig) * sp
    let hard = vel * vel
    let bend = 1 + 0.3 * hard * decay(t, 0.01)
    let head = sine(phase(205 * bend * sp, trig)) * decay(t, 0.06)
             + sine(phase(338 * bend * sp, trig)) * decay(t, 0.035) * 0.6
    let wires = highpass(white!(), 1500 * sp, 0.7) * decay(t, 0.04 + 0.08 * vel)
    let mixed = head * 0.4 + wires * (0.3 + 0.3 * hard)
    lowpass(mixed, min((3000 + 8000 * hard) * sp, 20000), 0.7) * vel
}
```

Ignore `speed` and `sp` for now. They are explained below, and at 1 they do nothing.

The structure is the snare from chapter 3: two sine waves for the head, filtered noise for the wires. What is new is that `vel` reaches into four places besides the final level:

- `hard` is the velocity squared, so it falls away faster than the velocity does. At a velocity of 0.3 it is 0.09.
- The pitch bend is scaled by `hard`. A soft hit has almost none.
- The wires' share of the mix and their decay time both shrink with the velocity.
- A low-pass filter over the whole drum opens with `hard`: 11 kHz for a full hit, under 4 kHz for a ghost. The `min` keeps it below half the sample rate when the drum is played very fast.

![Two waveforms and a spectrum plot. The full hit is large and noisy. The ghost note is small, smooth and shorter. In the spectra both have peaks near 200 and 340 hertz, and above 1 kilohertz the ghost note lies far below the full hit](img/09-ghost.png)

*`brk_snare` at velocity 1 and at 0.3. Velocity alone would put the ghost note 10 dB below the full hit everywhere. Around the head's 200 Hz tone it is 10 dB down. Above 1 kHz it is 24 dB down: the tone of the drum survives and the crack does not.*

Measured on the rendered output, 46% of the full hit's energy lies above 2 kHz. For the ghost note it is 3%.

## Between the steps

A hit is a pulse, one sample wide. A pulse can be delayed like any other signal, and delaying it moves the hit off the grid:

```rust
pub fn nudge(x, secs){
    delay(48000, x, max(round(secs * samplerate), 1))
}
```

`delay` is built into mimium. Its arguments are the size of its memory in samples, the signal, and how many samples ago to read, here rounded to a whole number. Asking it for zero samples ago returns the oldest sample it holds, not the newest, which is why `nudge` never asks for less than 1.

Part 3 of `15_ghost_notes.mmm` plays the ghost notes 12 ms late. At this tempo a step is 150 ms long, so the notes are still clearly "on" their steps. They just drag a little, the way a relaxed hand does.

```rust
    let ghosts = nudge(hit(ghost_pat, step, tk) * force, lag)
```

The other ornament in part 3 is a **flam**: two strokes almost together, a quiet grace note and then the main one ([Wikipedia](https://en.wikipedia.org/wiki/Drum_rudiment)).

```rust
pub fn flam(x, gap){
    x * 0.3 + nudge(x, gap)
}
```

The pulse is used twice, once at 0.3 of its height where it was written and once at full height `gap` seconds later. Adding two pulse signals gives a signal with both pulses in it, and the snare voice plays each one as it arrives.

![Two rows of hit pulses over one bar. In the first, five pulses stand exactly on steps 4, 7, 9, 12 and 15. In the second, the small pulses stand slightly after steps 7, 9 and 15, and steps 4 and 12 each have a small pulse followed closely by a tall one](img/09-feel.png)

*The snare's hit signal in parts 2 and 3, read from the running program.*

A flam here places the main stroke after the step. A drummer does it the other way round, with the grace note early and the main stroke on the beat. At 25 ms the difference is a matter of feel.

## More than one bar

`hit` wraps around at the length of its pattern, whatever that is, so a longer phrase needs nothing new. Write 64 numbers and you have four bars:

```rust
let snare_bars = [0, 0, 0, 0,  1, 0, 0, 0.3,  0, 0.3, 0, 0,  1, 0, 0, 0.3,
                  0, 0, 0, 0,  1, 0, 0, 0.3,  0, 0.3, 0, 0,  1, 0, 0, 0.3,
                  0, 0, 0, 0,  1, 0, 0, 0.3,  0, 0.3, 0, 0,  0, 0, 1, 0,
                  0, 0.3, 0, 0,  0, 0, 1, 0,  0, 0.3, 0, 0,  0, 0, 1, 0]
```

One row is one bar. The first two are the same. In the third the second backbeat arrives two steps late. The fourth is different again.

That shape follows Wikipedia's description of the Amen break: two bars of the same beat, a delayed snare in the third, and in the fourth an empty first beat, a syncopated pattern and an early crash. The fourth bar here drops only its opening kick. The exact steps, and all the velocities, were chosen for this tutorial. They are not a transcription of the record.

![A grid of four bars with rows for kick, snare, ride and crash. The kick and snare patterns of bars one and two are identical. In bar three the last snare moves later. Bar four starts without a kick and has a crash in its second half](img/09-break.png)

*The whole break, read from `breakkit.mmm`. Positions are numbered from 0 to 63, and chapter 10 uses those numbers.*

Three of the four bars are nearly alike, and that is the point of a four-bar phrase. The ear learns the bar, and then the changes in bars three and four mean something.

## A kit that plays like a record

A break is one recording. The kick, the snare and the cymbal were captured together on one tape, and a sampler that plays the tape faster raises the pitch of all of them and shortens all of them, by the same amount. To cut the break up convincingly in chapter 10, the kit has to behave that way too.

First, the whole break becomes one function of a position:

```rust
pub fn break_loop(pos, tk, speed){
    let k = brk_kick(hit(kick_bars, pos, tk), speed)
    let s = brk_snare(hit(snare_bars, pos, tk), speed)
    let r = brk_ride(hit(ride_bars, pos, tk), speed)
    let c = brk_crash(hit(crash_bars, pos, tk), speed)
    k * 0.8 + s * 0.7 + r * 0.25 + c * 0.3
}
```

Give it the step counter as `pos` and it plays the four bars in order. Nothing says it has to be given the step counter, and chapter 10 depends on that.

Second, every voice takes `speed`, and uses it in two places:

```rust
pub fn brk_kick(x, speed){
    let trig = x > 0
    let vel = latch(x, trig)
    let sp = held(speed, trig)
    let t = since(trig) * sp
    let freq = (62 + 120 * decay(t, 0.014)) * sp
    let body = sine(phase(freq, trig)) * decay(t, 0.05)
    let slap = lowpass(white!(), 2500 * sp, 0.7) * decay(t, 0.006)
    overdrive(body + slap * 0.5, 1.5) * vel
}
```

- `let t = since(trig) * sp` makes the voice's own clock run fast. Every envelope in the voice is a function of `t`, so every envelope is over sooner.
- Every frequency, including the filter's, is multiplied by `sp`.

Those two changes together are what playing a tape faster does.

`sp` is not quite `speed`:

```rust
fn held(speed:float, trig){
    let s = latch(speed, trig)
    min(if (s > 0) s else speed, 3)
}
```

It is the speed as it was when the drum was struck, so a drum that is still ringing does not change pitch when the next step asks for a different speed. The last line covers two edges. Before the first hit `latch` has nothing to hold and returns 0, and a filter asked for a cutoff of 0 Hz fills its memory with nonsense: the first hit would come out as a loud click. And a filter asked for more than half the sample rate fails altogether, so the speed stops at 3.

![Two waveforms of a kick drum on the same time axis. The second has the same shape as the first, compressed in time](img/09-speed.png)

*One kick at `speed` 1 and 1.2. Measured: the resting pitch rises from 62 to 75 Hz, and the time to fall 20 dB below the peak drops from 138 to 116 ms. Both are a factor of 1.2.*

The other voices, `brk_ride` and `brk_crash`, are built on the six square waves of chapter 4, with the same two changes.

## Dust

One more function makes the kit sound like one recording, not four clean voices:

```rust
pub fn dusty(sig){
    crush(overdrive(sig, 2), 12)
}
```

`overdrive` on the sum pushes the drums into each other, as chapter 8 did on its master bus. `crush` from chapter 6 then stores the result in 12 bits, 4095 levels, which is the resolution of the Akai S900 sampler ([Wikipedia](https://en.wikipedia.org/wiki/Akai_S900)). At 12 bits the effect is slight: a little grain on the cymbal tails. Try 8.

## The break

`examples/16_break.mmm` is short, because the work is in the module:

```rust
let bpm = 137
let speed = bpm / 137

fn dsp(){
    let step = step16(bpm, 0.5)
    let out = dusty(break_loop(step, tick(step), speed)) * 0.8
    (out, out)
}
```

Four bars at 137 BPM last seven seconds, the length of the original. `speed` is tied to the tempo: this is a record, and the only way to make a record faster is to turn it faster.

Change `bpm` to 165 and listen. The tempo rises, and with it the pitch of every drum, by a factor of 1.2, a little over three semitones. The break gets smaller, harder and more urgent. That sound, a funk drummer at the wrong speed, is where the next chapter starts.

## Things to try

- In `15_ghost_notes.mmm`, change the `0.3` in `force` to `0.15`, then to `0.6`. Find the point where the ghost notes stop being felt and start being heard.
- Change `lag` from `0.012` to `0.03`. The ghost notes stop sounding relaxed and start sounding wrong.
- In `breakkit.mmm`, replace `let hard = vel * vel` with `let hard = 1`. Every snare hit now has the tone of a full one. Listen to what the ghost notes turn into.
- In `16_break.mmm`, set `speed` to `1` while `bpm` is 165. The tempo is fast and the drums are at their original pitch, which is what a sampler's time-stretch function tries to give you.
- Edit bar four of `snare_bars` and `kick_bars`. The last bar of a phrase is where a drummer plays a fill.

Next: [jungle](10-jungle.md).
