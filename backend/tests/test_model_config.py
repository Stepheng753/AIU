import yaml

from .conftest import MODEL_CONFIG


def test_model_config_has_everything_the_proxy_reads():
    config = yaml.safe_load(MODEL_CONFIG.read_text(encoding="utf-8"))
    assert config["model"]
    assert config["generationConfig"]["responseModalities"]
    for category in ("career", "life_advice", "family", "health"):
        assert config["categories"][category]["voiceName"]
    assert set(config["sessionPrompts"]) >= {"resume", "returningUser", "newUser"}
