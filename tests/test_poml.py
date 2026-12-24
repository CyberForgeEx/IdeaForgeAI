import json
import pytest

import app as appmod


class FakeResponse:
    def __init__(self, payload=None, content=b'{}'):
        self._payload = payload
        self._content = content

    def raise_for_status(self):
        return None

    @property
    def content(self):
        return self._content

    def json(self):
        if self._payload is None:
            raise ValueError('no JSON')
        return self._payload


def groq_response(content):
    return FakeResponse({'choices': [{'message': {'content': content}}]})


@pytest.mark.parametrize('raw,expected', [
    ('```json\n{"a": 1}\n```', '{"a": 1}'),
    ('```\n{"a": 1}\n```', '{"a": 1}'),
    ('Here you go:\n```json\n{"a": 1}\n```\nThanks!', '{"a": 1}'),
    ('```JSON\n{"a": 1}\n```', '{"a": 1}'),
    ('Sure! {"a": 1}', '{"a": 1}'),
    ('Prefix {"outer": {"inner": 2}} suffix', '{"outer": {"inner": 2}}'),
    ('```python\nprint(1)\n```\n{"a": 1}', '{"a": 1}'),
])
def test_extract_json_from_response(raw, expected):
    assert json.loads(appmod.extract_json_from_response(raw)) == json.loads(expected)


def test_extract_json_non_string_returns_empty():
    assert appmod.extract_json_from_response(None) == ''


def test_extract_groq_message_content_shapes():
    assert appmod.extract_groq_message_content(groq_response(' hi ')) == 'hi'
    assert appmod.extract_groq_message_content(FakeResponse({'choices': []})) is None
    assert appmod.extract_groq_message_content(FakeResponse({})) is None
    assert appmod.extract_groq_message_content(FakeResponse({'choices': [{'message': {'content': None}}]})) is None
    assert appmod.extract_groq_message_content(FakeResponse(None)) is None


def test_generate_poml_with_ai_success(monkeypatch):
    payload = {'application': {'name': 'Demo'}, 'tasks': [{'id': 't1', 'prompt': 'Build API'}]}
    monkeypatch.setattr(appmod.requests, 'post', lambda *a, **k: groq_response(json.dumps(payload)))
    assert appmod.generate_poml_with_ai('idea') == payload


def test_generate_poml_with_ai_rejects_non_dict(monkeypatch):
    monkeypatch.setattr(appmod.requests, 'post', lambda *a, **k: groq_response('[1, 2, 3]'))
    assert 'error' in appmod.generate_poml_with_ai('idea')


def test_generate_poml_with_ai_rejects_empty_response(monkeypatch):
    monkeypatch.setattr(appmod.requests, 'post', lambda *a, **k: FakeResponse({'choices': []}, content=b''))
    result = appmod.generate_poml_with_ai('idea')
    assert result == {'error': 'Empty response from API'}


def test_generate_poml_with_ai_handles_bad_json(monkeypatch):
    monkeypatch.setattr(appmod.requests, 'post', lambda *a, **k: groq_response('not json at all'))
    result = appmod.generate_poml_with_ai('idea')
    assert result == {'error': 'Invalid POML response from AI'}


def test_generate_poml_with_ai_handles_request_error(monkeypatch):
    def raise_error(*a, **k):
        raise appmod.requests.exceptions.RequestException('network down')

    monkeypatch.setattr(appmod.requests, 'post', raise_error)
    result = appmod.generate_poml_with_ai('idea')
    assert 'API request failed' in result['error']


def test_evaluate_idea_with_ai_normalizes(monkeypatch):
    raw = {
        'innovation': {'score': 12, 'analysis': 'strong'},
        'feasibility': {'score': 6, 'analysis': 'fine'},
        'not_a_factor': {'score': 5, 'analysis': 'drop me'},
    }
    monkeypatch.setattr(appmod.requests, 'post', lambda *a, **k: groq_response(json.dumps(raw)))
    result = appmod.evaluate_idea_with_ai('idea')
    assert set(result) == {'innovation', 'feasibility'}
    assert result['innovation']['score'] == 10
    assert result['feasibility']['score'] == 6


def test_failed_poml_is_not_persisted(client, monkeypatch):
    appmod.GROQ_API_KEY = 'test-key'
    monkeypatch.setattr(appmod, 'validate_idea_with_ai', lambda t, d: {'is_valid': True, 'reason': '', 'suggestions': []})
    monkeypatch.setattr(appmod, 'evaluate_idea_with_ai', lambda d: {
        'innovation': {'score': 8, 'analysis': 'good'},
        'feasibility': {'score': 7, 'analysis': 'good'},
    })
    monkeypatch.setattr(appmod, 'generate_poml_with_ai', lambda d: {'error': 'Invalid POML response from AI'})

    from conftest import VALID_DESCRIPTION, VALID_TITLE, authed_client, get_csrf_token
    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post(
        '/evaluate',
        data={'csrf_token': token, 'title': VALID_TITLE, 'idea_description': VALID_DESCRIPTION},
    )
    assert res.status_code == 302
    conn = appmod.get_db_connection()
    row = conn.execute('SELECT poml_data, overall_score FROM ideas').fetchone()
    conn.close()
    assert row['poml_data'] is None
    assert row['overall_score'] == 7.5
    view = client.get('/idea/1')
    assert b'View POML' not in view.data
    assert b'POML generation failed' in view.data
