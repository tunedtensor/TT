# Muse Glimmer 1.5 30B in Q4_K_M GGUF

This recipe converts the pinned Meta checkpoint to one text-only GGUF and evaluates that file with llama.cpp. The GGUF runs independently of TT. It includes the tokenizer and a text chat template for system, user and assistant messages. Vision and tool calls are outside this recipe.

## Run the comparison

We used a 128 GB NVIDIA DGX Spark on Linux. Install Node.js 22.19 or later, uv, Git, CMake, a C++ compiler and the CUDA toolkit. Allow about 150 GB of free disk space for the original checkpoint, temporary conversion and output, plus room for dependencies. Build the tested llama.cpp revision in a trusted directory.

```sh
npm install -g @tuned-tensor/cli@0.38.0
git clone https://github.com/ggml-org/llama.cpp
export TT_LLAMA_CPP="$PWD/llama.cpp"
git -C "$TT_LLAMA_CPP" checkout 84e908c625fb60992b4cdef8180fb12fa9b4c4bf
cmake -S "$TT_LLAMA_CPP" -B "$TT_LLAMA_CPP/build" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release
cmake --build "$TT_LLAMA_CPP/build" -j 4 --target llama-quantize llama-completion llama-server llama-cli
tt pipeline run --spec builtin:muse15-30b-gguf --dry-run
tt pipeline run --spec builtin:muse15-30b-gguf --output ./muse-gguf
```

Choose a fresh output directory. The first run needs internet access. TT checks the original model revision, exports directly from unquantized weights and checks that llama.cpp can load the GGUF. The recipe skips distillation.

## Try the exported file

```sh
"$TT_LLAMA_CPP/build/bin/llama-cli" -m ./muse-gguf/student/model.gguf -c 4096
```

The tokenizer and chat template travel with the GGUF. The text template uses the original model’s low reasoning setting, omits the current date and opens the direct response channel. No external prompt file is needed.

## Read the results

Compare `bf16` and `packed` under `combined` and `generated.combined` in `muse-gguf/report.json`. The first set covers two disjoint samples of 250 questions each from ARC-Challenge, WinoGrande, HellaSwag and MMLU. The second covers 128 prompts each from GSM8K, CRUXEval-O, BFCL v3 simple and IFEval.

TT runs the original text model with Transformers, then uses a private Unix socket to score the GGUF with llama-server. Both receive the same tokenized prompts. For multiple choice the server ranks only the answer labels. The 512 greedy completions use the same graders as the BF16 run, including checksum-verified IFEval code. Differences can come from quantization and the inference runtime. Sampling, hardware and software versions matter when comparing results.

## Replay a GGUF before changing llama.cpp

The normal comparison sends token IDs to `/completion`. It bypasses server-side prompt tokenization and chat parsing. To test those paths, run the optional replay from the TT repository root after the comparison above. It reuses the exported file and checks the holdout against the original report. Each build gets a fresh output directory. The original run stays unchanged.

Set `MUSE_BASE` to the local Transformers snapshot directory for revision `4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa`. Use one idle CUDA GPU, the same drivers and build flags, and a trusted llama.cpp checkout with the release tags available. Adjust the run and cache paths if needed.

```sh
set -e
export CUDA_VISIBLE_DEVICES=0
for rev in 84e908c625fb60992b4cdef8180fb12fa9b4c4bf v1.2.0 v1.3.0; do
  tree="$PWD/llama-$rev"
  git -C "$TT_LLAMA_CPP" worktree add --detach "$tree" "$rev"
  cmake -S "$tree" -B "$tree/build" -DGGML_CUDA=ON -DCMAKE_BUILD_TYPE=Release
  cmake --build "$tree/build" -j 4 --target llama-server
  uv run --frozen --project training/adapter --group muse-eval python training/adapter/src/muse_gguf_compare.py \
    --run ./muse-gguf --base "${MUSE_BASE:?Set MUSE_BASE to the pinned snapshot}" \
    --benchmarks-dir "${TUNED_TENSOR_HOME:-$HOME/.tuned-tensor}/benchmarks" \
    --server "$tree/build/bin/llama-server" --output "./replay-$rev"
done
```

Compare the three `replay-*/report.json` files. Verify the server versions, device, GGUF hash and prompt hash first. Each endpoint runs in a fresh server with serial greedy requests. Both use the same one-token label constraints on the holdout and the same graders on the 512 generated cases when enabled.

- Check `chat.suites.*.issues` for prompt ID differences, reported prompt lengths, malformed replies and leaked control markers. The replay reconstructs chat IDs with `/apply-template` and `/tokenize` and checks the prompt count returned by `/v1/chat/completions`.
- Compare per-suite accuracy and ordered outcomes across builds. `chat_vs_raw` pairs results within one build. Inspect failures before accepting an accuracy change.
- Compare per-suite median request latency in milliseconds. Timing excludes the separate parity probes and grading. Repeat runs to confirm regressions.
- `peak_device_used_bytes` samples device-wide CUDA memory every 100 ms from server startup through evaluation. It can miss short spikes and includes other processes. On integrated GPUs such as GB10 this measures shared memory usage. It cannot isolate server VRAM.

Treat unexplained token differences, malformed replies, leaked delimiters or accuracy regressions as reasons to investigate before upgrading. Investigate repeatable latency or memory increases above 5% as well. The replay reports measurements and leaves the build selection to the reviewer.
