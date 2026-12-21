"""R-02 retrieval and the R-03 grounded answer with its citation check.

Search type: MMR (k=4 of fetch_k=12). The documents are short and several share
vocabulary (eleven weekly schedules, a dozen policies), so plain similarity often
returns four chunks of the same or near-identical pages; MMR keeps the most relevant
chunk and then prefers chunks that add something new. Four chunks cover a whole
policy's clauses plus one neighbour while keeping each Nova Lite call small.

The daily notes are a second collection with its own top 3 (``retrieve_notes``), so neither
set can crowd out the other.

Metadata: ``doc_type`` filters ops-route retrieval to policies (the R-16 change), and
``doc_id · doc_type · week`` is shown beside every answer.
"""

import html
from functools import lru_cache
from threading import Lock
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from src import config
from src.llm import structured


_opening = Lock()


@lru_cache(maxsize=2)
def _open_store(collection: str):
    from src.ingest import get_vectorstore

    store = get_vectorstore(collection)
    if store._collection.count() == 0:
        raise RuntimeError(f"The Chroma collection {collection} is empty. Run `python -m src.ingest` first.")
    return store


def _store(collection: str):
    with _opening:  # Chroma's first open fails when two requests make it at the same moment
        return _open_store(collection)


def retrieve(
    query: str,
    doc_type: str | None = None,
    k: int = config.RETRIEVER_K,
    collection: str = config.COLLECTION_NAME,
) -> list[dict]:
    search_kwargs = {"k": k, "fetch_k": config.RETRIEVER_FETCH_K, "lambda_mult": config.RETRIEVER_LAMBDA}
    if doc_type:
        search_kwargs["filter"] = {"doc_type": doc_type}
    retriever = _store(collection).as_retriever(search_type="mmr", search_kwargs=search_kwargs)
    return [
        {
            "doc_id": d.metadata["doc_id"],
            "chunk_id": d.metadata["chunk_id"],
            "doc_type": d.metadata["doc_type"],
            "week": d.metadata["week"],
            "title": d.metadata["title"],
            "section": d.metadata.get("section", ""),
            "url": source_url(d.metadata.get("source", "")),
            "text": d.page_content,
        }
        for d in retriever.invoke(query)
    ]


def retrieve_notes(query: str, k: int = config.NOTES_K) -> list[dict]:
    """The daily notes. Only questions about the course use this; record requests never do."""
    return retrieve(query, k=k, collection=config.NOTES_COLLECTION_NAME)


class QuestionTopic(BaseModel):
    """What a general question is about."""

    topic: Literal["lesson", "program"] = Field(description="lesson or program, as defined in the instructions.")


TOPIC_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Label a question sent to the help desk of a Gen-AI Python training program.\n"
            "- lesson: it asks what a technical concept, tool, library, command or piece of code is, how it "
            "works, what it does, why it is used, or how two of them compare.\n"
            "- program: everything else, such as which week covers something, what a week covers, the schedule, "
            "dates, projects, exams, policies, refunds, fees, rules, contacts, people or links.",
        ),
        ("human", "{question}"),
    ]
)


def is_lesson_question(question: str) -> bool:
    """Only lesson questions search the notes: the model labels the question, code acts on the label."""
    return (TOPIC_PROMPT | structured(QuestionTopic)).invoke({"question": question}).topic == "lesson"


def format_context(docs: list[dict]) -> str:
    return "\n\n".join(
        f"[doc_id: {d['doc_id']} | doc_type: {d['doc_type']} | week: {d['week']}]\n{d['text']}" for d in docs
    )


def source_url(source: str) -> str | None:
    """The public page a document came from. Our synthetic policies have none."""
    return source if source.startswith(("https://", "http://")) else None


def source_line(d: dict) -> str:
    return f"{d['doc_id']} · {d['doc_type']} · week {d['week']} — {d['title']}"


class GroundedAnswer(BaseModel):
    """R-03 output schema: an answer built only from the retrieved course and policy text."""

    can_answer: bool = Field(
        description="True only if the retrieved documents contain the answer. False otherwise."
    )
    answer: str = Field(description="The answer, using only facts from the documents. Empty if can_answer is false.")
    cited_doc_ids: list[str] = Field(
        default_factory=list, description="The doc_id values (like CUR-W10) of the documents used."
    )


GROUNDED_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You answer questions for the 2494 Cohort Operations Desk using ONLY the documents below.\n"
            "Rules:\n"
            "- Use only facts stated in the documents. Do not use outside knowledge.\n"
            "- If the documents do not contain the answer, set can_answer to false and leave answer empty.\n"
            "- Cite the doc_id of every document you used in cited_doc_ids, exactly as written in the "
            "[doc_id: ...] header.{allowlist}\n"
            "- If the documents give a link for what is asked, include the full URL exactly as written. "
            "A message that only names a tool or a link asks where to find it: answer in a full sentence.\n"
            "- Documents with doc_type notes are lessons. The shops, help centres, customers and policies in "
            "them are made-up examples, never this program's own. For dates, rules and policies use only the "
            "other documents.\n"
            "- Keep the answer under 120 words.\n\n"
            "Documents:\n{context}",
        ),
        ("human", "{question}"),
    ]
)


def grounded_answer(question: str, docs: list[dict]) -> dict:
    """Run the R-03 chain and check its citations in code.

    Returns {answer, can_answer, citations (verified ids), unverified_citations}.
    """
    if not docs:
        return {"answer": config.I_DO_NOT_KNOW, "can_answer": False, "citations": [], "unverified_citations": []}
    chain = GROUNDED_PROMPT | structured(GroundedAnswer)
    allowlist = ""
    if config.CITE_ALLOWLIST:  # R-16: name the only ids that may be cited
        ids = ", ".join(dict.fromkeys(d["doc_id"] for d in docs))
        allowlist = f" The ONLY ids you may cite are: {ids}. Never cite any other id."
    result: GroundedAnswer = chain.invoke(
        {"context": format_context(docs), "question": question, "allowlist": allowlist}
    )
    return verify_answer(result, docs)


def verify_answer(result: GroundedAnswer, docs: list[dict]) -> dict:
    """Code decides: flag cited ids that were never retrieved; no verified source means no answer."""
    retrieved = {d["doc_id"] for d in docs}
    cited = list(dict.fromkeys(i.strip() for i in result.cited_doc_ids if i.strip()))
    verified = [i for i in cited if i in retrieved]
    unverified = [i for i in cited if i not in retrieved]
    if not result.can_answer or not result.answer.strip() or not verified:
        return {"answer": config.I_DO_NOT_KNOW, "can_answer": False, "citations": [], "unverified_citations": unverified}
    answer = html.unescape(result.answer).strip()  # the model sometimes writes &amp; inside a URL
    if answer[0] == answer[-1] and answer[0] in "\"'":  # or quotes the whole answer, which breaks a link
        answer = answer[1:-1].strip()
    return {"answer": answer, "can_answer": True, "citations": verified, "unverified_citations": unverified}
