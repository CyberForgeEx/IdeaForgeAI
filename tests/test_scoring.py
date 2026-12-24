import pytest

import app as appmod
from conftest import GOOD_EVALUATION


def test_normalize_evaluation_clamps_and_filters():
    raw = {
        'innovation': {'score': 15, 'analysis': '  great  '},
        'market_demand': {'score': -4, 'analysis': 'low'},
        'feasibility': {'score': '7.6', 'analysis': 'ok'},
        'scalability': {'score': 'not-a-number', 'analysis': 'bad'},
        'unknown_factor': {'score': 9, 'analysis': 'should be dropped'},
        'future_trends': {'score': 8},
    }
    normalized = appmod.normalize_evaluation_data(raw)
    assert normalized['innovation'] == {'score': 10, 'analysis': 'great'}
    assert normalized['market_demand']['score'] == 0
    assert normalized['feasibility']['score'] == 8
    assert 'scalability' not in normalized
    assert 'unknown_factor' not in normalized
    assert normalized['future_trends']['analysis'] == 'No analysis provided.'


@pytest.mark.parametrize('bad,expected_error', [
    (None, 'Invalid evaluation response from AI'),
    ('text', 'Invalid evaluation response from AI'),
    ({'innovation': 'not-a-dict'}, 'AI response did not contain any valid evaluation factors'),
    ({'innovation': {'score': True, 'analysis': 'bool is not a score'}}, 'AI response did not contain any valid evaluation factors'),
])
def test_normalize_evaluation_invalid_shapes(bad, expected_error):
    result = appmod.normalize_evaluation_data(bad)
    assert result == {'error': expected_error}


def test_normalize_preserves_error_dict():
    assert appmod.normalize_evaluation_data({'error': 'boom'}) == {'error': 'boom'}


def test_normalize_is_idempotent():
    once = appmod.normalize_evaluation_data(GOOD_EVALUATION)
    twice = appmod.normalize_evaluation_data(once)
    assert once == twice


def test_overall_score_is_mean_rounded_to_one_decimal(app):
    user_id = appmod.create_user('scorer', 'scorer@example.com', 'password123')
    idea_id = appmod.save_idea_evaluation(
        user_id, 'Score Idea', 'desc',
        {'innovation': {'score': 9, 'analysis': 'a'}, 'feasibility': {'score': 10, 'analysis': 'b'}},
    )
    idea = appmod.get_idea_by_id(idea_id, user_id)
    assert idea['overall_score'] == 9.5


def test_overall_score_zero_for_error_payload(app):
    user_id = appmod.create_user('erruser', 'err@example.com', 'password123')
    idea_id = appmod.save_idea_evaluation(user_id, 'Err Idea', 'desc', {'error': 'failed'})
    idea = appmod.get_idea_by_id(idea_id, user_id)
    assert idea['overall_score'] == 0


def test_save_normalizes_bad_scores_before_storing(app):
    user_id = appmod.create_user('norm', 'norm@example.com', 'password123')
    idea_id = appmod.save_idea_evaluation(
        user_id, 'Norm Idea', 'desc',
        {'innovation': {'score': 99, 'analysis': 'a'}, 'bogus': {'score': 1, 'analysis': 'b'}},
    )
    idea = appmod.get_idea_by_id(idea_id, user_id)
    assert idea['overall_score'] == 10
    assert list(idea['evaluation_data'].keys()) == ['innovation']

    conn = appmod.get_db_connection()
    rows = conn.execute(
        'SELECT factor_name, score FROM evaluation_factors WHERE idea_id = ?', (idea_id,)
    ).fetchall()
    conn.close()
    assert [(r['factor_name'], r['score']) for r in rows] == [('innovation', 10)]


def test_validate_idea_content_accepts_software_idea():
    is_valid, message, suggestions = appmod.validate_idea_content(
        'Smart Inventory Software',
        'A web application built with python that helps small shops manage inventory, '
        'track orders, and view analytics dashboards for their products and customers.',
    )
    assert is_valid is True
    assert message == ''
    assert suggestions == []


@pytest.mark.parametrize('title,description,expected', [
    ('Short', 'A web application built with python that helps small shops manage inventory and track orders for customers.', 'Title must be at least 10 characters long'),
    ('Smart Inventory Software', 'Too short.', 'Description must be at least 50 characters long'),
    ('Smart Inventory Software', 'A ' + 'word ' * 700, 'Description is too long'),
    ('Garden Planning Idea', 'We will open a bakery and sell handmade bread to local customers every morning in our neighborhood shop.', 'software'),
])
def test_validate_idea_content_rejections(title, description, expected):
    is_valid, message, _ = appmod.validate_idea_content(title, description)
    assert is_valid is False
    assert expected.lower() in message.lower()


def test_validate_idea_without_api_key_skips_ai(monkeypatch):
    appmod.GROQ_API_KEY = None
    called = {'count': 0}

    def fake_post(*args, **kwargs):
        called['count'] += 1
        raise AssertionError('HTTP should not be called without API key')

    monkeypatch.setattr(appmod.requests, 'post', fake_post)
    result = appmod.validate_idea_with_ai('t', 'd')
    assert result == {'is_valid': True, 'reason': '', 'suggestions': []}
    assert called['count'] == 0
