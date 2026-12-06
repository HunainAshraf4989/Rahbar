import re

import pytest
from rahbar.retrieval.chunking import chunk_record, clean_noise


class Tokenizer:
    def num_special_tokens_to_add(self, pair=False):
        return 2

    def __call__(self, text, add_special_tokens=True, **kwargs):
        spans = [(m.start(), m.end()) for m in re.finditer(r'\S+', text)]
        return dict(input_ids=list(range(len(spans) + (2 if add_special_tokens else 0))),
                    offset_mapping=spans)


def record(text):
    return dict(passage_id='parent', canonical_text=text, topics=['Relays'],
                provenance=[dict(location='source/qa_pairs/0')], review_status='draft')


def test_long_answer_windows_repeat_context_and_preserve_all_tokens():
    text = 'What does it do? ' + ' '.join(f'word{i}' for i in range(90))
    rows, decision = chunk_record(record(text), Tokenizer(), target=32, overlap=4)
    assert len(rows) > 1
    assert decision['disposition'] == 'chunked'
    covered = set()
    for index, row in enumerate(rows):
        assert row['canonical_text'].startswith('Source topic: Relays\nWhat does it do?\n')
        assert len(Tokenizer()(row['canonical_text'])['input_ids']) <= 32
        covered.update(range(row['body_token_start'], row['body_token_end']))
        if index:
            assert rows[index-1]['body_token_end'] - row['body_token_start'] == 4
        assert not row['publication_eligible']
    assert covered == set(range(90))


def test_cleanup_preserves_negation_and_specs_and_flags_known_risks():
    text, changes = clean_noise('[Music] Do not use 24V. Please like and subscribe. Use 12V.')
    assert text == 'Do not use 24V. Use 12V.'
    assert len(changes) == 2
    rows, decision = chunk_record(record('A fuse melts at a predetermined current threshold.'), Tokenizer())
    assert not rows
    assert decision['review_flags'] == ['oversimplified_fuse_trip_claim']
    rows, decision = chunk_record(record('The circuit uses the yellow wire.'), Tokenizer())
    assert not rows
    assert decision['review_flags'] == ['unresolved_circuit_context']


def test_short_qa_stays_whole_and_invalid_overlap_rejected():
    rows, _ = chunk_record(record('What is a relay? A switch.'), Tokenizer())
    assert len(rows) == 1
    assert 'What is a relay?\nA switch.' in rows[0]['canonical_text']
    with pytest.raises(ValueError):
        chunk_record(record('text'), Tokenizer(), target=32, overlap=16)


def test_answer_variants_are_withheld_without_claiming_factual_resolution():
    from rahbar.retrieval.chunking import flag_answer_variants
    first = record('What is the rating? It is 12V.')
    second = dict(record('What is the rating? It is 24V.'), passage_id='other')
    separate = dict(record('What is the rating? It is 48V.'), passage_id='separate', topics=['Different vehicle'])
    rows = flag_answer_variants([first, second, separate])
    assert all(r['review_flags'] == ['unresolved_answer_variants'] for r in rows[:2])
    assert rows[2]['review_flags'] == []
    assert 'review_flags' not in first
    assert chunk_record(rows[0], Tokenizer())[0] == []


def test_evidence_backed_exclusion_is_not_a_silent_correction():
    from rahbar.retrieval.chunking import apply_content_decisions
    original = record('A supplied technical claim.')
    decision = dict(passage_id='parent', disposition='exclude_incorrect',
                    reason='Claim contradicted by authoritative reference',
                    source_reference='fixture manual section 2', reviewer_type='AI')
    excluded = apply_content_decisions([original], [decision])[0]
    assert excluded['canonical_text'] == original['canonical_text']
    assert chunk_record(excluded, Tokenizer())[0] == []
    with pytest.raises(ValueError):
        apply_content_decisions([original], [dict(decision, source_reference='')])


def test_promotion_cleanup_does_not_remove_part_of_a_sentence():
    text = 'Please subscribe to our channel if the example helped.'
    assert clean_noise(text) == (text, [])


def test_source_download_errors_are_not_teaching_content():
    rows, decision = chunk_record(record('Error: Could not retrieve a transcript for the video.'), Tokenizer())
    assert rows == []
    assert 'source_acquisition_error' in decision['review_flags']


def test_generated_qa_about_download_errors_is_also_excluded():
    rows, decision = chunk_record(record('What is the purpose of youtube_transcript_api? It retrieves transcripts.'), Tokenizer())
    assert rows == []
    assert 'source_acquisition_error' in decision['review_flags']
