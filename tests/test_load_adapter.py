import pytest

from load_adapter import AdapterLoadError, adapter_class, loaded_name, missing_after_load

TEXT_KEY = "base_model.model.model.layers.0.mlp.down_proj.lora_A.weight"
VL_KEY = "base_model.model.model.language_model.layers.0.mlp.down_proj.lora_A.weight"


def test_adapter_class_from_prefix():
    assert adapter_class([TEXT_KEY]) == "text"
    assert adapter_class([VL_KEY]) == "vl"
    with pytest.raises(AdapterLoadError):
        adapter_class(["base_model.model.lm_head.weight"])


def test_loaded_name_inserts_adapter_name():
    assert loaded_name(TEXT_KEY) == "base_model.model.model.layers.0.mlp.down_proj.lora_A.default.weight"


def test_missing_after_load_catches_the_ac10_silent_drop():
    same = lambda a, b: a == b  # noqa: E731  (torch.equal on Kaggle; plain values here)
    # AC-10: a text-class adapter on the VL class leaves only VL-path modules with fresh weights
    assert missing_after_load({TEXT_KEY: 1}, {loaded_name(VL_KEY): 0}, same) == [TEXT_KEY]
    assert missing_after_load({TEXT_KEY: 1}, {loaded_name(TEXT_KEY): 0}, same) == [TEXT_KEY]
    assert missing_after_load({TEXT_KEY: 1}, {loaded_name(TEXT_KEY): 1}, same) == []
