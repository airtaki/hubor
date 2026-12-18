"""HUBOR's model: a Llama-style transformer in MLX (PLAN.md, ground rules and phase 7).

RMSNorm, rotary position embeddings, SwiGLU feed-forward and grouped-query attention, with an untied
output layer. The configuration and the parameter names follow the Hugging Face Llama format
(`model.layers.0.self_attn.q_proj.weight`, `lm_head.weight`, `config.json` keys), so the weights can be
saved as safetensors and converted to GGUF without renaming. Rotary embeddings use the half-split
layout Hugging Face Llama uses (`traditional=False`).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import mlx.core as mx
import mlx.nn as nn
from mlx.utils import tree_flatten


@dataclass
class ModelArgs:
    vocab_size: int
    hidden_size: int
    num_hidden_layers: int
    num_attention_heads: int
    num_key_value_heads: int
    intermediate_size: int = 0  # 0: 8/3 of the width, rounded up to a multiple of 256, as in Llama
    max_position_embeddings: int = 1024
    rope_theta: float = 10_000.0
    rms_norm_eps: float = 1e-5
    tie_word_embeddings: bool = False

    def __post_init__(self) -> None:
        if not self.intermediate_size:
            self.intermediate_size = 256 * math.ceil(self.hidden_size * 8 / 3 / 256)

    @property
    def head_dim(self) -> int:
        return self.hidden_size // self.num_attention_heads

    def hf_config(self) -> dict:
        """The Hugging Face `config.json` for these settings."""
        return {"architectures": ["LlamaForCausalLM"], "model_type": "llama", **asdict(self),
                "head_dim": self.head_dim, "hidden_act": "silu", "attention_bias": False, "mlp_bias": False,
                "torch_dtype": "bfloat16"}


# Shapes by name. The parameter count in the name assumes a 32k vocabulary.
SHAPES = {
    "125m": dict(hidden_size=768, num_hidden_layers=12, num_attention_heads=12, num_key_value_heads=4),
    "336m": dict(hidden_size=1024, num_hidden_layers=24, num_attention_heads=16, num_key_value_heads=4),
    "702m": dict(hidden_size=1536, num_hidden_layers=24, num_attention_heads=12, num_key_value_heads=4),
}


class Attention(nn.Module):
    def __init__(self, a: ModelArgs):
        super().__init__()
        self.heads, self.kv_heads, self.head_dim = a.num_attention_heads, a.num_key_value_heads, a.head_dim
        self.q_proj = nn.Linear(a.hidden_size, self.heads * self.head_dim, bias=False)
        self.k_proj = nn.Linear(a.hidden_size, self.kv_heads * self.head_dim, bias=False)
        self.v_proj = nn.Linear(a.hidden_size, self.kv_heads * self.head_dim, bias=False)
        self.o_proj = nn.Linear(self.heads * self.head_dim, a.hidden_size, bias=False)
        self.rope = nn.RoPE(self.head_dim, traditional=False, base=a.rope_theta)

    def __call__(self, x: mx.array) -> mx.array:
        b, n, _ = x.shape
        q = self.q_proj(x).reshape(b, n, self.heads, self.head_dim).transpose(0, 2, 1, 3)
        k = self.k_proj(x).reshape(b, n, self.kv_heads, self.head_dim).transpose(0, 2, 1, 3)
        v = self.v_proj(x).reshape(b, n, self.kv_heads, self.head_dim).transpose(0, 2, 1, 3)
        q, k = self.rope(q), self.rope(k)
        # The fused kernel handles fewer key/value heads than query heads (grouped-query attention).
        out = mx.fast.scaled_dot_product_attention(q, k, v, scale=self.head_dim**-0.5, mask="causal")
        return self.o_proj(out.transpose(0, 2, 1, 3).reshape(b, n, -1))


class MLP(nn.Module):
    def __init__(self, a: ModelArgs):
        super().__init__()
        self.gate_proj = nn.Linear(a.hidden_size, a.intermediate_size, bias=False)
        self.up_proj = nn.Linear(a.hidden_size, a.intermediate_size, bias=False)
        self.down_proj = nn.Linear(a.intermediate_size, a.hidden_size, bias=False)

    def __call__(self, x: mx.array) -> mx.array:
        return self.down_proj(nn.silu(self.gate_proj(x)) * self.up_proj(x))


class DecoderLayer(nn.Module):
    def __init__(self, a: ModelArgs):
        super().__init__()
        self.input_layernorm = nn.RMSNorm(a.hidden_size, eps=a.rms_norm_eps)
        self.self_attn = Attention(a)
        self.post_attention_layernorm = nn.RMSNorm(a.hidden_size, eps=a.rms_norm_eps)
        self.mlp = MLP(a)

    def __call__(self, x: mx.array) -> mx.array:
        x = x + self.self_attn(self.input_layernorm(x))
        return x + self.mlp(self.post_attention_layernorm(x))


class LlamaModel(nn.Module):
    def __init__(self, a: ModelArgs):
        super().__init__()
        self.embed_tokens = nn.Embedding(a.vocab_size, a.hidden_size)
        self.layers = [DecoderLayer(a) for _ in range(a.num_hidden_layers)]
        self.norm = nn.RMSNorm(a.hidden_size, eps=a.rms_norm_eps)

    def __call__(self, tokens: mx.array) -> mx.array:
        x = self.embed_tokens(tokens)
        for layer in self.layers:
            x = layer(x)
        return self.norm(x)


class Model(nn.Module):
    def __init__(self, a: ModelArgs):
        super().__init__()
        self.args = a
        self.model = LlamaModel(a)
        self.lm_head = nn.Linear(a.hidden_size, a.vocab_size, bias=False)

    def __call__(self, tokens: mx.array) -> mx.array:
        return self.lm_head(self.model(tokens))


def count_params(model: Model) -> tuple[int, int]:
    """All parameters, and those outside the input embedding (which costs no matrix multiply)."""
    total = sum(p.size for _, p in tree_flatten(model.parameters()))
    return total, total - model.model.embed_tokens.weight.size
