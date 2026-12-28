"""Bounded H3 Safetensors inspection. Never deserialize tensor data."""
import hashlib
import json
from math import prod
from pathlib import Path

MAX_HEADER = 16 << 20
WIDTHS = {"F32": 4, "F16": 2, "BF16": 2, "I8": 1, "U8": 1, "F8_E4M3": 1,
          "F8_E5M2": 1, "I32": 4, "I64": 8, "F64": 8}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate header key")
    return result


def inspect_file(path: Path):
    with path.open("rb") as stream:
        size = int.from_bytes(stream.read(8), "little")
        require(0 < size <= MAX_HEADER, "Invalid Safetensors header length")
        raw = stream.read(size)
        require(len(raw) == size, "Incomplete header")
        length = stream.seek(0, 2)
    return inspect_header(raw, length)


def inspect_header(raw, length):
    header = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(header, dict), "Expected Safetensors header")
    meta = header.pop("__metadata__", {})
    require(isinstance(meta, dict), "Invalid metadata")
    tensors, spans = {}, []
    for key, entry in header.items():
        name = key.removeprefix("model.diffusion_model.")
        require(name not in tensors and isinstance(entry, dict), "Invalid tensor entry")
        shape, dtype = entry["shape"], entry["dtype"]
        start, end = entry["data_offsets"]
        require(isinstance(shape, list) and len(shape) <= 8 and
                all(type(n) is int and 0 <= n < 2**32 for n in shape), "Invalid tensor dimensions")
        require(type(start) is int and type(end) is int and dtype in WIDTHS and
                end - start == prod(shape) * WIDTHS[dtype], "Invalid tensor byte range")
        spans.append((start, end))
        tensors[name] = (dtype, shape)
    cursor = 0
    for start, end in sorted(spans):
        require(start == cursor, "Overlapping or missing tensor data")
        cursor = end
    require(cursor + len(raw) + 8 == length, "Truncated or oversized file")
    require("audio_patch_proj.weight" in tensors and "adaln_t_table" in tensors and
            tensors["adaln_t_table"][1] == [1025, 8] and
            tensors["adaln_t_table"][0] in ("F32", "BF16", "F16"), "Expected pruned H3 audio and rank-8 AdaLN")
    require(all(f"blocks.{i}.attn.out_proj.weight" in tensors for i in range(50)) and
            any(k.startswith("token_refiner.") for k in tensors), "Incomplete H3 blocks or token refiner")
    layers = meta.get("_quantization_metadata", "{}")
    layers = json.loads(layers).get("layers", {})
    groups = set()
    count = 0
    for key, (dtype, shape) in tensors.items():
        if not key.endswith(".weight_s_rel"):
            continue
        base = key.removesuffix(".weight_s_rel")
        weight_type, (rows, packed) = tensors[base + ".weight"]
        require(weight_type == "I8" and len(shape) == 2 and shape[0] == rows and shape[1] > 0,
                "Invalid packed weight")
        require(packed != shape[1] * 24, "W6A8 group 32 is unsupported by WanGP")
        group, remainder = divmod(packed * 2, shape[1])
        cfg = layers.get(base, layers.get("model.diffusion_model." + base, {}))
        require(not remainder and group == 16 and cfg.get("group_size", group) == group and
                cfg.get("format", "w4a8_int8") in ("w4a8_int8", "asym_w4a8_int8") and
                cfg.get("convrot_groupsize", 256) == 256 and packed * 2 % 256 == 0 and
                prod(tensors[base + ".weight_s_channel"][1]) == rows and
                prod(tensors[base + ".weight_codebook"][1]) == 16, "Unsupported W4A8 layout")
        groups.add(group)
        count += 1
    projection = tensors["blocks.0.attn.out_proj.weight"]
    if count:
        require(projection == ("I8", [5376, 3584]), "Invalid W4A8 projection")
        quant = "W4A8"
    elif projection == ("U8", [5376, 3584]) and "blocks.0.attn.out_proj.weight_scale_2" in tensors:
        quant = "NVFP4"
    elif projection == ("I8", [5376, 7168]) and "blocks.0.attn.out_proj.weight_scale" in tensors:
        quant = "INT8"
    else:
        raise ValueError("Unrecognised H3 quantization")
    fast = "fasth3_inference" in meta
    if fast:
        contract = json.loads(meta["fasth3_inference"])
        expected = dict(model_type="ref2va", num_inference_steps=8, transformer_forwards=8,
                        pdd_steps=32, pdd_step_indices=list(range(0, 33, 4)),
                        video_scheduler_shift=12, audio_scheduler_shift=3, guidance_scale=1)
        require(all(contract.get(k) == v for k, v in expected.items()) and
                0 < contract.get("vsa_sparsity", 0) < 1 and contract.get("vsa_tile_size", 0) > 0,
                "Unrecognised FastH3 schedule")
    return dict(quant=quant, fast=fast, size=length, groups=sorted(groups), packed_layers=count,
                header_id=hashlib.sha256(raw).hexdigest(), status="header only")
