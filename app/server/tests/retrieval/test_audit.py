from copy import deepcopy

from rahbar.retrieval.audit import audit
from rahbar.retrieval.corpus import digest


def test_triage_flags_variants_without_approving_or_mutating():
    def row(text):
        return dict(passage_id=digest(text), canonical_text=text, review_status='draft',
                    publication_eligible=False, provenance=[dict(source_hash='known',
                    source_url='https://example.com/source', location='file/qa_pairs/0')], unit_ids=['u'])
    rows = [row('What is a relay? A switch.'), row('What is a relay? A controlled switch.')]
    before = deepcopy(rows)
    result = audit(rows, [{'sha256': 'known'}])
    assert result['summary']['question_variant_groups'] == 1
    assert all(item['flags'] == ['same_question_different_passages'] for item in result['queue'])
    assert rows == before


def test_triage_detects_missing_provenance_and_corruption():
    result = audit([dict(passage_id='wrong', canonical_text='[Music] subscribe to this channel')], [])
    assert set(result['queue'][0]['flags']) == {
        'content_hash_mismatch', 'missing_provenance', 'missing_external_source_url',
        'unmapped', 'caption_or_promotion_marker'}


def test_system_promptly_is_not_a_prompt_injection_marker():
    text = 'Address the headlight system promptly.'
    result = audit([dict(passage_id=digest(text), canonical_text=text)], [])
    assert 'instruction_marker' not in result['queue'][0]['flags']
