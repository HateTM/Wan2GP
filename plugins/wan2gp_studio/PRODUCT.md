# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

WanGP Cockpit primarily serves experienced users of local WanGP, ComfyUI
and other media generation tools. They experiment with models and settings,
build repeatable pipelines and reuse outputs across runs.

Newcomers are a secondary audience. Use progressive disclosure to make a
first run approachable while keeping expert controls available and discoverable.

## Product Purpose

WanGP Cockpit is a professional local workspace for generating images, video
and audio, building visual workflows, managing results and using capabilities
from the WanGP ecosystem. Users can iterate on a single generation or automate
a multi-step process, then find and reuse the results in the same workspace.

## Positioning

Generate and Workflow are equal entry points. Both use the running WanGP
instance and share Media Center. Cockpit combines interactive experimentation
with visual automation without requiring users to manage a second generation
runtime or transfer outputs between separate applications.

## Operating Context

- **Generate** supports interactive experiments. Choose a model and preset,
  edit prompts and parameters, attach media, run a job and inspect the result.
  The JSON editor and 3D Pose & Camera provide additional control.
- **Scene Studio** is a native 18+ prompt builder for MiniMax H3 Ref2Vid
  storyboards. A generated prompt can be sent straight to Generate on an H3
  Ref2VA model.
- **Workflow** supports complex, reproducible and automated pipelines.
  Build and save node graphs, reuse templates and blocks, run up to a selected
  node or retry from a failed node. Output reuse is opt-in. Random-seed nodes
  and their dependents run again.
- **Media Center** brings results from both paths together. Search and filter
  outputs, inspect them in the lightbox, upload inputs or use SendTo to pass
  media to a supported destination. Generate also accepts Media Center items
  directly in its input slots.
- **Queue** tracks generation jobs and workflow runs together. Dashboard and
  Resource Center expose runtime activity and resource use. Models lists model
  availability, presets and LoRAs. Plugins provides read-only health checks.
  Settings exposes version and integration information.

## Capabilities and Constraints

- Cockpit runs at `/cockpit/` as a React and TypeScript web app backed by a
  FastAPI plugin. It also runs inside a same-origin WanGP tab. Keep relative
  URLs working behind reverse proxies and pause polling while the tab is hidden.
- Submit generation through the existing WanGP session and queue. Keep graph
  orchestration in Cockpit's native graph engine and generation in WanGP core.
- Preserve saved workflows, stable graph identifiers and existing storage and
  export formats. The public name is **WanGP Cockpit**. Internal `studio`
  identifiers remain part of the compatibility contract.
- Build working screens directly in code using the existing architecture,
  components and design system. Choose the starting approach for landing pages
  and showcases separately for each project.

## Product Principles

1. **Professional-first, beginner-accessible.** Keep frequent actions easy to
   reach. Reveal specialized options in context without removing expert control.
2. **Local-first, native WanGP integration.** Reuse the local runtime, queue
   and core capabilities. Keep one source of truth for generation.
3. **Workflow-driven.** Give experiments and automated pipelines equal weight.
   Keep results reusable and existing workflows runnable across upgrades.
4. **Performance-aware.** Respect GPU, memory and browser limits. Load heavy
   editors on demand and avoid holding preview images or video in backend memory.
5. **Function before decoration.** Keep information dense and organized so users
   can scan parameters, run status and results without losing their place.

## Evidence on Hand

- [Feature scope and integration constraints](README.md)
- [WanGP session and web app registration](plugin.py)
- [Generate](frontend/src/features/generate/GenerateView.tsx),
  [Workflow](frontend/src/features/workflow/) and
  [Media Center](frontend/src/features/media/MediaCenterView.tsx)
- [Graph execution](graph/executor.py), [cache tests](tests/test_graph_cache.py)
  and [media handoff tests](tests/test_sendto.py)
