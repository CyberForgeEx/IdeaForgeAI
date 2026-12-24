import app as appmod
from conftest import (
    GOOD_EVALUATION,
    VALID_DESCRIPTION,
    VALID_TITLE,
    authed_client,
    get_csrf_token,
    login,
    register,
)


def test_post_register_without_csrf_rejected(client):
    res = client.post('/register', data={
        'username': 'nocsrf', 'email': 'nocsrf@example.com',
        'password': 'password123', 'confirm_password': 'password123',
    })
    assert res.status_code == 400


def test_post_login_without_csrf_rejected(client):
    res = client.post('/login', data={'username': 'x', 'password': 'y'})
    assert res.status_code == 400


def test_post_evaluate_without_csrf_rejected(client):
    authed_client(client)
    res = client.post('/evaluate', data={'title': VALID_TITLE, 'idea_description': VALID_DESCRIPTION})
    assert res.status_code == 400


def test_favorite_without_csrf_returns_json_400(client):
    authed_client(client)
    idea_id = appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    res = client.post(f'/idea/{idea_id}/favorite')
    assert res.status_code == 400
    assert res.get_json() == {'success': False, 'message': 'CSRF token missing or invalid'}


def test_favorite_with_wrong_csrf_token(client):
    authed_client(client)
    idea_id = appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    res = client.post(f'/idea/{idea_id}/favorite', headers={'X-CSRFToken': 'wrong-token'})
    assert res.status_code == 400


def test_pages_include_csrf_meta(client):
    for path in ('/', '/login', '/register'):
        res = client.get(path)
        assert b'name="csrf-token"' in res.data


def test_forms_include_csrf_hidden_input(client):
    assert b'name="csrf_token"' in client.get('/login').data
    assert b'name="csrf_token"' in client.get('/register').data
    authed_client(client)
    assert b'name="csrf_token"' in client.get('/evaluate').data


def test_secret_key_is_not_hardcoded_default():
    assert appmod.app.secret_key != 'fallback-secret-for-dev'
    assert appmod.app.secret_key
    with open('app.py', encoding='utf-8') as handle:
        source = handle.read()
    assert 'fallback-secret-for-dev' not in source


def test_session_cookie_flags():
    assert appmod.app.config['SESSION_COOKIE_HTTPONLY'] is True
    assert appmod.app.config['SESSION_COOKIE_SAMESITE'] == 'Lax'


def test_debug_not_hardcoded_in_source():
    with open('app.py', encoding='utf-8') as handle:
        source = handle.read()
    assert 'debug=True' not in source
    assert 'FLASK_DEBUG' in source


def test_stored_xss_payloads_are_escaped(client, monkeypatch):
    appmod.GROQ_API_KEY = 'test-key'
    payload_title = '<script>alert(1)</script>'
    monkeypatch.setattr(appmod, 'validate_idea_with_ai', lambda t, d: {'is_valid': True, 'reason': '', 'suggestions': []})
    monkeypatch.setattr(appmod, 'evaluate_idea_with_ai', lambda d: {
        'innovation': {'score': 8, 'analysis': '<img src=x onerror=alert(1)>'},
        'feasibility': {'score': 7, 'analysis': 'ok'},
    })
    monkeypatch.setattr(appmod, 'generate_poml_with_ai', lambda d: {
        'application': {'name': '<script>alert(2)</script>'}, 'tasks': [],
    })
    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post('/evaluate', data={
        'csrf_token': token,
        'title': payload_title,
        'idea_description': 'A <script>alert(3)</script> software platform built with python that uses machine learning for analytics dashboards and automation for business teams.',
    })
    assert res.status_code == 302
    for path in ('/idea/1', '/poml/1', '/dashboard', '/ideas', '/statistics'):
        body = client.get(path).get_data(as_text=True)
        assert '<script>alert(1)</script>' not in body, path
        assert '<script>alert(2)</script>' not in body, path
        assert '<img src=x onerror=alert(1)>' not in body, path


def test_register_unicode_username_rejected(client):
    res = register(client, username='\u00e9\u4e2d\u6587')
    assert res.status_code == 200
    assert 'Username may only contain' in res.get_data(as_text=True)


def test_register_rejects_xss_username(client):
    res = register(client, username='<script>x</script>')
    assert res.status_code == 200
    assert 'Username may only contain' in res.get_data(as_text=True)


def test_innerhtml_not_used_in_templates():
    import glob
    for path in glob.glob('templates/*.html'):
        with open(path, encoding='utf-8') as handle:
            source = handle.read()
        assert '.innerHTML' not in source, path
        assert '|safe' not in source, path
