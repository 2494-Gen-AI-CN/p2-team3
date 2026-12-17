"""R-01: load data/docs, split, embed with Bedrock Titan v2, upsert into Chroma.

Re-running is safe: chunk ids are deterministic (``<doc_id>::chunk-<n>``), unchanged
chunks are skipped by content hash (no re-embedding cost), changed chunks are
upserted, and chunks that no longer exist are deleted.

    python -m src.ingest
"""

import hashlib
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from src import config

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


def get_vectorstore():
    from langchain_chroma import Chroma

    return Chroma(
        collection_name=config.COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(config.CHROMA_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )


def ingest() -> dict:
    chunks = load_chunks()
    store = get_vectorstore()
    existing = store.get(include=["metadatas"])
    stored_hash = {i: (m or {}).get("content_hash") for i, m in zip(existing["ids"], existing["metadatas"])}

    wanted_ids = [c.metadata["chunk_id"] for c in chunks]
    changed = [c for c in chunks if stored_hash.get(c.metadata["chunk_id"]) != c.metadata["content_hash"]]
    stale = sorted(set(stored_hash) - set(wanted_ids))

    # Small batches: each one is persisted, so a throttled run resumes where it stopped.
    for start in range(0, len(changed), config.INGEST_BATCH):
        batch = changed[start : start + config.INGEST_BATCH]
        store.add_documents(batch, ids=[c.metadata["chunk_id"] for c in batch])  # upsert
    if stale:
        store.delete(ids=stale)

    stats = {
        "documents": len({c.metadata["doc_id"] for c in chunks}),
        "chunks": len(chunks),
        "embedded_now": len(changed),
        "unchanged": len(chunks) - len(changed),
        "deleted_stale": len(stale),
        "collection_count": store._collection.count(),
    }
    return stats


if __name__ == "__main__":
    stats = ingest()
    print(
        f"Ingested {stats['documents']} documents as {stats['chunks']} chunks "
        f"({stats['embedded_now']} embedded now, {stats['unchanged']} unchanged, "
        f"{stats['deleted_stale']} stale removed). Collection holds {stats['collection_count']} chunks."
    )
