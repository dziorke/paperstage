---
name: make-paper-video
description: Make narrated videos out of paper with paperstage - Shorts, Reels, TikToks and wide videos with cut-out cards, photos, documents and titles on a lit 3D stage, camera moves, word-by-word captions, voice and sound - as MP4, and revise them from the person's feedback. Use when someone asks to make, film, animate or edit a paper-style video, an explainer, a story or a mystery short, or to change a film made this way ("at 0:05 the note covers the photo").
---

# Make a paper video

Films are Python scripts that paperstage renders. The full instructions are in one file, `AGENTS.md` in the
paperstage folder. Read it before you do anything else and follow it.

- paperstage folder: not recorded
- Python: not recorded

If the two lines above say "not recorded", or the folder does not exist:

1. Look for it: `python -c "import paperstage; print(paperstage.__file__)"`. `AGENTS.md` is one folder above the
   printed package folder. If you are inside the repository, it is in the root.
2. If it is not installed, tell the person that it needs Python 3.13, ffmpeg, a graphics card with OpenGL 3.3 and about
   350 MB of disk space, and ask before you install it. The steps are in the README of
   https://github.com/dziorke/paperstage.
3. Then run `python -m paperstage.install_skill` with its Python. It records both places here.

Use the recorded Python for every command, and write films into the person's folder, not into the repository.
