# Sound

[Back to the overview](README.md). **We measured none of this.** It is collected guidance, read as search summaries. Treat the figures as starting points and use your ears.

## Layers

Documentary-style videos typically combine narration, a quiet bed of music or drone, ambience, and effects such as whooshes and low hits, with silence used on purpose. *One creator's opinion* ([a forum discussion](https://www.reddit.com/r/audioengineering/comments/3eqs59/help_request_im_mixing_a_short_documentary_what/)). The exact mixes of the well-known channels are unconfirmed.

## Levels

| What | Starting point | Label |
|---|---|---|
| Music under a voice | 18 to 25 dB below the voice peaks, a little louder in gaps | one creator's opinion ([guide](https://www.speaksay.com/blog/background-music-voiceover-mixing-guide-2026)) |
| Ducking | 12 to 18 dB, fast attack (10 to 30 ms), slow release (400 to 800 ms) | one creator's opinion ([guide](https://voicefinder.io/en/blog/audio-ducking)) |
| Final loudness for YouTube | about -14 LUFS integrated, -1 dBTP peak | one creator's opinion ([guide](https://audio.rswaver.com/blog/youtube-loudness-standards.html)) |

YouTube's help pages give no fixed loudness target ([reported here](https://winberg.ie/tools/youtube-loudness/)); -14 is industry consensus. We aim for about -14 LUFS.

## Where to get sounds

Licences change, so read the current text. *Published data* unless noted.

| Source | Note |
|---|---|
| [YouTube Audio Library](https://support.google.com/youtube/answer/3376882?hl=en) | filter for tracks that need no attribution |
| [Sonniss GDC bundles](https://sonniss.com/gdc-bundle-license/) | commercial use without attribution; no reselling and no AI training |
| [Freesound](https://freesound.org/docs/api/resources_apiv2.html), CC0 filter | user uploads, so check who uploaded |
| Pixabay | keep the licence certificate for each track ([why](https://playhousesound.com/how-to-clear-a-youtube-content-id-claim-with-a-pixabay-license-certificate/), *one creator's opinion*) |
| [BBC Sound Effects](https://sound-effects.bbcrewind.co.uk/faqs) | its free licence does not cover monetised videos |

**Free does not mean claim-free.** Content ID can still flag CC0 or Pixabay audio when somebody else has registered it. *One creator's opinion* ([Freesound forum](https://freesound.org/forum/legal-help-and-attribution-questions/40999/)).

## Making your own

Wind and room tone can be generated from filtered noise, for instance with [ffmpeg's noise source](https://ffmpeg.org/doxygen/4.4/asrc__anoisesrc_8c_source.html). This avoids licence questions about the sample itself.

## Unproven

- We have no test showing that any music or effect choice changes how long people watch.
- Automatic music selection by audio analysis appears in our notes as an idea; we have no result for it.
