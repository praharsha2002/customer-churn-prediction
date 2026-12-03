"""Two ways to find the policy chunks that answer a question.

KeywordRetriever   - TF-IDF: matches the words in the question (fast, no download).
EmbeddingRetriever - embeddings: matches the meaning of the question (needs fastembed).
Both have the same .search(question, k) method, so they can be swapped and compared.
"""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer


class KeywordRetriever:
    name = "keyword (TF-IDF)"

    def __init__(self, chunks):
        self.chunks = chunks
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform([c["text"] for c in chunks])

    def search(self, question, k=3):
        query = self.vectorizer.transform([question])
        scores = (self.matrix @ query.T).toarray().ravel()   # cosine similarity (rows are length 1)
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]


class EmbeddingRetriever:
    name = "embeddings (bge-small)"

    def __init__(self, chunks, model_name="BAAI/bge-small-en-v1.5"):
        from fastembed import TextEmbedding      # imported here so the keyword retriever works without it
        self.chunks = chunks
        self.model = TextEmbedding(model_name)
        self.matrix = np.array(list(self.model.passage_embed([c["text"] for c in chunks])))
        self.matrix /= np.linalg.norm(self.matrix, axis=1, keepdims=True)

    def search(self, question, k=3):
        query = np.array(list(self.model.query_embed([question])))[0]
        query /= np.linalg.norm(query)
        scores = self.matrix @ query                         # cosine similarity
        top = np.argsort(scores)[::-1][:k]
        return [(self.chunks[i], float(scores[i])) for i in top]
