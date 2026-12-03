from core.infra.ai.slots import settings_content_items, settings_nav_items


def test_ai_nav_empty():
    assert settings_nav_items() == []


def test_ai_content_for_ai_section():
    items = settings_content_items("ai")
    assert len(items) >= 2
    assert items[0]["module"] == "infra.ai"
    assert items[1]["ui"]["type"] == "section"


def test_ai_content_other_section_empty():
    assert settings_content_items("membership") == []
