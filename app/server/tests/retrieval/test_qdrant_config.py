import pytest
from rahbar.config import load_qdrant_settings


def test_remote_credentials_remain_bound_to_configured_https_host(tmp_path, monkeypatch):
    monkeypatch.setenv('RAHBAR_QDRANT_URL','https://cluster.example')
    monkeypatch.setenv('RAHBAR_QDRANT_API_KEY','secret-fixture')
    assert 'secret-fixture' not in repr(load_qdrant_settings(tmp_path))
    assert load_qdrant_settings(tmp_path,'https://cluster.example/').url == 'https://cluster.example/'
    with pytest.raises(ValueError,match='override'):
        load_qdrant_settings(tmp_path,'https://different.example')
    monkeypatch.setenv('RAHBAR_QDRANT_URL','http://cluster.example')
    with pytest.raises(ValueError,match='HTTPS'):
        load_qdrant_settings(tmp_path)


@pytest.mark.parametrize('url',['https://user:password@cluster.example','https://cluster.example?key=secret'])
def test_credentials_are_not_accepted_inside_endpoint_urls(tmp_path,monkeypatch,url):
    monkeypatch.setenv('RAHBAR_QDRANT_URL',url)
    monkeypatch.setenv('RAHBAR_QDRANT_API_KEY','fixture')
    with pytest.raises(ValueError,match='endpoint'):
        load_qdrant_settings(tmp_path)
