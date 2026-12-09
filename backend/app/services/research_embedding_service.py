
from functools import lru_cache
from typing import Any, Iterable

from fastembed import TextEmbedding


DEFAULT_EMBEDDING_MODEL = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

DEFAULT_EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def _load_embedding_model(
    model_name: str,
) -> TextEmbedding:
    """
    Load the embedding model once per worker process.
    """

    return TextEmbedding(
        model_name=model_name
    )


class ResearchEmbeddingService:
    """Generate multilingual text embeddings using FastEmbed."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        expected_dimension: int = DEFAULT_EMBEDDING_DIMENSION,
        batch_size: int = 64,
        model: Any = None,
    ):
        if expected_dimension <= 0:
            raise ValueError(
                "expected_dimension must be greater than zero."
            )

        if batch_size <= 0:
            raise ValueError(
                "batch_size must be greater than zero."
            )

        self.model_name = model_name
        self.expected_dimension = expected_dimension
        self.batch_size = batch_size

        # Optional model injection makes isolated testing easier.
        self._model = model

    @property
    def model(self) -> TextEmbedding:
        if self._model is None:
            self._model = _load_embedding_model(
                self.model_name
            )

        return self._model

    def _convert_vector(
        self,
        vector: Any,
    ) -> list[float]:
        if hasattr(vector, "tolist"):
            values = vector.tolist()
        else:
            values = list(vector)

        if len(values) != self.expected_dimension:
            raise ValueError(
                "Unexpected embedding dimension. "
                f"Expected {self.expected_dimension}, "
                f"received {len(values)}."
            )

        return [
            float(value)
            for value in values
        ]

    def embed_texts(
        self,
        texts: Iterable[str],
    ) -> list[list[float]]:
        """
        Generate embeddings in batches.

        Output order always matches input order.
        """

        prepared_texts = [
            text.strip()
            for text in texts
            if isinstance(text, str) and text.strip()
        ]

        if not prepared_texts:
            return []

        embeddings = []

        for start in range(
            0,
            len(prepared_texts),
            self.batch_size,
        ):
            batch = prepared_texts[
                start:start + self.batch_size
            ]

            vectors = self.model.embed(batch)

            batch_embeddings = [
                self._convert_vector(vector)
                for vector in vectors
            ]

            if len(batch_embeddings) != len(batch):
                raise RuntimeError(
                    "Embedding model returned an "
                    "unexpected number of vectors."
                )

            embeddings.extend(batch_embeddings)

        return embeddings

    def embed_query(
        self,
        query: str,
    ) -> list[float]:
        """
        Generate an embedding for a single search query.
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                "Query cannot be empty."
            )

        embeddings = self.embed_texts([query])

        if not embeddings:
            raise RuntimeError(
                "Failed to generate query embedding."
            )

        return embeddings[0]
