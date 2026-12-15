"""Load an Adaption LoRA export (best-checkpoint.tgz or its extracted folder) safely onto its Qwen3.5 base.

AC-10 found that loading a text-class adapter into the vision-language class silently drops every LoRA weight:
PEFT only warns about "missing adapter keys" and fills the modules with fresh weights. This loader picks the model
class that matches the adapter's key prefix and then proves every adapter tensor landed in the model.
Usage: model, tok = load("Qwen/Qwen3.5-4B", ".", revision=RECOMMENDED_BASE_REVISION)  # the Hugging Face repo folder
       model, tok = load("Qwen/Qwen3.5-4B", "best-checkpoint.tgz")                         # an AutoScientist export

RECOMMENDED_BASE_REVISION is the current Qwen/Qwen3.5-4B commit (last modified 2026-03-02, checked 2026-12-15). The
evaluation runs did not record the base revision, so it is recommended, not proven to be the one evaluated.
"""
import tarfile
import tempfile
from pathlib import Path

TEXT_PREFIX, VL_PREFIX = ".model.layers.", ".model.language_model.layers."
RECOMMENDED_BASE_REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"


class AdapterLoadError(RuntimeError):
    pass


def adapter_class(keys):
    """'vl' or 'text', from the adapter's tensor names."""
    vl = any(VL_PREFIX in k for k in keys)
    text = any(TEXT_PREFIX in k for k in keys)
    if vl == text:
        raise AdapterLoadError(f"cannot tell the model class from adapter keys (vl={vl}, text={text}), e.g. {sorted(keys)[:1]}")
    return "vl" if vl else "text"


def loaded_name(adapter_key, adapter_name="default"):
    """PEFT stores 'x.lora_A.weight' in the file as 'x.lora_A.<adapter>.weight' in the model."""
    for part in ("lora_A", "lora_B", "lora_embedding_A", "lora_embedding_B"):
        if f".{part}." in adapter_key:
            return adapter_key.replace(f".{part}.", f".{part}.{adapter_name}.")
    return adapter_key


def same_tensor(a, b):
    import torch
    return a.shape == b.shape and torch.equal(a.cpu().to(b.dtype), b)


def missing_after_load(adapter_tensors, model_state, same=same_tensor):
    """Adapter tensors that did not land in the model unchanged."""
    return [k for k, v in adapter_tensors.items()
            if (got := model_state.get(loaded_name(k))) is None or not same(got, v)]


def extract(path):
    path = Path(path)
    if path.is_dir():
        return path
    out = Path(tempfile.mkdtemp(prefix="adapter-"))
    with tarfile.open(path) as tar:
        tar.extractall(out, filter="data")
    found = list(out.rglob("adapter_model.safetensors"))
    if len(found) != 1:
        raise AdapterLoadError(f"expected one adapter_model.safetensors in {path}, found {len(found)}")
    return found[0].parent


def load(base_id, adapter_path, dtype="float16", device_map="auto", revision=None):
    import torch
    from peft import PeftModel
    from safetensors.torch import load_file
    from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer

    folder = extract(adapter_path)
    tensors = load_file(str(folder / "adapter_model.safetensors"))
    cls = AutoModelForImageTextToText if adapter_class(tensors) == "vl" else AutoModelForCausalLM
    base = cls.from_pretrained(base_id, dtype=getattr(torch, dtype), device_map=device_map, revision=revision)
    model = PeftModel.from_pretrained(base, str(folder)).eval()
    missing = missing_after_load(tensors, model.state_dict())
    if missing:
        raise AdapterLoadError(f"{len(missing)} of {len(tensors)} adapter tensors did not load, e.g. {missing[0]}")
    return model, AutoTokenizer.from_pretrained(base_id, revision=revision)
