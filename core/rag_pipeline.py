"""
CodeMigrate AI — RAG Pipeline (Feature 4)

Retrieval-Augmented Generation pipeline that indexes official migration
documentation and retrieves relevant snippets to ground the Coder agent's
rewrites in real, verified migration patterns.

Uses TF-IDF for lightweight operation without heavy ML dependencies.
Can be extended to use ChromaDB + sentence-transformers when available.
"""

import os
import re
import math
import json
from pathlib import Path
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Optional

from config import RAG_INDEX_DIR


@dataclass
class Document:
    """A single document chunk for the RAG index."""
    doc_id: str
    source_file: str
    title: str
    content: str
    section: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass
class RetrievalResult:
    """A single retrieval result with relevance score."""
    document: Document
    score: float
    snippet: str  # The most relevant snippet from the document

    def to_dict(self) -> dict:
        return {
            "doc_id": self.document.doc_id,
            "title": self.document.title,
            "section": self.document.section,
            "score": round(self.score, 4),
            "snippet": self.snippet,
        }


class RAGPipeline:
    """
    Retrieval-Augmented Generation pipeline.

    Indexes migration documentation and retrieves relevant snippets
    to ground LLM code generation in real migration patterns.

    Architecture:
    - Documents are split into chunks (by markdown section)
    - Each chunk is indexed using TF-IDF vectors
    - Queries return top-K most relevant chunks
    - Retrieved context is injected into the Coder agent's prompt
    """

    def __init__(self):
        self.documents: list[Document] = []
        self._tf_idf: dict[str, dict[str, float]] = {}  # doc_id → {term: tf-idf}
        self._idf: dict[str, float] = {}
        self._indexed = False

    @property
    def num_chunks(self) -> int:
        """Return the number of indexed document chunks."""
        return len(self.documents)

    def index_documents(self, doc_paths: list[str]):
        """
        Index a list of document file paths (markdown files).
        Splits documents into sections and builds TF-IDF index.
        """
        for filepath in doc_paths:
            if not os.path.isfile(filepath):
                continue

            try:
                with open(filepath, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
            except IOError:
                continue

            # Split markdown into sections
            chunks = self._split_markdown(content, filepath)
            self.documents.extend(chunks)

        # Build TF-IDF index
        if self.documents:
            self._build_index()
            self._indexed = True

    def index_directory(self, directory: str, extensions: list[str] = None):
        """Index all documents in a directory."""
        extensions = extensions or [".md", ".txt", ".rst"]
        paths = []

        for root, dirs, files in os.walk(directory):
            for filename in files:
                if any(filename.endswith(ext) for ext in extensions):
                    paths.append(os.path.join(root, filename))

        self.index_documents(paths)

    def query(self, query_text: str, top_k: int = 3) -> list[RetrievalResult]:
        """
        Query the index and return the top-K most relevant document chunks.

        Args:
            query_text: The query string (code context, error message, etc.)
            top_k: Number of results to return

        Returns:
            List of RetrievalResult objects sorted by relevance
        """
        if not self._indexed or not self.documents:
            return []

        query_terms = self._tokenize(query_text)
        query_tf = self._compute_tf(query_terms)

        # Score each document against the query
        scores = []
        for doc in self.documents:
            doc_tfidf = self._tf_idf.get(doc.doc_id, {})
            score = self._cosine_similarity(query_tf, doc_tfidf)
            if score > 0:
                scores.append((doc, score))

        # Sort by score descending
        scores.sort(key=lambda x: x[1], reverse=True)

        results = []
        for doc, score in scores[:top_k]:
            snippet = self._extract_snippet(doc.content, query_terms)
            results.append(RetrievalResult(
                document=doc,
                score=score,
                snippet=snippet,
            ))

        return results

    def get_context_for_code(self, code: str, max_tokens: int = 1500) -> str:
        """
        Get relevant migration context for a piece of code.
        Returns a formatted string suitable for LLM prompt injection.
        """
        results = self.query(code, top_k=3)
        if not results:
            return ""

        context_parts = ["## Relevant Migration Documentation\n"]
        current_tokens = 0

        for result in results:
            chunk = f"### {result.document.title}"
            if result.document.section:
                chunk += f" — {result.document.section}"
            chunk += f" (relevance: {result.score:.2f})\n"
            chunk += result.snippet + "\n"

            # Rough token estimate
            estimated_tokens = len(chunk.split()) * 1.3
            if current_tokens + estimated_tokens > max_tokens:
                break

            context_parts.append(chunk)
            current_tokens += estimated_tokens

        return "\n".join(context_parts)

    def get_statistics(self) -> dict:
        """Get index statistics."""
        return {
            "total_documents": len(self.documents),
            "total_terms": len(self._idf),
            "indexed": self._indexed,
            "sources": list(set(d.source_file for d in self.documents)),
        }

    # ── Internal Methods ─────────────────────────────────────────────────

    def _split_markdown(self, content: str, filepath: str) -> list[Document]:
        """Split a markdown file into section-based chunks."""
        chunks = []
        filename = Path(filepath).stem
        sections = re.split(r'^(#{1,3}\s+.+)$', content, flags=re.MULTILINE)

        current_title = filename
        current_section = ""
        current_content = ""
        chunk_idx = 0

        for part in sections:
            if re.match(r'^#{1,3}\s+', part):
                # Save previous chunk
                if current_content.strip():
                    chunks.append(Document(
                        doc_id=f"{filename}_{chunk_idx}",
                        source_file=filepath,
                        title=current_title,
                        content=current_content.strip(),
                        section=current_section,
                    ))
                    chunk_idx += 1

                current_section = part.strip().lstrip("#").strip()
                current_content = ""
            else:
                current_content += part

        # Save last chunk
        if current_content.strip():
            chunks.append(Document(
                doc_id=f"{filename}_{chunk_idx}",
                source_file=filepath,
                title=current_title,
                content=current_content.strip(),
                section=current_section,
            ))

        return chunks

    def _tokenize(self, text: str) -> list[str]:
        """Tokenize text into lowercase terms."""
        # Remove code block markers and special chars, keep alphanumeric + underscores
        text = re.sub(r'```[\s\S]*?```', ' ', text)
        text = re.sub(r'[^a-zA-Z0-9_.]', ' ', text.lower())
        tokens = text.split()
        # Filter out very short tokens and common stop words
        stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'be', 'to', 'of',
                      'and', 'in', 'for', 'on', 'it', 'with', 'as', 'at', 'by',
                      'or', 'if', 'not', 'this', 'that', 'from', 'has', 'have'}
        return [t for t in tokens if len(t) > 1 and t not in stop_words]

    def _compute_tf(self, terms: list[str]) -> dict[str, float]:
        """Compute term frequency for a list of terms."""
        counts = Counter(terms)
        total = len(terms) if terms else 1
        return {term: count / total for term, count in counts.items()}

    def _build_index(self):
        """Build TF-IDF index over all documents."""
        num_docs = len(self.documents)
        if num_docs == 0:
            return

        # Compute document frequency for each term
        df = Counter()
        doc_terms = {}

        for doc in self.documents:
            terms = self._tokenize(doc.content)
            doc_terms[doc.doc_id] = terms
            unique_terms = set(terms)
            for term in unique_terms:
                df[term] += 1

        # Compute smoothed IDF (standard scikit-learn / Lucene formula)
        self._idf = {
            term: math.log((num_docs + 1) / (1 + freq)) + 1.0
            for term, freq in df.items()
        }

        # Compute TF-IDF for each document
        for doc in self.documents:
            terms = doc_terms.get(doc.doc_id, [])
            tf = self._compute_tf(terms)
            self._tf_idf[doc.doc_id] = {
                term: tf_val * self._idf.get(term, 0)
                for term, tf_val in tf.items()
            }

    def _cosine_similarity(self, vec_a: dict, vec_b: dict) -> float:
        """Compute cosine similarity between two sparse vectors."""
        common_terms = set(vec_a.keys()) & set(vec_b.keys())
        if not common_terms:
            return 0.0

        dot_product = sum(vec_a[t] * vec_b[t] for t in common_terms)
        mag_a = math.sqrt(sum(v * v for v in vec_a.values()))
        mag_b = math.sqrt(sum(v * v for v in vec_b.values()))

        if mag_a == 0 or mag_b == 0:
            return 0.0

        return dot_product / (mag_a * mag_b)

    def _extract_snippet(self, content: str, query_terms: list[str],
                          max_length: int = 500) -> str:
        """Extract the most relevant snippet from a document."""
        lines = content.splitlines()
        if not lines:
            return content[:max_length]

        # Score each line by how many query terms it contains
        line_scores = []
        for i, line in enumerate(lines):
            lower_line = line.lower()
            score = sum(1 for term in query_terms if term in lower_line)
            line_scores.append((i, score))

        # Find the highest scoring line and return surrounding context
        line_scores.sort(key=lambda x: x[1], reverse=True)
        best_line_idx = line_scores[0][0] if line_scores else 0

        # Get a window around the best line
        start = max(0, best_line_idx - 2)
        end = min(len(lines), best_line_idx + 5)
        snippet = "\n".join(lines[start:end])

        return snippet[:max_length]

    def save_index(self, filepath: str = None):
        """Save the index to disk for persistence."""
        filepath = filepath or str(RAG_INDEX_DIR / "index.json")
        data = {
            "documents": [
                {
                    "doc_id": d.doc_id,
                    "source_file": d.source_file,
                    "title": d.title,
                    "content": d.content,
                    "section": d.section,
                }
                for d in self.documents
            ],
            "idf": self._idf,
            "tf_idf": self._tf_idf,
        }
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def load_index(self, filepath: str = None) -> bool:
        """Load a previously saved index."""
        filepath = filepath or str(RAG_INDEX_DIR / "index.json")
        if not os.path.isfile(filepath):
            return False

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.documents = [
                Document(**doc_data) for doc_data in data["documents"]
            ]
            self._idf = data["idf"]
            self._tf_idf = data["tf_idf"]
            self._indexed = True
            return True
        except (json.JSONDecodeError, KeyError):
            return False
