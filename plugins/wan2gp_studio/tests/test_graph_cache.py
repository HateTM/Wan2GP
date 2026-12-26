"""Content hashes, input signatures and the reuse plan behind step memoization (``graph/cache.py``, ``graph/scope.py``)."""
import json
import os

import pytest

from wan2gp_studio.graph import scope
from wan2gp_studio.graph.cache import (
    NodeFingerprint,
    OutputReuse,
    cache_index,
    content_hashes,
    digest,
    entry_is_usable,
    input_signature,
    make_output_entry,
    reuse_plan,
)
from wan2gp_studio.graph.ir import SCHEMA, normalize_graph


def _node(node_id, node_type, **params):
    return {"id": node_id, "type": node_type, "title": node_type, "enabled": True, "position": {"x": 0, "y": 0}, "params": params}


def _edge(source, source_port, target, target_port):
    return {"id": f"{source}.{source_port}->{target}.{target_port}", "source": {"node": source, "port": source_port}, "target": {"node": target, "port": target_port}}


def _graph(*nodes, edges=()):
    return normalize_graph({"schema": SCHEMA, "name": "cache-test", "nodes": list(nodes), "edges": list(edges)})


def _hash(graph, node_id, **kwargs):
    return content_hashes(graph, **kwargs)[node_id].content_hash


def _bump(path):
    """Rewrite ``path`` so that both its size and its modification time change."""
    path.write_bytes(path.read_bytes() + b"-changed")
    later = path.stat().st_mtime + 10
    os.utime(path, (later, later))


# -- content hashes -------------------------------------------------------------------------

def test_content_hash_ignores_layout_titles_and_ui_params():
    graph = _graph(_node("g", "generate_image", model_type="m", prompt="cat", seed=7))
    moved = _graph({
        **_node("g", "generate_image", model_type="m", prompt="cat", seed=7, poseCamera={"joints": {"kneeL": {"x": 1}}}),
        "title": "Renamed node", "position": {"x": 900, "y": 10},
    })
    assert _hash(moved, "g") == _hash(graph, "g")
    assert len(_hash(graph, "g")) == 16


def test_content_hash_follows_params_upstream_and_enabled_flag():
    edges = [_edge("t", "text", "g", "prompt")]
    base = _graph(_node("t", "text", text="cat"), _node("g", "generate_image", model_type="m", seed=7), edges=edges)
    edited = _graph(_node("t", "text", text="cat"), _node("g", "generate_image", model_type="m", seed=8), edges=edges)
    assert _hash(edited, "g") != _hash(base, "g")
    upstream = _graph(_node("t", "text", text="dog"), _node("g", "generate_image", model_type="m", seed=7), edges=edges)
    assert _hash(upstream, "g") != _hash(base, "g")
    assert _hash(upstream, "t") != _hash(base, "t")
    disabled = _graph(_node("t", "text", text="cat"), {**_node("g", "generate_image", model_type="m", seed=7), "enabled": False}, edges=edges)
    assert _hash(disabled, "g") != _hash(base, "g")


def test_postprocess_hashes_legacy_and_canonical_values_alike(processor_catalog):
    def post_hash(**params):
        return _hash(_graph(_node("p", "postprocess", **params)), "p", catalog=processor_catalog)

    legacy = post_hash(process_type="spatial_upsampling", method="lanczos2", media_source="clip.mp4")
    assert legacy == post_hash(process_type="spatial_upsampling", method="lanczos", parameters={"multiplier": 2}, media_source="clip.mp4")
    assert post_hash(process_type="spatial_upsampling", method="lanczos", parameters={"multiplier": 4}, media_source="clip.mp4") != legacy
    assert post_hash(process_type="spatial_upsampling", method="lanczos2", media_source="other.mp4") != legacy
    # Without a catalog nothing can tell what ``lanczos2`` means, so the two spellings hash apart.
    assert _hash(_graph(_node("p", "postprocess", process_type="spatial_upsampling", method="lanczos2")), "p") != _hash(
        _graph(_node("p", "postprocess", process_type="spatial_upsampling", method="lanczos", parameters={"multiplier": 2})), "p",
    )


def test_edge_order_within_a_port_matters_but_across_ports_does_not():
    clips = (_node("a", "input_video", path="a.mp4"), _node("b", "input_video", path="b.mp4"))

    def concat(first, second):
        return _graph(*clips, _node("c", "ffmpeg_concat"), edges=[_edge(first, "video", "c", "videos"), _edge(second, "video", "c", "videos")])

    assert _hash(concat("a", "b"), "c") != _hash(concat("b", "a"), "c")  # [a, b] and [b, a] are different videos

    nodes = (_node("t", "text", text="cat"), _node("i", "input_image", path="i.png"), _node("g", "generate_image", model_type="m", seed=1))

    def generate(prompt_first):
        edges = [_edge("t", "text", "g", "prompt"), _edge("i", "image", "g", "image_start")]
        return _graph(*nodes, edges=edges if prompt_first else list(reversed(edges)))

    assert _hash(generate(True), "g") == _hash(generate(False), "g")


def test_placeholder_makes_a_dependency_without_an_edge():
    style = _node("t", "text", text="cinematic", variable_name="style")
    gen = _node("g", "generate_image", model_type="m", prompt="$style cat", seed=1)
    base = _graph(style, gen)
    assert _hash(_graph(_node("t", "text", text="painterly", variable_name="style"), gen), "g") != _hash(base, "g")
    renamed = _graph(_node("t", "text", text="cinematic", variable_name="mood"), gen)
    assert _hash(renamed, "g") != _hash(base, "g")
    assert scope.referenced_variables({"p": "{{style}} and ${other}, $third, $5"}) == {"style", "other", "third"}


def test_input_node_hash_follows_the_file_and_runtime_inputs(tmp_path):
    path = tmp_path / "in.png"
    path.write_bytes(b"one")
    node = _node("i", "input_image", path=str(path))
    before = _hash(_graph(node), "i")
    assert _hash(_graph(node), "i") == before
    _bump(path)
    assert _hash(_graph(node), "i") != before

    slotted = _node("s", "input_image", slot=0)
    assert _hash(_graph(slotted), "s", runtime_inputs=["x.png"]) != _hash(_graph(slotted), "s", runtime_inputs=["y.png"])
    assert _hash(_graph(slotted), "s", runtime_inputs={"s": "x.png"}) == _hash(_graph(slotted), "s", runtime_inputs=["x.png"])


def test_random_seeds_mark_nodes_volatile(processor_catalog):
    def volatile(node):
        return content_hashes(_graph(node), catalog=processor_catalog)[node["id"]].volatile

    assert volatile(_node("g", "generate_image", model_type="m", seed=-1)) is True
    assert volatile(_node("g", "generate_image", model_type="m", seed="random")) is True
    assert volatile(_node("g", "generate_image", model_type="m", seed=7)) is False
    assert volatile(_node("g", "generate_image", model_type="m")) is True  # no seed anywhere: WanGP draws one
    assert volatile(_node("e", "prompt_enhancer")) is True  # the executor draws a seed unless one is given
    assert volatile(_node("e", "prompt_enhancer", seed=3)) is False
    assert volatile(_node("p", "postprocess", process_type="soundtrack", method="mmaudio", parameters={"seed": -1})) is True
    assert volatile(_node("p", "postprocess", process_type="soundtrack", method="mmaudio", parameters={"seed": 5})) is False
    assert volatile(_node("t", "text", text="x")) is False
    assert volatile(_node("f", "ffmpeg_trim", start=1, duration=-1)) is False


def test_generation_params_hash_as_the_settings_wangp_receives():
    spelled = _graph(_node("g", "generate_image", model_type="m", steps="30", flow_shift=2, prompt="cat"))
    numeric = _graph(_node("g", "generate_image", model_type="m", num_inference_steps=30, flow_shift=2.0, prompt="cat"))
    assert _hash(spelled, "g") == _hash(numeric, "g")
    assert _hash(_graph(_node("g", "generate_image", model_type="m", steps=31, flow_shift=2, prompt="cat")), "g") != _hash(spelled, "g")
    # A node that cannot build its settings (no model) still hashes by its raw params.
    assert _hash(_graph(_node("x", "generate_image", prompt="cat")), "x") != _hash(_graph(_node("x", "generate_image", prompt="dog")), "x")


def test_default_settings_are_requested_once_per_model():
    class Host:
        def __init__(self):
            self.calls = []

        def get_default_settings(self, model_type):
            self.calls.append(model_type)
            return {"model_type": model_type, "seed": 1}

    host = Host()
    graph = _graph(
        _node("a", "generate_image", model_type="m", prompt="x"),
        _node("b", "generate_image", model_type="m", prompt="y"),
        _node("c", "generate_image", model_type="n", prompt="z"),
    )
    fingerprints = content_hashes(graph, host=host)
    assert host.calls == ["m", "n"]
    assert fingerprints["a"].volatile is False and fingerprints["c"].content_hash != fingerprints["a"].content_hash


def test_media_operation_numbers_are_hashed_the_way_the_executor_reads_them():
    trim = lambda **params: _hash(_graph(_node("f", "ffmpeg_trim", **params)), "f")  # noqa: E731
    assert trim(start="1", duration="2") == trim(start=1.0, duration=2)
    assert trim(start=None, duration=None) == trim()  # both fall back to 0
    assert trim(start=1) != trim(start=2)


def test_typed_media_params_are_tracked_by_file(tmp_path):
    image = tmp_path / "ref.png"
    image.write_bytes(b"ref")
    node = _node("g", "edit_image", model_type="m", seed=1, image_start=str(image))
    before = _hash(_graph(node), "g")
    _bump(image)
    assert _hash(_graph(node), "g") != before


# -- input signatures and output entries ----------------------------------------------------

def test_input_signature_tracks_files_by_their_content_fingerprint(tmp_path):
    media = tmp_path / "a.png"
    media.write_bytes(b"x")
    first = input_signature({"media": [str(media)], "prompt": ["cat"]})
    assert input_signature({"prompt": ["cat"], "media": [str(media)]}) == first  # ports are keyed by name
    assert input_signature({"media": [str(media)], "prompt": ["dog"]}) != first
    _bump(media)
    assert input_signature({"media": [str(media)], "prompt": ["cat"]}) != first
    assert input_signature({"videos": ["a.mp4", "b.mp4"]}) != input_signature({"videos": ["b.mp4", "a.mp4"]})


def test_output_entry_stays_usable_until_a_file_changes(tmp_path):
    media = tmp_path / "out.png"
    media.write_bytes(b"out")
    entry = make_output_entry(
        node_id="g", fingerprint=NodeFingerprint("abc", False), signature="s",
        values={"output": str(media)}, files=[str(media)], variables={"g.output": str(media), "style": "x"}, run_id="r1",
    )
    assert entry_is_usable(entry)
    assert entry_is_usable(json.loads(json.dumps(entry)))
    assert set(entry["fingerprints"]) == {str(media)}
    _bump(media)
    assert not entry_is_usable(entry)
    media.unlink()
    assert not entry_is_usable(entry)
    assert not entry_is_usable({"content_hash": "abc"})


def test_reuse_lookup_requires_matching_hash_and_inputs_and_skips_volatile_nodes(tmp_path):
    media = tmp_path / "out.png"
    media.write_bytes(b"out")
    entry = make_output_entry(
        node_id="g", fingerprint=NodeFingerprint("h1", False), signature="s",
        values={"output": str(media)}, files=[str(media)], variables={}, run_id="r1",
    )
    bare = {"content_hash": "h1", "input_signature": "s", "volatile": False, "values": {"output": str(media)}, "files": [str(media)]}
    reuse = OutputReuse({"h1": entry, "h2": bare})
    assert reuse.find("g", NodeFingerprint("h1", False), "s") is entry
    assert reuse.find("g", NodeFingerprint("h1", False), "other inputs") is None
    assert reuse.find("g", NodeFingerprint("h3", False), "s") is None
    assert reuse.find("g", NodeFingerprint("h1", True), "s") is None  # a random node never comes from the index
    drawn = {**entry, "volatile": True}
    retry = OutputReuse(base={"g": drawn})
    assert retry.find("g", NodeFingerprint("h1", True), "s") is drawn  # the run a retry continues keeps it
    assert retry.find("g", NodeFingerprint("h1", True), "other inputs") is None
    assert retry.find("other", NodeFingerprint("h1", True), "s") is None
    assert OutputReuse().find("g", NodeFingerprint("h1", False), "s") is None
    media.unlink()
    assert reuse.find("g", NodeFingerprint("h1", False), "s") is None
    assert reuse.find("g", NodeFingerprint("h2", False), "s") is None  # an entry without fingerprints still needs its files


def test_cache_index_takes_the_newest_output_of_a_deterministic_node():
    def run(created_at, **outputs):
        return {"created_at": created_at, "node_outputs": {node_id: {"content_hash": h, "volatile": v} for node_id, (h, v) in outputs.items()}}

    index = cache_index([
        run(1, g=("h", False)),
        run(3, g=("h", True)),
        run(2, g=("h", False), v=("hv", True)),
    ])
    assert set(index) == {"h"}
    assert index["h"]["volatile"] is False


def test_reuse_plan_needs_the_whole_chain_reusable(processor_catalog):
    edges = [_edge("t", "text", "g", "prompt"), _edge("g", "output", "p", "media")]
    nodes = (
        _node("t", "text", text="cat"),
        _node("g", "generate_image", model_type="m", seed=7),
        _node("p", "postprocess", process_type="spatial_upsampling", method="lanczos"),
    )
    graph = _graph(*nodes, edges=edges)
    fingerprints = content_hashes(graph, catalog=processor_catalog)
    index = {fp.content_hash: {"content_hash": fp.content_hash, "values": {}} for fp in fingerprints.values()}
    assert reuse_plan(graph, fingerprints, index) == {"t": True, "g": True, "p": True}
    assert reuse_plan(graph, fingerprints, {}) == {"t": False, "g": False, "p": False}

    del index[fingerprints["g"].content_hash]
    assert reuse_plan(graph, fingerprints, index) == {"t": True, "g": False, "p": False}  # p was made from another file

    random_graph = _graph(*nodes[:1], _node("g", "generate_image", model_type="m", seed=-1), nodes[2], edges=edges)
    random = content_hashes(random_graph, catalog=processor_catalog)
    random_index = {fp.content_hash: {"content_hash": fp.content_hash, "values": {}} for fp in random.values()}
    assert reuse_plan(random_graph, random, random_index) == {"t": True, "g": False, "p": False}

    disabled = _graph(*nodes[:1], {**nodes[1], "enabled": False}, nodes[2], edges=edges)
    disabled_fp = content_hashes(disabled, catalog=processor_catalog)
    disabled_index = {fp.content_hash: {"content_hash": fp.content_hash, "values": {}} for fp in disabled_fp.values()}
    del disabled_index[disabled_fp["p"].content_hash]
    assert reuse_plan(disabled, disabled_fp, disabled_index) == {"t": True, "g": True, "p": False}


def test_digest_is_structural():
    assert digest({"b": [1, 2.0], "a": "x"}) == digest({"a": "x", "b": (1, 2)})
    assert digest({"a": "x"}) != digest({"a": "y"})
    assert digest("é") == digest("é")


# -- execution scope ------------------------------------------------------------------------

def test_run_scope_covers_ancestors_including_variable_producers():
    nodes = (
        _node("t1", "text", text="cat"),
        _node("style", "text", text="cinematic", variable_name="style"),
        _node("g1", "generate_image", model_type="m", prompt="$style cat", seed=1),
        _node("g2", "generate_video", model_type="v", prompt="dog"),
        _node("u", "text", text="unrelated"),
    )
    edges = [_edge("t1", "text", "g1", "prompt"), _edge("g1", "output", "g2", "image_start")]
    assert scope.run_scope(list(nodes), edges, "g2") == {"t1", "style", "g1", "g2"}
    assert scope.run_scope(list(nodes), edges, "g1") == {"t1", "style", "g1"}
    assert scope.run_scope(list(nodes), edges, "u") == {"u"}
    with pytest.raises(ValueError, match="not in the graph"):
        scope.run_scope(list(nodes), edges, "nope")

    graph = _graph(*nodes, edges=edges)
    sub = scope.induced_subgraph(graph, {"t1", "style", "g1"})
    assert [node["id"] for node in sub["nodes"]] == ["t1", "style", "g1"]
    assert [edge["id"] for edge in sub["edges"]] == [_edge("t1", "text", "g1", "prompt")["id"]]
    assert sub["name"] == graph["name"] and sub["schema"] == SCHEMA
