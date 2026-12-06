from rahbar.retrieval.dedup import critical_signature, exact_deduplicate, near_duplicate_candidates


def test_exact_merge_keeps_provenance_and_case_sensitive_units():
    rows = [dict(passage_id='a', canonical_text='Use 12 mA.', provenance=['one']),
            dict(passage_id='b', canonical_text='Use  12 mA.', provenance=['two']),
            dict(passage_id='c', canonical_text='Use 12 MA.', provenance=['three'])]
    result, aliases = exact_deduplicate(rows)
    assert len(result) == 2
    assert aliases == {'b': 'a'}
    assert result[0]['provenance'] == ['one', 'two']
    assert rows[0]['provenance'] == ['one']
    assert not result[0]['publication_eligible']
    assert critical_signature('Do not use 12 mA.') != critical_signature('Use 12 MA.')


def test_near_match_detail_changes_are_quarantined_but_contexts_not_merged():
    base = ' '.join('word'+str(i) for i in range(100))
    rows = [dict(passage_id='a', canonical_text=base+' Rated 12V.', topics=['A']),
            dict(passage_id='b', canonical_text=base+' Rated 24V.', topics=['A']),
            dict(passage_id='c', canonical_text=base+' Rated 48V.', topics=['B'])]
    report = near_duplicate_candidates(rows)
    assert len(report['pairs']) == 1
    assert report['pairs'][0]['disposition'] == 'quarantine_detail_mismatch'


def test_urls_are_not_numeric_technical_specifications():
    assert critical_signature('Use 12V. https://example.com/video?id=123') == critical_signature(
        'Use 12V. https://example.com/video?id=456')


def test_excerpt_boundary_differences_are_not_factual_conflicts():
    from rahbar.retrieval.dedup import boundary_only_difference
    assert boundary_only_difference('Use 12V. Then measure 3 points.', 'Use 12V.')
    assert boundary_only_difference('Earlier steps. Use 12V.', 'Use 12V. Later steps.')
    assert not boundary_only_difference('Use 12V.', 'Use 24V.')
    assert not boundary_only_difference('Do not use 24V.', 'Do use 24V.')
