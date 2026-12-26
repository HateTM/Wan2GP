# WanGP Cockpit — Prompt Engineer (deferred node)

> **Status: not available in Cockpit 2.1.** The native graph engine lists `prompt_engineer` as a *deferred* node type (`graph/ir.py`, `DEFERRED_NODE_REASONS`) with the reason "Depends on the fork's AI runtime; deferred to a later release." Deferred nodes are not shown in the Workflow palette, and a graph that contains one fails validation. The text below describes the WanFlow-era node and the intended behaviour; it is kept so the feature can be picked up later.
>
> The executable node that rewrites a prompt today is **Prompt Enhancer** (`prompt_enhancer`), which calls WanGP's own prompt enhancer engine.

## Intended behaviour

The Prompt Engineer node prepares image and video prompts from an idea and
optional reference image(s). It reuses the existing WanGP AI Analyze runtime,
not a separate LLM service.

1. Open Cockpit → Workflow and add Prompt Engineer under AI.
2. Enter an idea in Inspector, or connect Text to the idea port.
3. Optionally connect Input Image to images (variadic input).
4. Choose Image, Video or Both and select one of WanGP's native AI model options.
5. Connect image_prompt to Generate Image.prompt and/or video_prompt to Generate Video.prompt.
6. Choose installed generation models, Save and Run workflow normally.

Both mode returns two distinct TEXT outputs from a single AI request. Image
and Video modes expose only their relevant output port. Reference images
are treated as initial frames for video prompts. Output validation rejects
empty or malformed dual prompts instead of passing them to the renderer.

On 12 GB VRAM prefer native 4B AI models and use WanGP offload controls
before launching a large image/video checkpoint. This feature does not
automatically install a huihui-ai model or select arbitrary HF checkpoints.

Limitations: requires a compatible WanGP AI runtime; full GPU acceptance must
be measured on the target computer.
