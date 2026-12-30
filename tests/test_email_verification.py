import hashlib
import sqlite3

import app as appmod
from conftest import get_csrf_token, login, logout, register


def _row(username):
    conn = appmod.get_db_connection()
    row = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return row


def test_register_creates_unverified_user(client):
    res = register(client, username='unver', email='unver@example.com', verify=False)
    assert res.status_code == 302
    assert '/verify-email' in res.headers['Location']
    row = _row('unver')
    assert row is not None
    assert row['email_verified'] == 0
    assert row['email'] == 'unver@example.com'


def test_unverified_user_cannot_login(client):
    register(client, username='unver', email='unver@example.com', verify=False)
    res = login(client, username='unver')
    assert res.status_code == 200
    assert 'Please verify your email address' in res.get_data(as_text=True)
    assert client.get('/dashboard').status_code == 302


def test_verification_token_is_hashed_single_use_and_enables_login(client):
    register(client, username='verifyme', email='verify@example.com', verify=False)
    row = _row('verifyme')
    token = appmod.issue_email_verification_token(row['id'])
    assert len(token) >= 32

    stored = _row('verifyme')
    assert stored['verification_token_hash'] == hashlib.sha256(token.encode()).hexdigest()
    assert stored['verification_token_hash'] != token
    assert stored['verification_token_expires'] is not None

    first = client.get(f'/verify-email/{token}')
    assert first.status_code == 302
    assert '/login' in first.headers['Location']
    verified = _row('verifyme')
    assert verified['email_verified'] == 1
    assert verified['verification_token_hash'] is None
    assert verified['verification_token_expires'] is None
    assert verified['email_verified_at'] is not None

    # The same token cannot be replayed.
    second = client.get(f'/verify-email/{token}')
    assert second.status_code == 302
    assert client.get('/dashboard').status_code == 302

    login_res = login(client, username='verifyme')
    assert login_res.status_code == 302
    assert '/dashboard' in login_res.headers['Location']


def test_expired_verification_token_rejected(client):
    register(client, username='expired', email='expired@example.com', verify=False)
    row = _row('expired')
    token = appmod.issue_email_verification_token(row['id'])
    conn = appmod.get_db_connection()
    conn.execute(
        "UPDATE users SET verification_token_expires = '2000-01-01 00:00:00' WHERE id = ?",
        (row['id'],),
    )
    conn.commit()
    conn.close()

    res = client.get(f'/verify-email/{token}')
    assert res.status_code == 302
    assert _row('expired')['email_verified'] == 0
    assert login(client, username='expired').status_code == 200


def test_invalid_verification_token_rejected(client):
    for token in ('not-a-real-token', 'a' * 200, 'bad_token!@#$'):
        res = client.get(f'/verify-email/{token}')
        assert res.status_code == 302
        assert '/login' in res.headers['Location']


def test_resend_sends_only_for_unverified_account(client, monkeypatch):
    sent = []

    def fake_send(email, token):
        sent.append((email, token))
        return True

    monkeypatch.setattr(appmod, 'send_verification_email', fake_send)
    register(client, username='resender', email='resender@example.com', verify=False)
    sent.clear()
    token = get_csrf_token(client, '/verify-email')

    res = client.post('/verify-email/resend', data={
        'csrf_token': token, 'email': 'RESENDER@example.com',
    })
    assert res.status_code == 302
    assert len(sent) == 1
    assert sent[0][0] == 'resender@example.com'
    captured_token = sent[0][1]
    assert client.get(f'/verify-email/{captured_token}').status_code == 302
    assert _row('resender')['email_verified'] == 1

    # Unknown and already-verified addresses produce no email and the same redirect.
    since = len(sent)
    unknown = client.post('/verify-email/resend', data={
        'csrf_token': token, 'email': 'nobody@example.com',
    })
    assert unknown.status_code == 302
    assert len(sent) == since


def test_resend_rate_limited_per_email(client):
    register(client, username='rlimit', email='rlimit@example.com', verify=False)
    token = get_csrf_token(client, '/verify-email')
    for _ in range(3):
        res = client.post('/verify-email/resend', data={
            'csrf_token': token, 'email': 'rlimit@example.com',
        })
        assert res.status_code == 302
    res = client.post('/verify-email/resend', data={
        'csrf_token': token, 'email': 'rlimit@example.com',
    })
    assert res.status_code == 429


def test_password_requires_letter_and_number(client):
    token = get_csrf_token(client, '/register')
    res = client.post('/register', data={
        'csrf_token': token,
        'username': 'weakpass',
        'email': 'weak@example.com',
        'password': 'onlyletters',
        'confirm_password': 'onlyletters',
    })
    assert res.status_code == 200
    assert 'at least one letter and one number' in res.get_data(as_text=True)
    assert _row('weakpass') is None


def test_duplicate_email_is_case_insensitive_and_generic(client):
    first = register(client, username='alice', email='Alice@Example.com', verify=False)
    assert first.status_code == 302
    second = register(client, username='alice2', email='alice@example.com', verify=False)
    assert second.status_code == 302
    assert second.headers['Location'] == first.headers['Location']
    conn = appmod.get_db_connection()
    count = conn.execute('SELECT COUNT(*) AS c FROM users').fetchone()['c']
    conn.close()
    assert count == 1


def test_login_accepts_email_case_insensitively(client):
    register(client, username='mailuser', email='mailuser@example.com')
    logout(client)
    res = login(client, username='MAILUSER@EXAMPLE.COM')
    assert res.status_code == 302
    assert '/dashboard' in res.headers['Location']


def test_resend_skips_verified_account(client, monkeypatch):
    sent = []
    monkeypatch.setattr(appmod, 'send_verification_email', lambda e, t: sent.append((e, t)) or True)
    register(client, username='already', email='already@example.com')
    logout(client)
    sent.clear()
    token = get_csrf_token(client, '/verify-email')
    res = client.post('/verify-email/resend', data={
        'csrf_token': token, 'email': 'already@example.com',
    })
    assert res.status_code == 302
    assert sent == []


def test_index_ignores_unverified_session(client):
    register(client, username='stale', email='stale@example.com', verify=False)
    row = _row('stale')
    with client.session_transaction() as sess:
        sess['user_id'] = row['id']
        sess['username'] = 'stale'
    res = client.get('/')
    assert res.status_code == 200
    assert '/dashboard' not in res.headers.get('Location', '')


def test_verification_email_uses_tls_and_configured_base_url(monkeypatch):
    monkeypatch.setenv('MAIL_SERVER', 'smtp.example.test')
    monkeypatch.setenv('MAIL_PORT', '587')
    monkeypatch.setenv('MAIL_USERNAME', 'mailer@example.test')
    monkeypatch.setenv('MAIL_PASSWORD', 'smtp-password')
    monkeypatch.setenv('MAIL_SENDER', 'no-reply@example.test')
    monkeypatch.setenv('MAIL_USE_TLS', '1')
    monkeypatch.setenv('MAIL_USE_SSL', '0')
    monkeypatch.setenv('APP_BASE_URL', 'https://ideaforge.example.test')

    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured['host'] = host
            captured['port'] = port

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def ehlo(self):
            pass

        def starttls(self, context=None):
            captured['starttls'] = True

        def login(self, username, password):
            captured['login'] = (username, password)

        def send_message(self, message):
            captured['message'] = message

    monkeypatch.setattr(appmod.smtplib, 'SMTP', FakeSMTP)
    token = 'T' * 43
    assert appmod.send_verification_email('user@example.test', token) is True
    assert captured['host'] == 'smtp.example.test'
    assert captured['port'] == 587
    assert captured['starttls'] is True
    assert captured['login'] == ('mailer@example.test', 'smtp-password')
    body = captured['message'].get_body(preferencelist=('plain',)).get_content()
    assert f'https://ideaforge.example.test/verify-email/{token}' in body


def test_send_verification_email_requires_smtp_config(monkeypatch):
    for key in (
        'MAIL_SERVER', 'RESEND_API_KEY', 'BREVO_API_KEY', 'MAILJET_API_KEY',
        'MAILJET_API_SECRET', 'MAILGUN_API_KEY', 'MAILGUN_DOMAIN',
        'SENDGRID_API_KEY', 'ELASTICEMAIL_API_KEY', 'MAILTRAP_API_TOKEN',
        'POSTMARK_SERVER_TOKEN', 'MAIL_PROVIDER',
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv('FLASK_DEBUG', '0')
    assert appmod.send_verification_email('user@example.test', 'T' * 43) is False


def test_resend_provider_posts_html_and_text(monkeypatch):
    monkeypatch.delenv('MAIL_SERVER', raising=False)
    monkeypatch.setenv('RESEND_API_KEY', 're_test_key')
    monkeypatch.setenv('MAIL_FROM', 'no-reply@example.test')
    monkeypatch.setenv('APP_BASE_URL', 'https://ideaforge.example.test')
    captured = {}

    class FakeResponse:
        status_code = 200
        text = '{"id": "email_123"}'

    def fake_post(url, headers=None, json=None, auth=None, timeout=None):
        captured.update(url=url, headers=headers, json=json, auth=auth, timeout=timeout)
        return FakeResponse()

    monkeypatch.setattr(appmod.requests, 'post', fake_post)
    token = 'R' * 43
    assert appmod.send_verification_email('user@example.test', token) is True
    assert captured['url'] == 'https://api.resend.com/emails'
    assert captured['headers']['Authorization'] == 'Bearer re_test_key'
    assert captured['json']['to'] == ['user@example.test']
    assert f'https://ideaforge.example.test/verify-email/{token}' in captured['json']['text']
    assert 'Verify my email' in captured['json']['html']


def test_brevo_provider_uses_api_key_header(monkeypatch):
    monkeypatch.delenv('MAIL_SERVER', raising=False)
    monkeypatch.delenv('RESEND_API_KEY', raising=False)
    monkeypatch.setenv('BREVO_API_KEY', 'xkeysib-test')
    monkeypatch.setenv('MAIL_FROM', 'no-reply@example.test')
    captured = {}

    class FakeResponse:
        status_code = 201
        text = '{"messageId": "abc"}'

    def fake_post(url, headers=None, json=None, auth=None, timeout=None):
        captured.update(url=url, headers=headers, json=json)
        return FakeResponse()

    monkeypatch.setattr(appmod.requests, 'post', fake_post)
    assert appmod.send_verification_email('user@example.test', 'B' * 43) is True
    assert captured['url'] == 'https://api.brevo.com/v3/smtp/email'
    assert captured['headers']['api-key'] == 'xkeysib-test'
    assert captured['json']['to'] == [{'email': 'user@example.test'}]
    assert captured['json']['sender']['email'] == 'no-reply@example.test'


def test_verify_page_warns_when_mail_not_configured(client, monkeypatch):
    for key in (
        'MAIL_SERVER', 'RESEND_API_KEY', 'BREVO_API_KEY', 'MAILJET_API_KEY',
        'MAILJET_API_SECRET', 'MAILGUN_API_KEY', 'MAILGUN_DOMAIN',
        'SENDGRID_API_KEY', 'ELASTICEMAIL_API_KEY', 'MAILTRAP_API_TOKEN',
        'POSTMARK_SERVER_TOKEN', 'MAIL_PROVIDER',
    ):
        monkeypatch.delenv(key, raising=False)
    res = client.get('/verify-email')
    assert res.status_code == 200
    assert 'Email delivery is not configured' in res.get_data(as_text=True)


def test_verify_page_hides_warning_when_mail_configured(client, monkeypatch):
    monkeypatch.setenv('BREVO_API_KEY', 'xkeysib-test')
    monkeypatch.setenv('MAIL_FROM', 'no-reply@example.test')
    res = client.get('/verify-email')
    assert res.status_code == 200
    assert 'Email delivery is not configured' not in res.get_data(as_text=True)


def test_login_session_is_permanent(client):
    register(client)
    with client.session_transaction() as sess:
        assert sess.permanent is True


def test_migration_grandfathers_existing_users(tmp_path):
    path = tmp_path / 'old.db'
    conn = sqlite3.connect(path)
    conn.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')
    conn.execute(
        "INSERT INTO users (username, email, password_hash) VALUES ('legacy', 'legacy@example.com', 'hash')"
    )
    conn.commit()
    conn.close()

    original = appmod.DATABASE
    try:
        appmod.DATABASE = str(path)
        appmod.init_database()
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE username = 'legacy'").fetchone()
        conn.close()
    finally:
        appmod.DATABASE = original
    assert row['email_verified'] == 1
    assert row['email_verified_at'] is not None
