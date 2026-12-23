# Polliword

Play it at **https://jnewbery.github.io/polliword/**

A daily word puzzle: trace words along the stems of a lily pond until every letter has turned into a polliwog. There's
a new puzzle each day, plus as many random ones as you like.

## How to play

- Trace words of four or more letters along the stems, using each letter at most once per word. Drag, tap letter by
  letter (tap the last one again to submit), or type and press Enter.
- When you've found every word that uses a letter, it turns into a polliwog. Stems disappear once no remaining word
  needs them.
- Find every word to clear the pond. The longest earns the star, and valid but obscure words count as bonuses.
- Once the pond is clear, tap groups of two or more matching polliwogs to pop them.

## How it's served

GitHub Pages publishes the `docs/` folder of the `main` branch (Settings → Pages → Branch: `main`, folder: `/docs`).
Pushing to `main` updates the live site within a minute or two. Only files inside `docs/` are published, so rebuild
before pushing if you've changed `template.html`.

## Running it locally

The whole game is one file, `docs/index.html`, with the word lists built in. Open it in any browser; it doesn't need a
server or a network connection.

The puzzle is set by the end of the URL: `#2026-12-23` for a date, or `#r42` for a random puzzle. The same ending always
gives the same puzzle.

## Making changes

Edit `template.html`, not `docs/index.html`, which is generated. Then rebuild with [uv](https://docs.astral.sh/uv/):

```sh
uv run build.py
```

This downloads the word lists, so it needs a network connection.

Changing the puzzle generator or the common word list changes the puzzle for every date, including any already in
progress.

## Tests

The tests play the built game in a headless browser, so rebuild before running them:

```sh
uvx playwright install chromium  # first time only
uv run test/test_polliword.py
```

## Word lists

The words come from [wordlist-english](https://www.npmjs.com/package/wordlist-english) (based on SCOWL) and
[an-array-of-english-words](https://www.npmjs.com/package/an-array-of-english-words), sorted into common and bonus words
using frequencies from [wordfreq](https://github.com/rspeer/wordfreq) (data licensed CC BY-SA 4.0).
