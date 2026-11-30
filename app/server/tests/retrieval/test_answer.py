import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from rahbar.retrieval.answer import AnswerService, QueryPlan, retrieval_queries
from test_orchestration import Router, answered, passage


def test_supplied_source_requires_provenance_not_expert_review():
    candidate = passage()
    router = Router([answered()])
    result = asyncio.run(AnswerService(router,lambda q,k:[candidate]).answer('relay?',[]))
    assert result.outcome == 'answered' and len(router.calls) == 1
    assert candidate['review_status'] == 'draft'


@pytest.mark.parametrize('changes', [{'provenance':[]},{'review_status':'withheld'},
                                     {'exclusion_reason':'malformed'}])
def test_excluded_sources_are_not_sent_to_answering_model(changes):
    router = Router([dict(outcome='refused')])
    result = asyncio.run(AnswerService(router,lambda q,k:[dict(passage(),**changes)]).answer('q',[]))
    assert result.outcome == 'refused' and router.calls[0][1]['passages'] == []


def test_reviewed_policy_is_optional_and_still_filters_draft_sources():
    router = Router([dict(outcome='refused')])
    asyncio.run(AnswerService(router,lambda q,k:[passage()],content_policy='reviewed').answer('q',[]))
    assert router.calls[0][1]['passages'] == []


def test_prepared_policy_uses_one_answering_call_without_manual_review():
    row = dict(passage(), canonical_text='What is a relay? A relay is a switch.',unit_ids=['u'],review_flags=[])
    router = Router([answered()])
    result = asyncio.run(AnswerService(router,lambda q,k:[row],allow_prepared=True).answer('q',[]))
    assert result.outcome == 'answered' and len(router.calls) == 1


# Historical planner remains callable only for offline ablations, never by answer().
class PlanningRouter:
    def __init__(self, data):
        self.data, self.payload = data, None
    async def generate(self, instruction, payload, schema):
        self.payload = payload
        return SimpleNamespace(data=self.data,model='fixture')


def test_offline_planner_bounds_history_and_forces_ambiguous_referents():
    router = PlanningRouter(dict(standalone='relay',reference_candidates=['relay','fuse']))
    history = [dict(question=str(i),answer='components') for i in range(6)]
    search = Mock()
    plan,_ = asyncio.run(AnswerService(router,search).plan('it?',history))
    assert plan.clarification and router.payload['history'] == history[-4:]
    search.assert_not_called()


def test_offline_planner_rejects_devanagari():
    with pytest.raises(ValueError,match='Devanagari'):
        asyncio.run(AnswerService(PlanningRouter(dict(standalone='Relay के function')),Mock()).plan('q',[]))


def test_offline_query_selection_preserves_facets_and_self_contained_questions():
    plan = QueryPlan(uses_history=True,standalone='relay versus fuse',subquestions=['relay','fuse','relay'])
    assert retrieval_queries('them?',plan,has_history=True) == ['relay','fuse','relay versus fuse']
    plan.uses_history = False
    assert retrieval_queries('new topic',plan,has_history=True)[-1] == 'new topic'
    plan.clarification = 'Which one?'
    assert not retrieval_queries('it?',plan,has_history=True)
