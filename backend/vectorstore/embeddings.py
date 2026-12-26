"""
all-MiniLM-L6-v2 embeddings on ONNX Runtime.

Same model and weights as the earlier sentence-transformers version, so vectors
already stored in Qdrant stay valid, but without PyTorch in memory. That is what
lets the backend fit in a 512MB instance.
"""
import threading

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from langchain_core.embeddings import Embeddings
from tokenizers import Tokenizer

MODEL_REPO = "sentence-transformers/all-MiniLM-L6-v2"
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
MAX_TOKENS = 256   # the model's own max_seq_length
BATCH_SIZE = 4     # small batches keep peak memory low


def download_model() -> tuple[str, str]:
    """Return (model, tokenizer) paths, downloading on first use. Also run at Docker build."""
    return tuple(
        hf_hub_download(MODEL_REPO, name, revision=MODEL_REVISION)
        for name in ("onnx/model.onnx", "tokenizer.json")
    )


class OnnxMiniLMEmbeddings(Embeddings):
    def __init__(self):
        self._lock = threading.Lock()
        self._session = None
        self._tokenizer = None

    def _load(self):
        # Callers run in worker threads, so guard against loading twice.
        with self._lock:
            if self._session is None:
                model_path, tokenizer_path = download_model()
                tokenizer = Tokenizer.from_file(tokenizer_path)
                tokenizer.enable_truncation(max_length=MAX_TOKENS)
                tokenizer.enable_padding()
                options = ort.SessionOptions()
                options.intra_op_num_threads = 1
                options.inter_op_num_threads = 1
                options.enable_cpu_mem_arena = False   # give memory back after each batch
                self._tokenizer = tokenizer
                self._session = ort.InferenceSession(
                    model_path, options, providers=["CPUExecutionProvider"]
                )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self._load()
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH_SIZE):
            encoded = self._tokenizer.encode_batch(texts[start:start + BATCH_SIZE])
            mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            tokens = self._session.run(None, {
                "input_ids": np.array([e.ids for e in encoded], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.array([e.type_ids for e in encoded], dtype=np.int64),
            })[0]
            # Mean pooling over real tokens, then L2 normalisation
            weights = mask[..., None].astype(np.float32)
            pooled = (tokens * weights).sum(axis=1) / weights.sum(axis=1)
            pooled /= np.linalg.norm(pooled, axis=1, keepdims=True)
            vectors.extend(pooled.tolist())
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


embeddings = OnnxMiniLMEmbeddings()
