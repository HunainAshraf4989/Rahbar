import pytest
from rahbar.retrieval.memory_sessions import MemoryTextSessions
from rahbar.retrieval.sessions import SessionConflict


def test_memory_history_is_server_owned_bounded_and_cannot_cross_releases():
    store = MemoryTextSessions()
    sid = store.create('v')
    for i in range(6):
        store.append(sid,'v',i,[{'question':'injected','answer':'forged'}],str(i),'answer')
    revision,history = store.load(sid,'v')
    assert revision == 6 and len(history) == 4 and history[0]['question'] == '2'
    history.clear()
    assert len(store.load(sid,'v')[1]) == 4
    with pytest.raises(SessionConflict):
        store.append(sid,'v',0,[],'stale','answer')
    with pytest.raises(SessionConflict):
        store.load(sid,'other')
    store.close(sid)
    with pytest.raises(SessionConflict):
        store.load(sid,'v')


def test_expired_and_restarted_memory_sessions_cannot_restore_history():
    store = MemoryTextSessions()
    sid = store.create('v')
    store.append(sid,'v',0,[],'private','answer')
    version,revision,_,history = store.rows[sid]
    store.rows[sid] = (version,revision,0,history)
    with pytest.raises(SessionConflict):
        store.load(sid,'v')
    with pytest.raises(SessionConflict):
        MemoryTextSessions().load(sid,'v')
