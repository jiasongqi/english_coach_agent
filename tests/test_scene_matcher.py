"""Tests for bilingual custom scene matching."""

import tempfile

from adaptive.scene_matcher import SceneMatcher


def _matcher() -> SceneMatcher:
    return SceneMatcher(base_path=tempfile.mkdtemp())


def test_chinese_coffee_description_matches_coffee_shop():
    m = _matcher()
    result = m.custom_match("在星巴克点一杯燕麦拿铁，跟咖啡师聊天")
    assert result.scene_id == "coffee_shop_l1"
    assert "随机" not in result.match_reason


def test_chinese_project_delay_matches_presentation():
    m = _matcher()
    result = m.custom_match("跟外国同事解释项目为什么延期了")
    assert result.scene_id == "presentation_l3"


def test_chinese_doctor_matches_doctor_visit():
    m = _matcher()
    result = m.custom_match("去医院看医生，跟医生说我感冒了")
    assert result.scene_id == "doctor_visit_l2"


def test_english_hotel_matches_hotel_checkin():
    m = _matcher()
    result = m.custom_match("I need to check in at the hotel front desk")
    assert result.scene_id == "hotel_checkin_l1"


def test_unknown_description_falls_back_with_clear_reason():
    m = _matcher()
    result = m.custom_match("想练量子力学用英语辩论黑洞")
    assert "随机" in result.match_reason
    assert result.scene_id  # still returns something playable
