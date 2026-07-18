"""Tests for input validation helpers."""

import pytest

from tools.validation import (
    ValidationError,
    validate_description,
    validate_scene_id,
    validate_user_id,
    validate_user_input,
)


class TestSceneIdValidation:
    def test_valid_scene_id(self):
        assert validate_scene_id("restaurant_l1") == "restaurant_l1"

    def test_rejects_path_traversal(self):
        with pytest.raises(ValidationError):
            validate_scene_id("../../../etc/passwd")

    def test_rejects_uppercase(self):
        with pytest.raises(ValidationError):
            validate_scene_id("Restaurant_L1")

    def test_rejects_empty(self):
        with pytest.raises(ValidationError):
            validate_scene_id("")

    def test_rejects_too_long(self):
        with pytest.raises(ValidationError):
            validate_scene_id("a" * 65)


class TestUserIdValidation:
    def test_valid_user_id(self):
        assert validate_user_id("alice-123") == "alice-123"

    def test_rejects_path_chars(self):
        with pytest.raises(ValidationError):
            validate_user_id("../evil")


class TestInputValidation:
    def test_user_input_within_limit(self):
        assert validate_user_input("hello") == "hello"

    def test_user_input_too_long(self):
        with pytest.raises(ValidationError):
            validate_user_input("x" * 501)

    def test_description_required(self):
        with pytest.raises(ValidationError):
            validate_description("   ")
