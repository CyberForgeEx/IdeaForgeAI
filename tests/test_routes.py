import pytest

import app as appmod
from conftest import (
    GOOD_EVALUATION,
    VALID_DESCRIPTION,
    VALID_TITLE,
    authed_client,
    get_csrf_token,
    login,
    logout,
    register,
)


def test_index_anonymous_renders(client):
    res = client.get('/')
    assert res.status_code == 200
    assert b'Welcome to IDEAFORGE AI' in res.data


def test_login_and_register_pages_render(client):
    for path, marker in (('/login', b'Welcome Back'), ('/register', b'Create Account')):
        res = client.get(path)
        assert res.status_code == 200
        assert marker in res.data


def test_register_valid_redirects_to_dashboard(client):
    res = register(client)
    assert res.status_code == 302
    assert '/dashboard' in res.headers['Location']


@pytest.mark.parametrize(
    'payload,expected_text',
    [
        ({}, 'All fields are required'),
        ({'username': 'ab', 'email': 'a@b.com', 'password': 'password123', 'confirm_password': 'password123'}, 'Username must be between'),
        ({'username': 'bad user!', 'email': 'a@b.com', 'password': 'password123', 'confirm_password': 'password123'}, 'Username may only contain'),
        ({'username': 'validname', 'email': 'not-an-email', 'password': 'password123', 'confirm_password': 'password123'}, 'Please enter a valid email'),
        ({'username': 'validname', 'email': 'a@b.com', 'password': 'short', 'confirm_password': 'short'}, 'Password must be at least'),
        ({'username': 'validname', 'email': 'a@b.com', 'password': 'password123', 'confirm_password': 'password124'}, 'Passwords do not match'),
    ],
)
def test_register_invalid_payloads(client, payload, expected_text):
    token = get_csrf_token(client, '/register')
    data = {'csrf_token': token, **payload}
    res = client.post('/register', data=data)
    assert res.status_code == 200
    assert expected_text in res.get_data(as_text=True)


def test_register_duplicate_username(client):
    register(client, username='dupe', email='dupe@example.com')
    logout(client)
    res = register(client, username='dupe', email='dupe2@example.com')
    assert res.status_code == 302
    assert '/verify-email' in res.headers['Location']
    conn = appmod.get_db_connection()
    count = conn.execute("SELECT COUNT(*) AS c FROM users WHERE username = 'dupe'").fetchone()['c']
    conn.close()
    assert count == 1


def test_login_success_and_failure(client):
    register(client, username='loginuser', email='login@example.com')
    logout(client)
    bad = login(client, username='loginuser', password='wrongpass')
    assert bad.status_code == 200
    assert 'Invalid username or password' in bad.get_data(as_text=True)
    good = login(client, username='loginuser')
    assert good.status_code == 302
    assert '/dashboard' in good.headers['Location']


def test_logout_clears_session(client):
    authed_client(client)
    res = logout(client)
    assert res.status_code == 302
    assert client.get('/dashboard').status_code == 302


def test_protected_routes_redirect_anonymous(client):
    for path in ('/dashboard', '/evaluate', '/ideas', '/favorites', '/statistics', '/idea/1', '/poml/1'):
        res = client.get(path)
        assert res.status_code == 302, path
        assert '/login' in res.headers['Location']


def test_authenticated_get_routes_render(client):
    authed_client(client)
    for path in ('/dashboard', '/evaluate', '/ideas', '/favorites', '/statistics'):
        res = client.get(path)
        assert res.status_code == 200, path
        assert b'<!DOCTYPE html>' in res.data


def test_evaluate_empty_post_flashes(client):
    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post('/evaluate', data={'csrf_token': token, 'title': '', 'idea_description': ''})
    assert res.status_code == 200
    assert 'Both title and description are required' in res.get_data(as_text=True)


def test_evaluate_invalid_idea_rejected_by_validation(client):
    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post(
        '/evaluate',
        data={'csrf_token': token, 'title': 'short', 'idea_description': 'too short'},
    )
    assert res.status_code == 200
    assert 'Title must be at least 10 characters long' in res.get_data(as_text=True)


def test_evaluate_without_api_key_flashes_error(client):
    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post(
        '/evaluate',
        data={'csrf_token': token, 'title': VALID_TITLE, 'idea_description': VALID_DESCRIPTION},
    )
    assert res.status_code == 200
    assert 'Groq API key not configured' in res.get_data(as_text=True)


def test_evaluate_success_flow_saves_idea(client, monkeypatch):
    appmod.GROQ_API_KEY = 'test-key'
    monkeypatch.setattr(appmod, 'validate_idea_with_ai', lambda t, d: {'is_valid': True, 'reason': '', 'suggestions': []})
    monkeypatch.setattr(appmod, 'evaluate_idea_with_ai', lambda d: dict(GOOD_EVALUATION))
    monkeypatch.setattr(appmod, 'generate_poml_with_ai', lambda d: {'application': {'name': 'IdeaForge'}, 'tasks': []})

    authed_client(client)
    token = get_csrf_token(client, '/evaluate')
    res = client.post(
        '/evaluate',
        data={'csrf_token': token, 'title': VALID_TITLE, 'idea_description': VALID_DESCRIPTION},
    )
    assert res.status_code == 302
    assert '/idea/1' in res.headers['Location']

    view = client.get('/idea/1')
    assert view.status_code == 200
    assert VALID_TITLE.encode() in view.data
    assert b'View POML' in view.data

    poml = client.get('/poml/1')
    assert poml.status_code == 200
    assert b'POML Code' in poml.data
    assert b'copy-btn' in poml.data


def test_poml_absent_redirects_to_idea(client):
    authed_client(client)
    idea_id = appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION, None)
    res = client.get(f'/poml/{idea_id}')
    assert res.status_code == 302
    assert f'/idea/{idea_id}' in res.headers['Location']


def test_missing_idea_redirects_to_ideas(client):
    authed_client(client)
    res = client.get('/idea/9999')
    assert res.status_code == 302
    assert '/ideas' in res.headers['Location']


def test_delete_idea_removes_record(client):
    authed_client(client)
    idea_id = appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    token = get_csrf_token(client, '/ideas')
    res = client.post(f'/idea/{idea_id}/delete', data={'csrf_token': token})
    assert res.status_code == 302
    assert appmod.get_idea_by_id(idea_id, 1) is None


def test_favorite_toggle_json(client):
    authed_client(client)
    idea_id = appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    token = get_csrf_token(client, '/ideas')
    res = client.post(f'/idea/{idea_id}/favorite', headers={'X-CSRFToken': token})
    assert res.status_code == 200
    assert res.get_json()['is_favorited'] is True
    res = client.post(f'/idea/{idea_id}/favorite', headers={'X-CSRFToken': token})
    assert res.get_json()['is_favorited'] is False


def test_favorite_missing_idea_returns_404(client):
    authed_client(client)
    token = get_csrf_token(client, '/ideas')
    res = client.post('/idea/999/favorite', headers={'X-CSRFToken': token})
    assert res.status_code == 404


def test_compare_requires_two_ids(client):
    authed_client(client)
    for path in ('/compare', '/compare?ids=1'):
        res = client.get(path)
        assert res.status_code == 302
        assert '/ideas' in res.headers['Location']


def test_compare_valid(client):
    authed_client(client)
    ids = [
        appmod.save_idea_evaluation(1, f'{VALID_TITLE} {i}', VALID_DESCRIPTION, GOOD_EVALUATION)
        for i in range(2)
    ]
    res = client.get(f'/compare?ids={ids[0]}&ids={ids[1]}')
    assert res.status_code == 200
    assert b'Idea Comparison' in res.data
    assert b'Highest Scoring' in res.data


def test_statistics_with_ideas(client):
    authed_client(client)
    appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    res = client.get('/statistics')
    assert res.status_code == 200
    assert b'Analytics Dashboard' in res.data
    assert b'Average Score' in res.data


def test_statistics_with_malformed_evaluation_data(client):
    authed_client(client)
    appmod.save_idea_evaluation(1, VALID_TITLE, VALID_DESCRIPTION, GOOD_EVALUATION)
    idea_id = appmod.save_idea_evaluation(1, 'Broken Idea', VALID_DESCRIPTION, GOOD_EVALUATION)
    conn = appmod.get_db_connection()
    conn.execute(
        'UPDATE ideas SET evaluation_data = ? WHERE id = ?',
        ('{"innovation": "not-a-dict", "feasibility": {"score": "bad"}}', idea_id),
    )
    conn.commit()
    conn.close()
    res = client.get('/statistics')
    assert res.status_code == 200


def test_unknown_route_returns_404_html(client):
    res = client.get('/does-not-exist')
    assert res.status_code == 404
    assert b'Page Not Found' in res.data


def test_invalid_idea_id_returns_404(client):
    res = client.get('/idea/not-an-int')
    assert res.status_code == 404
    assert b'Page Not Found' in res.data


def test_method_not_allowed(client):
    res = client.get('/idea/1/delete')
    assert res.status_code == 405


def test_stale_session_redirects_to_login(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 424242
        sess['username'] = 'ghost'
    for path in ('/dashboard', '/ideas', '/evaluate', '/statistics'):
        res = client.get(path)
        assert res.status_code == 302
        assert '/login' in res.headers['Location']
