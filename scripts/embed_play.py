import math
from openai import OpenAI
from text_based.config import settings

client = OpenAI(api_key=settings.openai_api_key.get_secret_value())

sentences = [
    "我推开了生锈的铁门",
    "我撞开了那扇破旧的大门",
    "今天股市大涨",
    "地牢里弥漫着潮湿的霉味",
]


def embed(texts: list[str]) -> list[list[float]]:
    # TODO 1: 一次调用拿到所有向量，返回「向量列表」（顺序和输入一致）
    _data = client.embeddings.create(model="text-embedding-3-small", input=texts).data
    lst_of_vector = []
    for _embed in _data:
        lst_of_vector.append(_embed.embedding)
    return lst_of_vector


def cosine(a: list[float], b: list[float]) -> float:
    # TODO 2: 点积 / (|a| * |b|)
    # 提示：zip 把两个列表对齐，sum 求和，math.sqrt 开方
    dot_sum = 0
    sqr_sum_a = 0
    sqr_sum_b = 0
    for _a, _b in zip(a, b):
        dot_sum += _a * _b
    for _a in a:
        sqr_sum_a += _a * _a
    for _b in b:
        sqr_sum_b += _b * _b
    absolute_a = math.sqrt(sqr_sum_a)
    absolute_b = math.sqrt(sqr_sum_b)
    return dot_sum / (absolute_a * absolute_b)


# TODO 3: 打印一个向量的长度（应该是 1536）
embeded_list = embed(sentences)
print(len(embeded_list[0]))
# TODO 4: 把所有「两两一对」的相似度打印出来
for i in range(len(embeded_list)):
    for j in range(i + 1, len(embeded_list)):
        print(f"第{i + 1}和第{j + 1}句: {cosine(embeded_list[i], embeded_list[j])}")
