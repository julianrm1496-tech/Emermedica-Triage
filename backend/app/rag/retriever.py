"""
Módulo RAG: indexa los protocolos de triage en Chroma (vector store local
embebido) y expone una función de búsqueda semántica.

Los protocolos viven en /backend/data/protocolos/*.md y son la única fuente
de "conocimiento clínico" que el agente de triage puede citar. Esto evita que
el LLM invente criterios de clasificación por fuera de lo documentado.
"""
from __future__ import annotations

import glob
import os
from functools import lru_cache
from typing import List, Tuple

import chromadb
from chromadb.utils import embedding_functions

PROTOCOLOS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data",
    "protocolos",
)

COLLECTION_NAME = "protocolos_triage"


def _load_protocol_files() -> List[Tuple[str, str]]:
    """Devuelve lista de (nombre_archivo, contenido) para cada protocolo."""
    docs = []
    for path in sorted(glob.glob(os.path.join(PROTOCOLOS_DIR, "*.md"))):
        with open(path, "r", encoding="utf-8") as f:
            docs.append((os.path.basename(path), f.read()))
    return docs


def _chunk_by_section(filename: str, content: str) -> List[Tuple[str, str]]:
    """Parte cada protocolo por secciones '## ' para chunks más precisos."""
    chunks = []
    sections = content.split("\n## ")
    for i, section in enumerate(sections):
        text = section if i == 0 else "## " + section
        text = text.strip()
        if text:
            chunk_id = f"{filename}::chunk{i}"
            chunks.append((chunk_id, text))
    return chunks


@lru_cache(maxsize=1)
def get_collection():
    """Crea (o recupera) la colección Chroma persistente e indexa si está vacía."""
    client = chromadb.PersistentClient(path=os.path.join(
        os.path.dirname(PROTOCOLOS_DIR), "chroma_db"
    ))
    embed_fn = embedding_functions.DefaultEmbeddingFunction()
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME, embedding_function=embed_fn
    )

    if collection.count() == 0:
        ids, texts, metadatas = [], [], []
        for filename, content in _load_protocol_files():
            for chunk_id, chunk_text in _chunk_by_section(filename, content):
                ids.append(chunk_id)
                texts.append(chunk_text)
                metadatas.append({"source": filename})
        if ids:
            collection.add(ids=ids, documents=texts, metadatas=metadatas)

    return collection


def buscar_protocolos_relevantes(query: str, k: int = 4) -> List[dict]:
    """
    Búsqueda semántica de fragmentos de protocolo relevantes a los síntomas
    reportados. Devuelve lista de {texto, fuente} para usar como contexto RAG
    del agente de triage.
    """
    collection = get_collection()
    results = collection.query(query_texts=[query], n_results=k)

    out = []
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    for text, meta in zip(docs, metas):
        out.append({"texto": text, "fuente": meta.get("source", "desconocido")})
    return out
