from openai import OpenAI

from text_based.config import settings

client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
EMBEDDING_MODEL = "text-embedding-3-small"


def embed(texts: list[str]) -> list[list[float]]:
    _data = client.embeddings.create(model=EMBEDDING_MODEL, input=texts).data
    lst_of_vector = []
    for _embed in _data:
        lst_of_vector.append(_embed.embedding)
    return lst_of_vector
