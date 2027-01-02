import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import muse_gguf_compare as compare


def reply(content):
    return {"choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 2}}


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.tok = Mock()
        self.tok.apply_chat_template.return_value = "rendered"
        self.tok.encode.side_effect = lambda text, **kw: {"A": [3], "B": [4]}.get(text, [1, 2])
        self.holdout = {"suite": ("system", [("question", ["A", "B"], 1)])}
        self.groups = compare.cases(self.tok, self.holdout, None)
        self.case = self.groups["suite"][0]

    def test_replay_same_artifact_and_scoring(self):
        with (TemporaryDirectory() as tmp, patch.object(compare.gguf, "server") as server,
              patch.object(compare.gguf, "request") as request,
              patch.object(compare.torch.cuda, "get_device_properties") as device,
              patch.object(compare.torch.cuda, "mem_get_info", return_value=(30, 100)),
              patch.object(compare.subprocess, "check_output", return_value="version: test")):
            device.return_value = Mock(is_integrated=False)
            device.return_value.name = "test"
            model = Path(tmp) / "model.gguf"
            model.write_bytes(b"test")
            request.side_effect = [
                {"tokens": [4], "truncated": False, "tokens_evaluated": 2},
                {"prompt": "rendered"}, {"tokens": [1, 2]}, reply("A"),
            ]
            report = compare.replay(Path("server"), model, Path(tmp), self.groups, self.tok, None)
            self.assertEqual([c.args[1] for c in server.call_args_list], [model, model])
            raw, template, tokenize, chat = request.call_args_list
            self.assertEqual(raw.args[1]["prompt"], [1, 2])
            self.assertEqual(template.args[2], "/apply-template")
            self.assertEqual(tokenize.args[2], "/tokenize")
            self.assertEqual(tokenize.args[1], {"content": "rendered", "add_special": True, "parse_special": True})
            self.assertEqual(chat.args[2], "/v1/chat/completions")
            self.assertEqual(chat.args[1]["messages"], self.case.messages)
            self.assertEqual(chat.args[1]["logit_bias"], {"3": 100, "4": 100})
            self.assertEqual(report["chat"]["peak_device_used_bytes"], 70)
            self.assertEqual(report["chat"]["suites"]["suite"]["issues"], {})
            self.assertEqual(report["chat_vs_raw"]["suite"]["newly_wrong"], 1)
            json.dumps(report)

    def test_generated_parity_and_delimiter(self):
        evaluation = Mock()
        evaluation.cases = [{"key": "crux/1", "group": "crux", "prompt": "question"}]
        evaluation.check.return_value = False
        groups = compare.cases(self.tok, {}, evaluation)
        with patch.object(compare.gguf, "request", side_effect=[
            {"prompt": "text"}, {"tokens": [2, 1]}, reply("answer<|eot|>"),
        ]) as request:
            result = compare.measure("local", groups, self.tok, evaluation, "chat")
            self.assertNotIn("logit_bias", request.call_args.args[1])
            self.assertEqual(result["crux"]["issues"]["crux/1"], ["token_mismatch", "delimiter"])
            evaluation.check.assert_called_once_with("crux/1", "answer<|eot|>")

    def test_malformed_chat_fails_closed(self):
        for response in (reply(None), reply(""), reply("C"), {"choices": []}, reply("B<|message|>")):
            with self.subTest(response=response), patch.object(compare.gguf, "request", side_effect=[
                {"prompt": "text"}, {"tokens": [1, 2]}, response,
            ]):
                result = compare.measure("local", self.groups, self.tok, None, "chat")["suite"]
                self.assertIn("malformed", result["issues"]["suite/0"])
                self.assertEqual(result["correct"], 0)

    def test_rejects_truncation_before_chat_completion(self):
        with patch.object(compare.gguf, "request", side_effect=[
            {"prompt": "text"}, {"tokens": [1] * compare.gguf.CONTEXT},
        ]):
            with self.assertRaisesRegex(ValueError, "truncate"):
                compare.chat("local", self.case)

    def test_rejects_changed_holdout(self):
        with (TemporaryDirectory() as tmp, patch.object(compare, "samples", return_value=({}, self.holdout)),
              patch.object(compare.torch.cuda, "device_count", return_value=1),
              patch.object(sys, "argv", ["compare", "--run", tmp, "--base", tmp, "--benchmarks-dir", tmp,
                                         "--server", "binary", "--output", "out"])):
            (Path(tmp) / "report.json").write_text(json.dumps({
                "spec": {"base_model": compare.muse.MODEL_ID, "revision": compare.muse.REVISION,
                         "quantization": "q4_k_m", "evaluation": {"examples_per_suite": 1, "seeds": [1, 2]}},
                "holdout": {"packed": {"suites": {"suite": {"items_sha256": "changed"}}}},
            }))
            with self.assertRaisesRegex(ValueError, "Holdout differs"):
                compare.main()
