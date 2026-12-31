# 10. Jungle

[Jungle](https://en.wikipedia.org/wiki/Jungle_music) is built by speeding up sampled breakbeats, especially the [Amen break](https://en.wikipedia.org/wiki/Amen_break), and re-sequencing their pieces into new rhythms, typically around 160 to 175 BPM (with later [drum and bass](https://en.wikipedia.org/wiki/Drum_and_bass) pushing even faster). This chapter uses 165 BPM.

Almost everything here is sequencing. The sounds are the break kit from [chapter 9](09-breakbeat.md), and the question is which part of the break plays when. There are three answers, in order of how much control you give away: write the order by hand, let chance choose within limits, and mangle the audio after it is played.

The new tools are in `examples/jungle.mmm`. Play `examples/17_chop.mmm`, `examples/18_chance.mmm` and `examples/19_jungle.mmm`.

## Chopping is choosing a position

A producer with a sampler cuts the break into slices and triggers them from a keyboard or a sequencer in a new order. Chapter 9 ended with the break as a function of a position:

```rust
pub fn break_loop(pos, tk, speed){
```

Play it with `pos` equal to the step counter and you hear the break. Play it with any other number and you hear the part of the break that lives at that number. So a chop is a pattern like any other, except that it holds positions.

From `examples/17_chop.mmm`:

```rust
let order = [ 0,  1,  2,  3,   4,  5,  6,  7,   8,  9, 10, 11,  12, 13, 14, 15,
              0,  1,  2,  3,   4,  5,  6,  7,   0,  1,  2,  3,   4,  5,  4,  4,
             32, 33, 34, 35,  36, 37, 10, 11,  10, 11, 36, 37,  46, 47, 46, 46,
             50, 51, 50, 51,   4,  5, 54, 55,  12, 12, 12, 12,  58, 59, 60, 61]
```

One row is one bar of the result, and each number is a position on the record, from the grid at the end of chapter 9.

- **Bar 1** counts from 0 to 15: the record as it is.
- **Bar 2** plays the first half of bar 1, starts it again, and ends on position 4, the first snare, three times in four steps.
- **Bar 3** starts with the first six steps of the record's third bar (32 to 37), then plays the kick pair (10, 11) twice, a snare (36, 37), and the late snare (46) three times in four steps.
- **Bar 4** opens with the record's last-bar kicks (50, 51) twice, and has four steps in a row that all play position 12.

Consecutive numbers play a stretch of the original break, a jump makes a cut, and a repeated number creates a stutter.

The one line that does the chopping:

```rust
    let out = dusty(break_loop(order[i], tk, speed)) * 0.8
```

There is one difference from a sampler worth knowing about. A slice of a recording contains whatever was ringing at that moment, such as the tail of a cymbal struck a step earlier. Because this break is triggered from patterns, a position with no hit written on it is silent, and a drum that is ringing when the position jumps keeps ringing. The rhythm is the same, though the cuts sound cleaner than sliced tape.

## Rolls

Chapter 8's `retrig` turned one hit into several. Here it is applied one stage earlier, to the clock:

```rust
    let tk = retrig(tick(step), rolls[i], bpm)
```

`tick(step)` fires once at the start of each step. After `retrig`, it fires `rolls[i]` times, evenly spread through the step, and each time it does, `break_loop` strikes whatever is at the current position again. A slice with a snare on it becomes two or three snares inside one 16th note, which is what a sampler's retrigger does.

```rust
let rolls = [1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 1, 1,
             1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 2, 2,
             1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 1, 3,
             1, 1, 1, 1,  1, 1, 1, 1,  1, 1, 2, 2,  1, 1, 1, 1]
```

## Pitch

Each slice can also be played at its own speed. `tune` is written in semitones, which are easier to think in than ratios:

```rust
    let speed = bpm / 137 * 2 ^ (tune[i] / 12)
```

`bpm / 137` is the speed that the tempo alone demands, from chapter 9. `2 ^ (n / 12)` is the ratio for `n` semitones: 12 semitones double the speed, and -12 halve it. The kit stops at three times the record's speed, which at this tempo is just under 16 semitones up. Because every voice holds its speed from the moment it is struck, a pitched slice does not drag the neighbouring slices with it.

At the end of bar 2, the two rolled snares are 3 and then 5 semitones up. In bar 4 the four repeats of position 12 climb through 0, 2, 4 and 7 semitones while the last two of them roll.

![Three plots over 64 steps. The top one shows the position played on each step: a diagonal line in bar one, then segments that jump back to earlier positions. Below it, the roll count rises to two and three on a few steps, and the tuning steps up and down on the same steps and a few others](img/10-chop.png)

*The three patterns in `17_chop.mmm`. Where the blue line lies on the grey one, the record is playing straight.*

## Chance, within limits

Writing 64 positions by hand gives exact control and takes time. The other extreme, a random position on every step, gives noise. What works is in between: you decide *where* cuts are allowed, *what* a cut may do, and *how often*, and leave the rest to dice.

### Dice that can be thrown again

Chapter 8's `chance` used `noise()`, which gives a new number on every sample for as long as the program runs. A pattern built on it never comes round again. Jungle needs variation that you can loop, so that a good accident comes back four bars later.

```rust
pub fn rnd(n){
    let v = sin(n * 12.9898 + 4.1) * 43758.5453
    v - floor(v)
}
```

`rnd` has no memory. It takes a number and scrambles it using a standard shader hash: the sine of a large multiple of `n`, scaled up, with the integer part thrown away. What is left is a number between 0 and 1 that looks unrelated to `n`. For `n` = 0, 1, 2, 3, 4, 5, 6 it gives 0.38, 0.35, 0.79, 0.80, 0.65, 0.36, 0.11, and calling it again with the same `n` always gives the same result. The three constants (`12.9898`, `4.1` and `43758.5453`) are arbitrary numbers chosen to scatter nearby inputs cleanly.

So the way to get repeatable chance is to number your decisions. A decision made with `rnd(7)` comes out the same way every time decision 7 comes round.

To turn such a number into a choice from a list:

```rust
pub fn pick(list:[float], r){
    list[floor(r * len(list))]
}
```

Write a value into the list more than once and it becomes more likely.

### The limits

From `examples/18_chance.mmm`:

```rust
// Places on the record where a cut may land. Each one is a kick or a snare.
let starts = [0, 4, 10, 12, 36, 46, 50, 54, 58]
// How likely a cut is, one number per beat of the four-bar phrase.
let wild   = [0, 0, 0, 0.3,  0, 0.2, 0.5, 0.7,  0, 0, 0.3, 0.5,  0.3, 0.6, 0.9, 1]
// What a cut may do besides jumping: repeat inside the step, change pitch.
let sizes  = [1, 1, 1, 2, 2, 3]
let tunes  = [0, 0, 0, -3, 3, 5]
```

Those four lists define the arrangement:

- `starts` keeps every cut on a drum. A jump to a random position would often land on a rest.
- `wild` shapes the phrase. Bar 1 is nearly untouched so the listener hears the break, each bar gets busier towards its end, and the last beat of the phrase is always cut, following the same establish-then-vary structure as chapter 9.
- `sizes` and `tunes` are weighted lists. Half the cuts strike once, and half stay at the original pitch.

### One decision per slice

```rust
    // One decision per 8th note. `key` names the decision: the same key
    // always gives the same dice, so the phrase repeats.
    let slice = floor(i / 2)
    let take = floor(step / 64) % 2
    let key = slice + take * 100

    let cut = rnd(key) < wild[floor(i / 4)]
    let from = if (cut) pick(starts, rnd(key + 1000)) else slice * 2
    let pos = from + i % 2
    let n = if (cut) pick(sizes, rnd(key + 2000)) else 1
    let semis = if (cut) pick(tunes, rnd(key + 3000)) else 0
```

`i` is the step within the phrase, 0 to 63. The phrase is divided into 32 slices of two steps (an 8th note each), and each slice gets one decision. Two steps is long enough to hold a drum and what follows it; deciding on every 16th note would break the rhythm into fragments too short to follow.

`cut` compares the slice's dice with the odds for its beat. If there is no cut, `from` is `slice * 2`, the slice's own place on the record, and the break plays on. If there is a cut, `from` is one of the allowed starts. Either way `pos` adds `i % 2`, so the second step of the slice plays the position after the first.

The decisions about where to jump, how many times to strike, and what pitch each need dice of their own. Adding 1000, 2000 and 3000 to the key gives four unrelated numbers for one slice.

`take` is what makes the phrase come back. It counts phrases and wraps at 2, so the keys of phrase 3 are the keys of phrase 1. You hear two different four-bar phrases alternating, A B A B. Change the `% 2` to `% 4` for four phrases before the repeat, or remove it and the break never plays the same way twice.

![Three plots over 64 steps. The first is a bar chart of the odds of a cut per beat, rising towards the end of each bar and highest in bar four. The second and third show the position played on each step in two different phrases: mostly on the diagonal in bars one and two, with more jumps where the odds are higher](img/10-chance.png)

*The sequence generated by `18_chance.mmm` over four phrases. The first and third phrases are identical, and so are the second and fourth. The cuts fall where `wild` is high.*

Changing the character of the result is now a matter of editing a list. Put `12` into `starts` three more times and the snare takes over. Set all of `wild` to 0.2 for an even, restless break.

## Glitches: working on the sound

Chopping changes what the break is asked to play. A glitch takes the sound that came out and does something to it that no drummer could. Both of these use `delay` as a recording of the last second.

### Stutter

```rust
// While `hold` is on, the last `secs` seconds of sound go round and round.
// `self` is already one sample old, which is why the delay is one shorter.
pub fn stutter(sig:float, hold, secs){
    let past = delay(48000, self, secs * samplerate - 1)
    if (hold) past else sig
}
```

The delay is fed with `self`, the function's own output. While `hold` is off, the output is the input, so the delay simply records what goes by. When `hold` comes on, the output becomes what the output was `secs` ago. That is fed back into the delay, and `secs` later it comes out again, and again. The loop contains the last `secs` of sound before the hold, tails and all.

This is different from a roll. A roll strikes the drum again, and each strike is a fresh hit. A stutter replays a piece of audio, including whatever was already ringing in it, exactly.

If the loop is short enough, the rhythm blurs into a pitch: at 165 BPM a 64th note is 23 ms long, so a loop of that length repeats 44 times a second, which the ear hears as a buzzing low note.

### Rewind

```rust
pub fn rewind(sig, on){
    let back = min(max(round(since(on > mem(on)) * samplerate) * 2, 1), 47999)
    let past = delay(48000, sig, back)
    if (on) past else sig
}
```

`on > mem(on)` is true on the one sample where `on` switches from 0 to 1, so `since` counts time from the moment the effect starts. `back` is twice that time, in samples. Reading a delay at a distance that grows by two samples per sample means reading one sample *earlier* each time: after 10 ms the output is the sound from 10 ms before the effect began, so the sound plays backwards. The clamp at `47999` keeps `back` inside the 48,000-sample (1-second) delay buffer, which limits a single rewind to half a second at 48 kHz.

A drum played backwards is a swell that ends in a click, with the long tail first and the attack last. Placed just before a beat, it pulls the ear into that beat.

### Placing them

`examples/19_jungle.mmm` writes the glitches as one more pattern:

```rust
// Glitches, one number per step: 0 is none, 1 repeats the last 16th note,
// 2 repeats the last 32nd, 3 plays backwards.
let glitch = [0, 0, 0, 0,  0, 0, 0, 0,  0, 0, 0, 0,  0, 0, 0, 0,
              0, 0, 0, 0,  0, 0, 0, 0,  0, 0, 0, 0,  0, 1, 1, 1,
              0, 0, 0, 0,  0, 0, 3, 3,  0, 0, 0, 0,  0, 0, 0, 0,
              0, 0, 0, 0,  0, 0, 0, 0,  0, 0, 0, 0,  0, 1, 1, 2]
```

```rust
    let g = glitch[i]
    let looped = stutter(drums, g == 1 || g == 2, if (g == 2) 7.5 / bpm else 15 / bpm)
    let bus = rewind(looped, g == 3)
```

A 16th note lasts `15 / bpm` seconds, and a 32nd half of that. In both phrases, each stutter begins one step after a drum is struck, so the loop has an attack in it.

![Four waveforms. In the first pair, the output inside a grey area repeats the waveform of the step before the area, and then a shorter piece of it. In the second pair, the output inside the grey area is the mirror image of the input just before the area, growing louder towards the end](img/10-glitch.png)

*The drum bus of `19_jungle.mmm` before and after the glitches. In the lower pair, the snare that was struck at step 36 comes back in reverse: quiet first, and loudest just before step 40.*

## Sub bass

The last ingredient is the simplest sound in the tutorial: a deep sub bass. A sped-up break is small and bright and leaves the bottom of the mix empty, and the plainest thing to put there is a sine wave low enough to be felt more than heard.

```rust
pub fn sub(x, freq:float, time){
    let trig = x > 0
    let vel = latch(x, trig)
    let level = lp1(decay(since(trig), time) * vel, 60)
    overdrive(sine(phase(latch(freq, trig), 0)) * level, 1.5)
}
```

Two details separate it from a kick drum.

- The phase is never reset. Each new note changes the frequency of an oscillator that keeps running, so the waveform has no jump in it where notes meet.
- The envelope passes through `lp1` at 60 Hz. That rounds off the instant rise at the start of a note, which a kick wants and a bass does not. At 44 Hz, a jump in level is a loud click.

The `overdrive` adds a little of the harmonics that let small speakers suggest the note. The pitch is a parameter lock, as in chapter 8:

```rust
    let bx = hit(bass_pat, step, tick(step))
    let bass = sub(bx, bass_note[i], 0.5)
```

The bass reads the real step counter, with the plain `tick`. However the drums are cut, the bass plays its four bars straight, anchoring the busy break with a few long low notes.

## The track

![Signal flow: the step counter passes through chance to give a position, which break_loop plays. The result passes through dusty, then stutter and rewind, and is added to a sub bass driven by its own pattern. The sum passes through glue to the output](img/10-flow-jungle.png)

*`19_jungle.mmm` from clock to output. `17_chop.mmm` has a hand-written `order` in the place of chance, and stops after `dusty`.*

```rust
    let out = glue(bus * 0.7 + bass * 0.5, 0.3, 0.6)
    (tanh(out), tanh(out))
```

`glue` is the compressor from chapter 8. With the bass and the drums through it together, each kick pushes everything else down for a moment.

## Things to try

- In `17_chop.mmm`, replace bar 2 of `order` with sixteen copies of `4`, and bar 2 of `tune` with a rising row from 0 to 15.
- In `18_chance.mmm`, set `starts` to `[4, 12, 36, 46, 54]`, which are all snares.
- Change `let slice = floor(i / 2)` to `floor(i / 4)` and `from + i % 2` to `from + i % 4`, and `slice * 2` to `slice * 4`. Cuts now last a whole beat, and the result sounds closer to an edited drum performance than to a glitch.
- Add a number to `key`, as in `slice + take * 100 + 500`. Every decision changes: a new pair of phrases from the same rules.
- In `19_jungle.mmm`, change `7.5 / bpm` to `1.875 / bpm` for a stutter so short that it turns into a pitch.
- Set the `bpm` of any of them to 137 and hear the chops on the break at its original speed.

Next: [the cheat sheet](11-cheat-sheet.md).
