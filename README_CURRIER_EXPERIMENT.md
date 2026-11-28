# Currier Transliteration Experiment

This experiment applies the language-identification tools to Currier transliteration of the Voynich Manuscript.

## What we did

We processed the Currier transliteration by removing transcription annotations and converting word-boundary markers into spaces. We then compared the resulting text with seven Judaic language models:

- Babylonian Talmud
- Biblical Hebrew
- Jerusalem Talmud
- Later Hebrew
- Rabbinic Hebrew
- Targum Aramaic
- Zohar Aramaic

This is a language-identification experiment, not a complete decipherment of the Voynich Manuscript.

## Methods

`unigram` compares the overall character-frequency distributions.

`pattern` compares repeated-letter patterns within words.

`langid_lmopt.pl` searches for a character substitution that gives the Currier text the highest bigram language-model score for each candidate language.

## How to run

Process the Currier data:

```bash
python data/preprocessing/process_currier.py
```

Run character-frequency identification:

```bash
perl -I. langid_probdist.pl \
  -c 'data/processed_data/processed_currier.json' \
  -p 'judaic_languages/*.tra' \
  -d unigram
```

Run word-pattern identification:

```bash
perl -I. langid_probdist.pl \
  -c 'data/processed_data/processed_currier.json' \
  -p 'judaic_languages/*.tra' \
  -d pattern
```

Run language-model optimization:

```bash
perl -I. langid_lmopt.pl \
  -c 'data/processed_data/processed_currier.json' \
  -p 'judaic_languages/*.tra' \
  -r 20 -i 5 -f 10 -b 10
```

## Results

Rankings from highest-ranked to lowest-ranked candidate:

| Rank | Unigram | Pattern | LM optimization |
|---:|---|---|---|
| 1 | Babylonian Talmud | Zohar Aramaic | Zohar Aramaic |
| 2 | Jerusalem Talmud | Later Hebrew | Later Hebrew |
| 3 | Targum Aramaic | Targum Aramaic | Targum Aramaic |
| 4 | Zohar Aramaic | Jerusalem Talmud | Jerusalem Talmud |
| 5 | Biblical Hebrew | Rabbinic Hebrew | Babylonian Talmud |
| 6 | Rabbinic Hebrew | Babylonian Talmud | Biblical Hebrew |
| 7 | Later Hebrew | Biblical Hebrew | Rabbinic Hebrew |

## Interpretation

The pattern and LM-optimization methods both ranked Zohar Aramaic first. The unigram method ranked Babylonian Talmud first. Biblical Hebrew was not ranked first by any method.

Because the Currier text has no confirmed source language, the automatic accuracy reported by the Perl scripts should be ignored. These results show how the methods rank the candidate models; they do not establish that the Voynich Manuscript is written in Aramaic, Hebrew, or any other language.
