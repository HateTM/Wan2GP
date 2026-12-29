"""GPU acceptance for the shared WanGP API: generation, mid-denoise cancel,
VRAM release, model switching.

Scenario (defaults validated on RTX 5070 Ti 12 GB, 2026-11-15):
  run1  model A -- cancelled by a probe at the first denoise progress update;
        checks the graceful abort and the VRAM unload after it.
  run2  model B, short full run -- model switch right after a cancelled run.
  run3  model A, short full run -- switching back.

Model-specific defaults (resolution, guidance, prompt enhancer) come from each
model; override resolution, steps or guidance per model with the CLI flags.

Prints one "[acceptance]" line per checkpoint and a final verdict line.
Exit code 0 when every checkpoint behaves as expected, 1 otherwise.
Worker console output is suppressed by the API (callback prints live in the
job's stream events); the checkpoints below print from the main thread and
always reach the terminal.

Usage (from repo root): python plugins/wan2gp_studio/scripts/gpu_acceptance.py [--model-a TYPE] [--model-b TYPE]
"""
import argparse
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)


def vram_used_gb():
    try:
        import torch
        free, total = torch.cuda.mem_get_info()
        return (total - free) / 2**30
    except Exception:
        return -1.0


class Probe:
    def __init__(self):
        self.job = None

    def on_progress(self, update):
        text = (str(getattr(update, "phase", "") or "") + " " + str(getattr(update, "status", "") or "")).lower()
        if "denois" in text and self.job is not None and not self.job.cancel_requested:
            self.job.cancel()

    def on_status(self, status):
        pass


def main():
    parser = argparse.ArgumentParser(description=(__doc__ or "WanGP Cockpit GPU acceptance").splitlines()[0])
    parser.add_argument("--model-a", default="flux2_klein_4b", help="model cancelled mid-denoise and reused in run3")
    parser.add_argument("--model-b", default="flux2_klein_base_4b", help="model switched to for run2")
    parser.add_argument("--resolution-a", default=None, help="override model A resolution (default: model settings)")
    parser.add_argument("--resolution-b", default=None, help="override model B resolution (default: model settings)")
    parser.add_argument("--steps-a", type=int, default=4)
    parser.add_argument("--steps-b", type=int, default=4)
    parser.add_argument("--guidance-a", type=float, default=None, help="override model A guidance (default: model settings)")
    parser.add_argument("--guidance-b", type=float, default=None, help="override model B guidance (default: model settings)")
    parser.add_argument("--timeout", type=int, default=600, help="per-run timeout in seconds")
    parser.add_argument("--vram-drift-gb", type=float, default=0.3, help="tolerated VRAM growth over the baseline")
    args = parser.parse_args()

    from shared.api import init

    session = init(console_output=False)

    def make_settings(model_type, prompt, resolution, steps, guidance, seed):
        settings = session.get_default_settings(model_type)
        settings.update(prompt=prompt, batch_size=1, seed=seed, prompt_enhancer="", image_mode=1)
        if resolution:
            settings["resolution"] = resolution
        if steps is not None:
            settings["num_inference_steps"] = steps
        if guidance is not None:
            settings["guidance_scale"] = guidance
        return settings

    baseline = vram_used_gb()
    print(f"[acceptance] VRAM used before start: {baseline:.2f} GiB", flush=True)
    failures = []

    # --- Run 1: model A, cancel at the first denoise progress update ---
    settings = make_settings(args.model_a, "a red apple on a wooden table, studio light",
                             args.resolution_a, args.steps_a, args.guidance_a, 42)
    probe = Probe()
    job = session.submit_task(settings, callbacks=probe)
    probe.job = job
    t0 = time.time()
    while not job.done and time.time() - t0 < args.timeout:
        time.sleep(2)
    result = job.result()
    cancelled = job.cancel_requested and any("cancel" in str(e).lower() for e in result.errors)
    print(f"[acceptance] run1 done={job.done} cancel_requested={job.cancel_requested} "
          f"elapsed={time.time()-t0:.1f}s errors={[str(e) for e in result.errors]}", flush=True)
    if not job.done or not cancelled:
        failures.append("run1: expected a graceful mid-denoise cancellation")
    time.sleep(8)
    vram = vram_used_gb()
    print(f"[acceptance] VRAM after run1 cancel+unload: {vram:.2f} GiB", flush=True)
    if vram < 0 or vram > baseline + args.vram_drift_gb:
        failures.append(f"run1: VRAM {vram:.2f} GiB did not return near the {baseline:.2f} GiB baseline")

    # --- Run 2: switch to model B, short full run ---
    settings2 = make_settings(args.model_b, "a small cottage in a pine forest, morning mist",
                              args.resolution_b, args.steps_b, args.guidance_b, 7)
    res2 = session.run_task(settings2)
    print(f"[acceptance] run2 files={len(res2.generated_files)} errors={[str(e) for e in res2.errors]}", flush=True)
    if not res2.generated_files or res2.errors:
        failures.append("run2: expected a generated file without errors")
    time.sleep(5)
    vram = vram_used_gb()
    print(f"[acceptance] VRAM after run2: {vram:.2f} GiB", flush=True)
    if vram < 0 or vram > baseline + args.vram_drift_gb:
        failures.append(f"run2: VRAM {vram:.2f} GiB grew beyond the {baseline:.2f} GiB baseline")

    # --- Run 3: switch back to model A, full run ---
    settings3 = make_settings(args.model_a, "a sailboat on a calm lake at sunset",
                              args.resolution_a, args.steps_b, args.guidance_a, 9)
    res3 = session.run_task(settings3)
    print(f"[acceptance] run3 files={len(res3.generated_files)} errors={[str(e) for e in res3.errors]}", flush=True)
    if not res3.generated_files or res3.errors:
        failures.append("run3: expected a generated file without errors")
    time.sleep(5)
    vram = vram_used_gb()
    print(f"[acceptance] VRAM after run3: {vram:.2f} GiB", flush=True)
    if vram < 0 or vram > baseline + args.vram_drift_gb:
        failures.append(f"run3: VRAM {vram:.2f} GiB grew beyond the {baseline:.2f} GiB baseline")

    if failures:
        for failure in failures:
            print(f"[acceptance] FAIL {failure}", flush=True)
        return 1
    print("[acceptance] PASS", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
