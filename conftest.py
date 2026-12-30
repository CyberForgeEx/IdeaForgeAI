import os
import re

import pytest

os.environ.setdefault('FLASK_SECRET_KEY', 'test-secret-key-for-pytest')

import app as appmod  # noqa: E402


@pytest.fixture()
def db_path(tmp_path):
    """Point the app at a fresh SQLite file for each test."""
    path = tmp_path / 'test_ideas.db'
    appmod.DATABASE = str(path)
    appmod.init_database()
    yield str(path)


@pytest.fixture()
def app(db_path):
    appmod.app.config.update(TESTING=True)
    appmod.GROQ_API_KEY = None
    appmod.reset_rate_limits()
    yield appmod.app


@pytest.fixture()
def client(app):
    return app.test_client()


def get_csrf_token(client, path='/login'):
    """Read the session CSRF token rendered into a page's meta tag."""
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="csrf-token" content="([^"]+)"', html)
    assert match, f'CSRF meta tag missing on {path}'
    return match.group(1)


def _user_row(username):
    conn = appmod.get_db_connection()
    row = conn.execute(
        'SELECT id, email, email_verified FROM users WHERE username = ?',
        (username,),
    ).fetchone()
    conn.close()
    return row


def verify_registration(client, username):
    """Issue a token for the user and visit the verification URL."""
    row = _user_row(username)
    assert row is not None
    token = appmod.issue_email_verification_token(row['id'])
    res = client.get(f'/verify-email/{token}')
    assert res.status_code == 302
    return res


def register(client, username='testuser', email='test@example.com', password='password123', verify=True):
    token = get_csrf_token(client, '/register')
    res = client.post(
        '/register',
        data={
            'csrf_token': token,
            'username': username,
            'email': email,
            'password': password,
            'confirm_password': password,
        },
    )
    if verify and res.status_code == 302 and '/verify-email' in res.headers.get('Location', ''):
        row = _user_row(username)
        if row and row['email'] == email.lower() and not row['email_verified']:
            verify_registration(client, username)
            res = login(client, username, password)
    return res


def login(client, username='testuser', password='password123'):
    token = get_csrf_token(client, '/login')
    return client.post(
        '/login',
        data={'csrf_token': token, 'username': username, 'password': password},
    )


def logout(client):
    token = get_csrf_token(client, '/dashboard')
    return client.post('/logout', data={'csrf_token': token})


def authed_client(client):
    res = register(client)
    assert res.status_code == 302
    return client


VALID_TITLE = 'AI Software Platform'
VALID_DESCRIPTION = (
    'A software platform built with python that uses machine learning to provide '
    'analytics dashboards and workflow automation for business teams and users.'
)

GOOD_EVALUATION = {
    'innovation': {'score': 8, 'analysis': 'Novel approach to task automation.'},
    'market_demand': {'score': 7, 'analysis': 'Clear demand from small teams.'},
    'feasibility': {'score': 9, 'analysis': 'Buildable with a small stack.'},
    'scalability': {'score': 7, 'analysis': 'Scales horizontally on cloud.'},
    'monetization_potential': {'score': 6, 'analysis': 'Subscription tiers fit.'},
    'team_resource_availability': {'score': 8, 'analysis': 'Common skill set.'},
    'time_to_market': {'score': 7, 'analysis': 'Prototype in a few weeks.'},
    'future_trends': {'score': 9, 'analysis': 'Aligned with AI tooling.'},
}
