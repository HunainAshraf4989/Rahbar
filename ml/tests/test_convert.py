from collections import Counter

import pytest

from ml.asr.convert import (
    OVERRIDES,
    UrduSpelling,
    build_lexicon,
    clean,
    convert_text,
    map_deva_spans,
    tag_lang,
)

STUB = {"अच्छा": "اَچھَّا", "यार": "یَار"}


def stub(text: str) -> str:
    return " ".join(STUB.get(w, w) for w in text.split())


def test_devanagari_spans_become_urdu_and_keep_their_neighbours():
    assert map_deva_spans("but then अच्छा यार hamlet की", stub) == "but then اچھا یار hamlet की"
    assert map_deva_spans("about अच्छा", stub) == "about اچھا"
    assert map_deva_spans("", stub) == ""


def test_script_tags():
    assert [tag_lang(w) for w in ("ریلے", "relay", "अच्छा", "85", "-")] == [
        "UR", "EN", "DEVA", "NUM", "OTHER"]


def test_clean_strips_marks_punctuation_and_fillers():
    assert clean("ہمم اچھا، یار۔ Relay!") == "اچھا یار Relay"
    assert clean("كيا") == clean("کیا")
    assert clean("don't stop, it’s fine") == "dont stop its fine"  # English words stay whole


def test_lexicon_holds_only_urdu_words_of_the_texts_it_is_given():
    assert build_lexicon(["یہ relay ہے", "یہ بات ہے 12"]) == Counter({"یہ": 2, "ہے": 2, "بات": 1})


def test_spelling_layer_decisions_in_order():
    spelling = UrduSpelling(Counter({"ضروری": 5, "زروری": 1, "یہ": 3, "کھولنا": 2}))
    assert spelling.word("وو") == ["وہ"]            # override first
    assert spelling.word("relay") == ["relay"]      # Latin is never touched
    assert spelling.word("یہ") == ["یہ"]             # already in the lexicon
    assert spelling.word("جروری") == ["ضروری"]      # same sound family: the most frequent word
    assert spelling.word("کھولنی") == ["کھولنا"]     # within two edits
    assert spelling.word("قلمدان") == ["قلمدان"]     # nothing close: unchanged
    assert spelling.stats == Counter(override=1, not_urdu=1, in_lexicon=1, family_fold=1,
                                     fuzzy=1, unresolved=1)


def test_latin_words_survive_the_whole_pipeline_unchanged():
    spelling = UrduSpelling(Counter({"اچھا": 4}))
    assert convert_text("it's अच्छा battery", spelling, stub) == "its اچھا battery"


def test_override_table_is_the_validated_one():
    assert len(OVERRIDES) == 21


def test_whole_pipeline_with_a_stand_in_for_aksharamukha():
    spelling = UrduSpelling(Counter({"اچھا": 4, "یار": 3}))
    assert convert_text("but then अच्छा यार hamlet", spelling, stub) == "but then اچھا یار hamlet"


def test_aksharamukha_when_installed():
    pytest.importorskip("aksharamukha")
    from ml.asr.convert import aksharamukha_to_urdu

    assert clean(aksharamukha_to_urdu()("अच्छा")) == clean("اچھا")
