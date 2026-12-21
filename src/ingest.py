"""R-01: split data/docs and the mirrored daily notes, embed with Bedrock Titan v2, upsert into Chroma.

Two collections: our own documents (cohort_ops_docs) and the notes (course_notes).

Re-running is safe: chunk ids are deterministic (``<doc_id>::chunk-<n>``), unchanged
chunks are skipped by content hash (no re-embedding cost), changed chunks are
upserted, and chunks that no longer exist are deleted.

    python -m src.ingest
    python -m src.ingest --save-vectors   # after refreshing the notes

Bedrock allows this account about one embedding call a second, so the notes' embeddings are
kept in data/notes_vectors.npz and only new or changed text is embedded.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from src import config
from src.notes_chunks import load_notes_chunks

REQUIRED_META = ("id", "title", "doc_type", "category", "week", "effective_date")


def parse_doc(path: Path) -> tuple[dict, str]:
    """Split a Markdown file into its front-matter fields and its body."""
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.name}: missing front matter")
    header, body = text[4:].split("\n---\n", 1)
    meta = {}
    for line in header.splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    missing = [k for k in REQUIRED_META if not meta.get(k)]
    if missing:
        raise ValueError(f"{path.name}: front matter lacks {missing}")
    return meta, body.strip()


def load_chunks(docs_dir: Path = config.DOCS_DIR) -> list[Document]:
    """Split each document at its ## headings, then by size when a section is long."""
    by_heading = MarkdownHeaderTextSplitter([("#", "h1"), ("##", "section")], strip_headers=True)
    by_size = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
    )
    chunks: list[Document] = []
    for path in sorted(docs_dir.glob("*.md")):
        meta, body = parse_doc(path)
        pieces = by_size.split_documents(by_heading.split_text(body))
        for i, piece in enumerate(pieces):
            section = piece.metadata.get("section", "Overview")
            # Title and section travel inside the text so a chunk still makes sense alone.
            content = f"{meta['title']} — {section}\n{piece.page_content}"
            chunks.append(
                Document(
                    page_content=content,
                    metadata={
                        "doc_id": meta["id"],
                        "title": meta["title"],
                        "doc_type": meta["doc_type"],
                        "category": meta["category"],
                        "week": str(meta["week"]),
                        "effective_date": meta["effective_date"],
                        "source": meta.get("source", ""),
                        "section": section,
                        "chunk_index": i,
                        "chunk_id": f"{meta['id']}::chunk-{i}",
                        "content_hash": hashlib.sha256(content.encode()).hexdigest()[:16],
                    },
                )
            )
    return chunks


def get_embeddings():
    from botocore.config import Config
    from langchain_aws import BedrockEmbeddings

    return BedrockEmbeddings(
        model_id=config.EMBED_MODEL_ID,
        region_name=config.AWS_REGION,
        credentials_profile_name=config.AWS_PROFILE,
        config=Config(retries=config.BOTO_RETRIES),
    )


def get_vectorstore(collection: str = config.COLLECTION_NAME):
    from langchain_chroma import Chroma

    return Chroma(
        collection_name=collection,
        embedding_function=get_embeddings(),
        persist_directory=str(config.CHROMA_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )


def saved_vectors(path: Path = config.NOTES_VECTORS) -> dict[str, list[float]]:
    """Embeddings kept in the repository, by the hash of the text they belong to."""
    if not path.exists():
        return {}
    with np.load(path, allow_pickle=False) as saved:
        return dict(zip(saved["hashes"].tolist(), saved["vectors"].astype("float32").tolist()))


def save_vectors(path: Path = config.NOTES_VECTORS) -> int:
    """Write the notes collection's embeddings to the repository (half precision, about 4 MB)."""
    rows = get_vectorstore(config.NOTES_COLLECTION_NAME)._collection.get(include=["embeddings", "metadatas"])
    order = np.argsort(rows["ids"])  # a stable order keeps the file unchanged when nothing changed
    hashes = np.array([m["content_hash"] for m in rows["metadatas"]])[order]
    np.savez_compressed(path, hashes=hashes, vectors=np.asarray(rows["embeddings"], dtype="float16")[order])
    return len(hashes)


def ingest(collection: str, chunks: list[Document], saved: dict[str, list[float]] | None = None) -> dict:
    saved = saved or {}
    store = get_vectorstore(collection)
    existing = store.get(include=["metadatas"])
    stored_hash = {i: (m or {}).get("content_hash") for i, m in zip(existing["ids"], existing["metadatas"])}

    wanted_ids = [c.metadata["chunk_id"] for c in chunks]
    changed = [c for c in chunks if stored_hash.get(c.metadata["chunk_id"]) != c.metadata["content_hash"]]
    stale = sorted(set(stored_hash) - set(wanted_ids))

    reused = [c for c in changed if c.metadata["content_hash"] in saved]
    for start in range(0, len(reused), 500):
        batch = reused[start : start + 500]
        store._collection.upsert(
            ids=[c.metadata["chunk_id"] for c in batch],
            embeddings=[saved[c.metadata["content_hash"]] for c in batch],
            documents=[c.page_content for c in batch],
            metadatas=[c.metadata for c in batch],
        )

    # Small batches: each one is persisted, so a throttled run resumes where it stopped.
    to_embed = [c for c in changed if c.metadata["content_hash"] not in saved]
    for start in range(0, len(to_embed), config.INGEST_BATCH):
        batch = to_embed[start : start + config.INGEST_BATCH]
        store.add_documents(batch, ids=[c.metadata["chunk_id"] for c in batch])  # upsert
    if stale:
        store.delete(ids=stale)

    stats = {
        "documents": len({c.metadata["doc_id"] for c in chunks}),
        "chunks": len(chunks),
        "embedded_now": len(to_embed),
        "reused": len(reused),
        "unchanged": len(chunks) - len(changed),
        "deleted_stale": len(stale),
        "collection_count": store._collection.count(),
    }
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-vectors", action="store_true", help="write the notes' embeddings to the repository")
    args = parser.parse_args()
    for name, chunks, saved in (
        (config.COLLECTION_NAME, load_chunks(), {}),
        (config.NOTES_COLLECTION_NAME, load_notes_chunks(), saved_vectors()),
    ):
        stats = ingest(name, chunks, saved)
        print(
            f"{name}: ingested {stats['documents']} documents as {stats['chunks']} chunks "
            f"({stats['embedded_now']} embedded now, {stats['reused']} from saved vectors, "
            f"{stats['unchanged']} unchanged, {stats['deleted_stale']} stale removed). Collection holds {stats['collection_count']} chunks."
        )
    if args.save_vectors:
        print(f"Saved {save_vectors()} embeddings to {config.NOTES_VECTORS.relative_to(config.ROOT)}")
