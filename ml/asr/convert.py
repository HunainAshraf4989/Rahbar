"""Convert a Devanagari-plus-Latin transcript into Urdu script plus Latin.

This builds the proposal's default STT from saved outputs: the Hindi-English model
Trelis/whisper-hinglish-preview followed by the team's two-stage converter (version 1,
the configuration measured in the proposal). It writes a new system next to the old one,
so both can be scored:

    python -m ml.asr.convert --root DATA --name hinglish-trelis-fb --out hinglish-trelis-fb-conv

1. Aksharamukha maps every Devanagari span to Urdu script; Latin words are not touched.
2. A lexicon layer repairs the spelling of each Urdu-script word, in this order: override
   table, word already in the lexicon, same word after folding letters of one sound family,
   then the closest word within two edits.

The lexicon is built from the training split only (`split == "train"` in the corpus
manifest), so no benchmark text reaches it. The tables below are version 1 exactly as
validated, including three known defects of its family table; they are not tuned here.

Version 1.1 differs from the validated pipeline in one respect: apostrophes are deleted
instead of turned into spaces, so an English word like "don't" stays one word, as in the
scorer. The first run split such words, which cost the baseline a few English words.
"""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from importlib import metadata
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from ml.asr.data import read_jsonl

ARABIC_RANGE = r"؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿"
DEVA_RANGE = r"ऀ-ॿ"
FOLD = {
    "ي": "ی", "ى": "ی", "ك": "ک", "ة": "ہ",
    "ه": "ہ", "ۃ": "ہ", "أ": "ا", "إ": "ا",
    "ؤ": "و", "ئ": "ی",
}
DIACRITICS = re.compile(r"[ً-ْٰٕٖٔ-ٟؐ-ؚ]")
URDU_MARKS = re.compile(r"[ً-ٰٟؐ-ؚۖ-ۭ]")
ZERO_WIDTH = re.compile(r"[​-‏‪-‮⁦-⁩﻿]")
PUNCT = re.compile(
    r"[،؛؟۔٫٬\.,!?;:\"'`´“”‘’…"
    r"\(\)\[\]\{\}<>/\\|@#$%^&*_+=~—–\-]")
AR_DIGITS = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
FA_DIGITS = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}
FILLERS = {"ہمم", "ہممم", "ہمممم", "امم", "اممم", "اہم", "اہمم", "ہہ", "ہمہم",
           "hmm", "hmmm", "hm", "mmm", "mm", "uh", "uhh", "um", "umm", "uhm", "erm", "er"}
UR_RE = re.compile(f"[{ARABIC_RANGE}]")
EN_RE = re.compile(r"[A-Za-z]")
DEVA_RE = re.compile(f"[{DEVA_RANGE}]")

# Version 1 tables, as validated (20 clips, WER 0.359 to 0.234). Known defects, kept so the
# measured configuration is the one that runs: lam and meem share one family key, heh
# doaachashmee ends up in the beh family, and cheh folds with zay.
FAMILY_GROUPS = [
    ("زذضظجچ", "z"), ("سصث", "s"), ("تطٹ", "t"), ("ہحھ", "h"), ("کقگ", "k"),
    ("اآعءؤئ", "a"), ("یے", "y"), ("و", "w"), ("نں", "n"), ("پف", "p"), ("خغ", "g"),
    ("دڈذ", "d"), ("رڑ", "r"), ("لم", "lm"), ("بھ", "b"),
]
OVERRIDES = {
    "وو": "وہ", "یے": "یہ", "ک": "کہ", "ہءآ": "ہوا", "ہئے": "ہوئے", "ہیے": "ہوئے",
    "نا": "نہ", "انکی": "ان کی", "جنکو": "جن کو", "انمیں": "ان میں", "بیہد": "بے حد",
    "اسکے": "اس کے", "اسکی": "اس کی", "آپکا": "آپ کا", "میننے": "میں نے",
    "کیونک": "کیونکہ", "تاک": "تاکہ", "بلک": "بلکہ", "اسکا": "اس کا",
    "کھولکر": "کھول کر", "پڑھکر": "پڑھ کر",
}
VERSION = "1.1"


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def clean(text: str) -> str:
    """The team's scoring normaliser: Unicode, letter variants, marks, digits, punctuation, fillers."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = ZERO_WIDTH.sub("", text)
    text = "".join(FOLD.get(ch, ch) for ch in text)
    text = DIACRITICS.sub("", text)
    text = text.translate(AR_DIGITS).translate(FA_DIGITS)
    text = text.replace("'", "").replace("’", "")  # as the scorer does: don't stays one word
    text = PUNCT.sub(" ", text)
    return " ".join(t for t in collapse(text).split() if t.lower() not in FILLERS)


def tag_lang(token: str) -> str:
    if UR_RE.search(token):
        return "UR"
    if DEVA_RE.search(token):
        return "DEVA"
    if EN_RE.search(token):
        return "EN"
    return "NUM" if token.isdigit() else "OTHER"


def clean_urdu(text: str) -> str:
    text = URDU_MARKS.sub("", unicodedata.normalize("NFC", text or ""))
    return collapse("".join(FOLD.get(ch, ch) for ch in text))


def map_deva_spans(text: str, to_urdu: Callable[[str], str | None]) -> str:
    """Map each Devanagari span to Urdu, keeping the spaces where the script changes."""
    def replace(match: re.Match) -> str:
        out = to_urdu(match.group(0))
        return clean_urdu(out) if out else match.group(0)

    return collapse(re.sub(rf"[{DEVA_RANGE}]+(?:\s+[{DEVA_RANGE}]+)*", replace, text or ""))


def aksharamukha_to_urdu() -> Callable[[str], str | None]:
    from aksharamukha import transliterate

    def to_urdu(text: str) -> str | None:
        try:
            return transliterate.process("Devanagari", "Urdu", text)
        except Exception:
            return None

    return to_urdu


def build_lexicon(texts: Iterable[str]) -> Counter:
    lexicon: Counter = Counter()
    for text in texts:
        lexicon.update(w for w in clean(text).split() if tag_lang(w) == "UR")
    return lexicon


class UrduSpelling:
    """Per-word decision: override, else non-Urdu passes, else lexicon hit, else family fold, else fuzzy."""

    def __init__(self, lexicon: Counter) -> None:
        table = {ch: key for group, key in FAMILY_GROUPS for ch in group}  # later groups win
        self.fold = lambda w: "".join(table.get(c, c) for c in w)
        self.lexicon = lexicon
        self.folded = {w: self.fold(w) for w in lexicon}
        self.by_fold: dict[str, list[tuple[int, str]]] = defaultdict(list)
        self.by_prefix: dict[str, list[str]] = defaultdict(list)
        for w, n in lexicon.items():
            self.by_fold[self.folded[w]].append((n, w))
            self.by_prefix[self.folded[w][:2]].append(w)
        for key in self.by_fold:
            self.by_fold[key].sort(reverse=True)
        self.stats: Counter = Counter()

    def word(self, w: str) -> list[str]:
        if w in OVERRIDES:
            self.stats["override"] += 1
            return OVERRIDES[w].split()
        if tag_lang(w) != "UR":
            self.stats["not_urdu"] += 1
            return [w]
        if w in self.lexicon:
            self.stats["in_lexicon"] += 1
            return [w]
        folded = self.fold(w)
        if folded in self.by_fold:
            self.stats["family_fold"] += 1
            return [self.by_fold[folded][0][1]]
        near = [(self.lexicon[c], c) for c in self.by_prefix.get(folded[:2], [])
                if abs(len(c) - len(w)) <= 2 and Levenshtein.distance(c, w) <= 2]
        if near:
            self.stats["fuzzy"] += 1
            return [max(near)[1]]
        self.stats["unresolved"] += 1
        return [w]

    def __call__(self, text: str) -> str:
        return " ".join(out for w in clean(text).split() for out in self.word(w))


def convert_text(text: str, spelling: UrduSpelling, to_urdu: Callable[[str], str | None]) -> str:
    return spelling(map_deva_spans(text, to_urdu))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--split", default="test")
    p.add_argument("--name", required=True, help="saved system to convert")
    p.add_argument("--out", required=True, help="name of the converted system")
    args = p.parse_args()

    folder = args.root / "hyps" / args.split
    source, target = folder / f"{args.name}.jsonl", folder / f"{args.out}.jsonl"
    if target.exists():
        raise SystemExit(f"{target} exists; remove it to convert again")
    settings = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))
    train = [r["text"] for r in read_jsonl(args.root / "manifests" / "corpus.jsonl")
             if r.get("split") == "train" and r.get("text")]
    lexicon = build_lexicon(train)
    print(f"lexicon: {len(lexicon)} Urdu words from {len(train)} training transcripts")
    spelling, to_urdu = UrduSpelling(lexicon), aksharamukha_to_urdu()

    rows = read_jsonl(source)
    with target.open("w", encoding="utf-8") as sink:
        for row in rows:
            sink.write(json.dumps({**row, "raw_text": row["text"],
                                   "text": convert_text(row["text"], spelling, to_urdu)},
                                  ensure_ascii=False) + "\n")
    settings["model"] = f"{settings['model']} + Devanagari-to-Urdu converter v{VERSION}"
    settings["postprocess"] = {
        "converter": f"v{VERSION}", "aksharamukha": metadata.version("aksharamukha"),
        "lexicon": {"split": "train", "transcripts": len(train), "words": len(lexicon)},
        "decisions": dict(spelling.stats)}
    target.with_suffix(".json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    print(f"wrote {target} ({len(rows)} clips); decisions: {dict(spelling.stats)}")


if __name__ == "__main__":
    main()
