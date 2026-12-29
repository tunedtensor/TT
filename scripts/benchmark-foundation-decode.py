"""Compare full-prefix and cached foundation decoding, including prompt prefill.

uv run --frozen --project training/foundation python scripts/benchmark-foundation-decode.py
Pass --checkpoint DIR to use a trained FoundationGPT instead of synthetic weights.
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training/foundation/src"))
from model import FoundationGPT, generate, load_model, model_config_from_depth
from rl import sample_rollout


def compare(model, prompt, tokens, repeats, sample):
    cuda = prompt.is_cuda
    times = {False: [], True: []}
    peaks = {False: 0, True: 0}
    matches = 0
    for trial in range(repeats + 1):
        outputs = {}
        # Alternate order after warming up each path once.
        for cached in ((True, False) if trial % 2 else (False, True)):
            generator = torch.Generator(device=prompt.device).manual_seed(100 + trial)
            if cuda:
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            if sample:
                output = sample_rollout(model, prompt, tokens, generator=generator, use_cache=cached)
            else:
                output = generate(model, prompt, tokens, use_cache=cached)
            if cuda:
                torch.cuda.synchronize()
            elapsed = time.perf_counter() - start
            if trial:
                times[cached].append(elapsed)
                if cuda:
                    peaks[cached] = max(peaks[cached], torch.cuda.max_memory_allocated())
            outputs[cached] = output.cpu()
            del output
        if trial:
            matches += int(torch.equal(outputs[False], outputs[True]))
    base, fast = (tokens / statistics.median(times[k]) for k in (False, True))
    memory = f"peak MiB {peaks[False] / 2**20:.1f} -> {peaks[True] / 2**20:.1f}" if cuda else ""
    print(f"{'sample' if sample else 'greedy'} prompt={prompt.size(1)} "
          f"tokens/s {base:.1f} -> {fast:.1f} ({fast/base:.2f}x) "
          f"identical={matches}/{repeats} {memory}", flush=True)
    if not sample and matches != repeats:
        raise SystemExit("Greedy outputs diverged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--prompts", type=int, nargs="+", default=[128, 512])
    parser.add_argument("--tokens", type=int, default=24)
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    if min(*args.prompts, args.tokens, args.repeats) < 1:
        parser.error("Prompt lengths, tokens and repeats must be positive")

    torch.manual_seed(42)
    if args.checkpoint:
        model = load_model(args.checkpoint)
    else:
        model = FoundationGPT(model_config_from_depth(6, 8192, 1024))
        with torch.no_grad():
            model.tok_emb.weight.mul_(0.02)
            model.pos_emb.weight.mul_(0.02)
    model.to(args.device).eval()
    print(f"torch={torch.__version__} device={args.device} threads={torch.get_num_threads()} "
          f"tokens={args.tokens} model={model.config}", flush=True)
    for length in args.prompts:
        if length + args.tokens > model.config["sequence_length"]:
            parser.error("Choose a prompt and completion that fit the model context")
        prompt = torch.randint(model.config["vocab_size"], (1, length)).to(args.device)
        for sample in (False, True):
            compare(model, prompt, args.tokens, args.repeats, sample)


if __name__ == "__main__":
    main()
