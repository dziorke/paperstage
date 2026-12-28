# Pace and voice

[Back to the overview](README.md).

## How fast narrators talk

*Measured by us* from YouTube caption files of videos 10 to 50 minutes long with over 300,000 views: 177 videos from 16 channels. Words per minute (WPM) is counted over speech time, leaving out silent gaps longer than five seconds.

| Sample | Videos / channels | Median WPM | Middle half |
|---|---|---:|---|
| Creator documentaries | 16 / 12 | 166.8 | 155.4 to 183.8 |
| Broadcast documentaries | 161 / 4 | 147.2 | 144.1 to 151.6 |

- The broadcast group is mostly one long-running series, and its captions include interviews.
- The first 30 seconds were **not** faster. For creators the hook ran a median of 9.7 WPM slower than the middle third; only 6 of 16 were faster.
- Our one long video ran at about 135 WPM and eight of our Shorts at a median of 132.
- Numbers written out in our scripts can count as more words than digits in captions, so the comparison is not exact.

We could not collect competitor Shorts captions (the server rate-limited us), so **we have no measured target for Shorts**. We moved our Shorts to 150 to 160 WPM anyway (*our impression*), and for long videos the recommendation from this count was about 165.

## Choosing a voice model

- In December 2026, Fish Audio's Drama 3 ranked first among open-weight models on the [Artificial Analysis Speech Arena](https://artificialanalysis.ai/text-to-speech/leaderboard/controlled-voice). *Published data*; rankings change quickly and we saw them in search summaries.
- It is large. We run a compressed (Q4) community version on the CPU. Whether that compression costs quality is **unconfirmed**.
- Read the model's licence yourself before earning money with it.

## Choosing a voice to clone

- We use a donated voice from [Kyutai's tts-voices](https://huggingface.co/datasets/kyutai/tts-voices). Its donations folder is CC0 and was given with consent to cloning. *Published data.*
- LibriVox recordings are public domain, but that [is not consent to clone the reader](https://www.voiceproductions.com/en/news/ai-voices-are-built-on-stolen-data). Sets derived from it, such as [LibriTTS-R](http://www.openslr.org/141/), carry the same question. *One creator's opinion* on the ethics and legal risk.
- Some well-known sets forbid commercial use, for example [EARS](https://huggingface.co/datasets/philgzl/ears) and [Expresso](https://huggingface.co/datasets/ylacombe/expresso). *Published data.*
- Cloning from a synthetic clip can copy and amplify its artefacts. Use a clean recording of a real person. *One creator's opinion* ([XportStudio](https://xportstudio.com/blog/seed-vc-vs-rvc)).

## Our chain

All *our impression*: chosen by ear, with no blind listening test.

1. Generate with the same reference voice and seed every time. Long scripts are generated line by line so that one bad line can be redone.
2. Blend in restored high frequencies from VoiceFixer around 6.8 to 8.1 kHz, then light EQ and compression.
3. Shorten pauses (to 0.42 s between sentences and at most 0.15 s inside them, before the speed-up).
4. Speed up with ffmpeg, de-ess, normalise loudness.
5. Measure the WPM of the finished file for each new voice or story, since the raw rate varies by about 5 WPM either way.

Line-by-line generation is our practical compromise. Research cited in our notes says generating the [whole script at once](https://arxiv.org/abs/2206.14643) gives a more natural overall melody.

## Unproven

- That post-processing (room tone, EQ, reverb) makes synthetic speech measurably more natural: we found no controlled study that isolates it.
- That a faster read keeps more of our viewers.
