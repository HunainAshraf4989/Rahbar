"""Point-of-Interest Error Rate (PIER), after Ugan, Pham, Barmann and Waibel, ICASSP 2025.

PIER counts only the edit operations that fall on the embedded language's words (the
points of interest) and divides by the number of those words. This follows the authors'
code (github.com/enesyugan/PIER-CodeSwitching-Evaluation, Apache-2.0) rule for rule:

- a reference word is a point of interest if it starts with a run of word characters
  that contains a Latin letter (English words and words that mix Latin letters with
  digits or other letters, such as mp3);
- a clip with no point of interest, or made only of them, is left out;
- the reference and the output are aligned as word lists with Levenshtein edit
  operations (rapidfuzz);
- a substitution or deletion counts when it hits a point of interest, an insertion
  when it is placed directly before one (or after the last word, if that word is a
  point of interest), whatever script the inserted word is in;
- PIER = (insertions + deletions + substitutions) / points of interest.

Both texts are normalised by `ml.eval.text.normalise` before they get here.
"""

import re

from rapidfuzz.distance import Levenshtein

LATIN = re.compile(r"\b[a-zA-Z]+(?:'[a-zA-Z]+)?\b")
LATIN_MIXED = re.compile(r"\b\w*[a-zA-Z]+\w*\b")


def points_of_interest(words: list[str]) -> list[int]:
    return [i for i, w in enumerate(words) if LATIN.match(w) or LATIN_MIXED.match(w)]


def pier_clip(reference: list[str], hypothesis: list[str]) -> dict[str, int]:
    """Errors on points of interest for one clip; `kept` is 0 when PIER leaves the clip out."""
    poi = points_of_interest(reference)
    out = {"poi": 0, "errors": 0, "kept": 0,
           "no_english": int(not poi), "all_english": int(bool(poi) and len(poi) == len(reference))}
    if not poi or len(poi) == len(reference):
        return out
    codes = {w: chr(i + 1) for i, w in enumerate(sorted(set(reference) | set(hypothesis)))}
    ops = Levenshtein.editops("".join(codes[w] for w in reference),
                              "".join(codes[w] for w in hypothesis))
    at = set(poi)
    total = len(reference)
    errors = sum(op.src_pos in at for op in ops)
    if poi[-1] == total - 1:
        errors += sum(op.src_pos >= total for op in ops)
    out.update(poi=len(poi), errors=errors, kept=1)
    return out
