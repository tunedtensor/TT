import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import torch

from transformers import AutoConfig, AutoModelForCausalLM

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from compression_codec import decode, encode, export, load, restore_int4


class CodecTest(unittest.TestCase):
    def test_fast_loader_matches_training_and_preserves_tied_weights(self):
        cfg = AutoConfig.for_model(
            "qwen3_5_text", vocab_size=4112, hidden_size=128, intermediate_size=256,
            num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=1, head_dim=64,
            linear_key_head_dim=64, linear_value_head_dim=64, linear_num_key_heads=2,
            linear_num_value_heads=2, layer_types=["linear_attention", "full_attention"],
            tie_word_embeddings=True, rope_parameters={"rope_type": "default", "rope_theta": 10000.0},
        )
        teacher = AutoModelForCausalLM.from_config(cfg, dtype=torch.bfloat16)
        with TemporaryDirectory() as root:
            path = Path(root) / "model"
            export(teacher, Mock(), path, ternary=True)
            embedding = teacher.model.embed_tokens.weight.detach()
            expected = decode(encode(embedding), embedding.shape)
            with patch("compression_codec.decode", wraps=decode) as calls:
                normal = load(path, device="cpu")
            # The embedding spans a full chunk and a tail, with two groups per row.
            shapes = [args[1] for args, _ in calls.call_args_list]
            self.assertIn((4096, 128), shapes)
            self.assertIn((16, 128), shapes)
            self.assertNotIn(embedding.shape, shapes)
            self.assertIs(normal.lm_head.weight, normal.model.embed_tokens.weight)
            self.assertTrue(torch.equal(expected.view(torch.uint8), normal.lm_head.weight.view(torch.uint8)))
            with torch.inference_mode():
                fast = load(path, device="cpu")
                self.assertIs(fast.lm_head.weight, fast.model.embed_tokens.weight)
                for tensors in ("named_parameters", "named_buffers"):
                    original, reloaded = (dict(getattr(m, tensors)()) for m in (normal, fast))
                    self.assertEqual(original.keys(), reloaded.keys())
                    for name, tensor in original.items():
                        self.assertTrue(torch.equal(tensor, reloaded[name]), name)

    def test_int4_restore_rejects_extra_packed_groups(self):
        fields = encode(torch.zeros(129, 128))
        dst = torch.empty(128, 128, dtype=torch.bfloat16)
        with self.assertRaisesRegex(ValueError, "INT4 group count"):
            restore_int4(dst, fields, stage=False)

    def test_integer_grid(self):
        x = torch.arange(16).repeat(128, 4).bfloat16()
        packed = encode(x)
        self.assertEqual(packed["int4"][0, :2].tolist(), [16, 50])
        torch.testing.assert_close(decode(packed, x.shape), x)

    def test_constants(self):
        for value in (0, 1, -1):
            x = torch.full((128, 64), value, dtype=torch.bfloat16)
            for ternary in (True, False):
                torch.testing.assert_close(decode(encode(x, ternary), x.shape), x)

    def test_trit_packing_across_chunks(self):
        x = torch.randint(-1, 2, (4097, 64), generator=torch.Generator().manual_seed(1)).bfloat16()
        packed = encode(x, True)
        self.assertEqual(packed["trits"].numel(), (x.numel() + 4) // 5)
        torch.testing.assert_close(decode(packed, x.shape), x)

    def test_sensitive_parameters(self):
        for x in (torch.ones(128), torch.ones(16, 2048), torch.ones(6144, 1, 4)):
            torch.testing.assert_close(decode(encode(x), x.shape), x)


if __name__ == "__main__":
    unittest.main()
