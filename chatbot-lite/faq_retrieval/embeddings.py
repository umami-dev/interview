"""Text embeddings with multilingual-e5-small, run locally via fastembed (ONNX, no torch).

The model is downloaded into `$FAQ_MODEL_DIR` (default `./models`) by `download_model()`; `task vendor.embedding`
runs it once in Docker and the image build copies the result in. e5 models expect a "query: " / "passage: " prefix on the text.
"""

from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

from faq_retrieval.config import get_settings

MODEL_NAME = "intfloat/multilingual-e5-small"
DIM = 384


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    # fastembed's built-in list only has e5-large, so register the small model's ONNX export.
    try:
        TextEmbedding.add_custom_model(
            model=MODEL_NAME,
            pooling=PoolingType.MEAN,
            normalization=True,
            sources=ModelSource(hf=MODEL_NAME),
            dim=DIM,
            model_file="onnx/model.onnx",
        )
    except ValueError:  # already registered in this process
        pass
    return TextEmbedding(model_name=MODEL_NAME, cache_dir=get_settings().faq_model_dir)


def download_model() -> None:
    """Fetch the model into the cache dir (no-op if already there) and run a smoke embedding."""
    embed_message("warmup")


def embed_message(message: str) -> np.ndarray:
    """Embed a user message as an e5 query."""
    return next(iter(_model().embed([f"query: {message}"])))


def embed_questions(questions: list[str]) -> np.ndarray:
    """Embed FAQ questions -> (n, DIM). Also "query: "-prefixed: e5 recommends the same prefix on both
    sides for symmetric question-to-question matching."""
    return np.stack(list(_model().embed([f"query: {q}" for q in questions])))
