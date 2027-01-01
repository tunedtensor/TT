"""Replay a completed Muse GGUF benchmark against a trusted llama-server build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import random
import re
import statistics
import subprocess
from threading import Event
import time

import torch

from compress import digest, samples
from compression_metrics import paired
import muse_compression as muse
import muse_eval
import muse_gguf as gguf


@dataclass
class Case:
    key: str
    messages: list
    ids: list
    limit: int
    labels: dict
    target: str | None


def cases(tok, holdout, evaluation):
    groups = {}
    for suite, (system, items) in holdout.items():
        groups[suite] = []
        for index, (question, labels, gold) in enumerate(items):
            messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
            choices = {}
            for label in labels:
                token, = tok.encode(label, add_special_tokens=False)
                choices[token] = label
            groups[suite].append(Case(f"{suite}/{index}", messages, gguf.prompt(tok, messages),
                                      1, choices, labels[gold]))
    if evaluation:
        for row in evaluation.cases:
            messages = [{"role": "user", "content": row["prompt"]}]
            group = row["group"]
            groups.setdefault(group, []).append(Case(row["key"], messages, gguf.prompt(tok, messages),
                                                     muse_eval.settings[group][1], {}, None))
    return groups


def chat(address, case):
    payload = {"messages": case.messages, "max_tokens": case.limit, "temperature": 0,
               "seed": 42, "cache_prompt": False, "stream": False}
    if case.labels:
        payload["logit_bias"] = {str(token): 100.0 for token in case.labels}
    rendered = gguf.request(address, payload, "/apply-template")["prompt"]
    ids = gguf.request(address, {"content": rendered, "add_special": True, "parse_special": True},
                       "/tokenize")["tokens"]
    if not ids or len(ids) + case.limit > gguf.CONTEXT:
        raise ValueError(f"Refusing to truncate chat prompt for {case.key}")
    start = time.perf_counter()
    response = gguf.request(address, payload, "/v1/chat/completions")
    elapsed = time.perf_counter() - start
    issues = []
    if ids != case.ids:
        issues.append("token_mismatch")
    if (response.get("usage") or {}).get("prompt_tokens") != len(ids):
        issues.append("prompt_length_mismatch")
    choices = response.get("choices") or []
    choice = choices[0] if isinstance(choices, list) and len(choices) == 1 else {}
    if not isinstance(choice, dict):
        choice = {}
    message = choice.get("message")
    if not isinstance(message, dict):
        message = {}
    content = message.get("content")
    if (message.get("role") != "assistant" or message.get("tool_calls")
            or choice.get("finish_reason") not in ("stop", "length")
            or not isinstance(content, str) or not content.strip()
            or (case.labels and content not in case.labels.values())):
        issues.append("malformed")
    return content if isinstance(content, str) else "", elapsed, issues


def raw(address, case, tok):
    start = time.perf_counter()
    tokens = gguf.predict(address, case.ids, case.limit, list(case.labels))
    elapsed = time.perf_counter() - start
    if case.labels:
        return case.labels[tokens[0]], elapsed, []
    end = next((i for i, token in enumerate(tokens) if token in (200001, 200008)), len(tokens))
    return tok.decode(tokens[:end], skip_special_tokens=False), elapsed, []


def measure(address, groups, tok, evaluation, endpoint):
    results = {}
    random.seed(42)
    for group, rows in groups.items():
        timings, issues, outcomes = [], {}, ""
        for case in rows:
            if endpoint == "chat":
                text, elapsed, flags = chat(address, case)
            else:
                text, elapsed, flags = raw(address, case, tok)
            if re.search(r"<\|[^|\n]+\|>|^\s*(?:assistant )?to=user\b", text):
                flags.append("delimiter")
            if flags:
                issues[case.key] = flags
            correct = text == case.target if case.labels else bool(text) and evaluation.check(case.key, text)
            outcomes += "1" if correct and "malformed" not in flags else "0"
            timings.append(elapsed * 1000)
        results[group] = {
            "correct": outcomes.count("1"), "total": len(rows), "outcomes": outcomes,
            "accuracy_pct": 100 * outcomes.count("1") / len(rows),
            "median_ms": statistics.median(timings), "issues": issues,
        }
        print(endpoint, group, outcomes.count("1"), "/", len(rows), flush=True)
    return results


def sample_memory(stop):
    # The server is a separate process. PyTorch allocator counters would miss it.
    peak = 0
    while True:
        free, total = torch.cuda.mem_get_info()
        peak = max(peak, total - free)
        if stop.wait(0.1):
            return peak


def replay(binary, model, output, groups, tok, evaluation):
    device = torch.cuda.get_device_properties(0)
    report = {"device": device.name, "integrated": device.is_integrated,
              "server_version": subprocess.check_output([str(binary), "--version"],
                                                        stderr=subprocess.STDOUT, text=True).strip(),
              "prompts_sha256": digest([[c.key, c.ids] for rows in groups.values() for c in rows])}
    with model.open("rb") as file:
        report["gguf_sha256"] = hashlib.file_digest(file, "sha256").hexdigest()
    for endpoint in ("raw", "chat"):
        stop = Event()
        with ThreadPoolExecutor(1) as pool:
            peak = pool.submit(sample_memory, stop)
            try:
                with gguf.server(binary, model, output / f"{endpoint}.log") as address:
                    suites = measure(address, groups, tok, evaluation, endpoint)
            finally:
                stop.set()
            report[endpoint] = {"suites": suites, "peak_device_used_bytes": peak.result()}
    report["chat_vs_raw"] = {
        suite: paired(raw_score["outcomes"], report["chat"]["suites"][suite]["outcomes"])
        for suite, raw_score in report["raw"]["suites"].items()
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "base", "benchmarks-dir", "server", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    original = json.loads((args.run / "report.json").read_text())
    spec = original["spec"]
    if (spec["base_model"] != muse.MODEL_ID or spec["revision"] != muse.REVISION
            or spec["quantization"] != "q4_k_m"):
        raise ValueError("Expected a pinned Muse Q4_K_M run")
    if torch.cuda.device_count() != 1:
        raise RuntimeError("Expose one CUDA device for comparable memory measurements")
    config = spec["evaluation"]
    _, holdout = samples(args.benchmarks_dir, config["examples_per_suite"], config["seeds"])
    expected = original["holdout"]["packed"]["suites"]
    if holdout.keys() != expected.keys() or any(
        digest(data) != expected[name]["items_sha256"] for name, data in holdout.items()
    ):
        raise ValueError("Holdout differs from the original run")
    evaluation = muse_eval.prepare(args.benchmarks_dir / "muse-512") if config.get("generated") else None
    tok = muse.tokenizer(args.base)
    groups = cases(tok, holdout, evaluation)
    args.output.mkdir(mode=0o700)
    report = replay(args.server.resolve(strict=True), args.run / "student/model.gguf",
                    args.output, groups, tok, evaluation)
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
