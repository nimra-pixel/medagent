"""
RAG Router
Handles query rewriting, multi-source retrieval (FAISS + PubMed + OpenFDA),
and cross-source re-ranking before results reach agents.
"""
import os
import json
import requests
from typing import Optional
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader
from agents.state import MedAgentState
from utils.config import get_settings
from utils.llm import get_llm

settings = get_settings()
llm = get_llm()

QUERY_REWRITE_SYSTEM = """Rewrite the clinical query into an optimal search query for medical literature.
Return ONLY the rewritten query — no explanation, no preamble.
Make it specific: include condition name, symptoms, and clinical context keywords."""

PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


class RAGRouter:
    """Multi-source RAG retrieval with query rewriting and re-ranking."""

    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={"device": "cpu"},
        )
        self.vector_store: Optional[FAISS] = None
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " "],
        )
        self._load_vector_store()

    def _load_vector_store(self):
        """Load existing FAISS index or create an empty one."""
        store_path = settings.VECTOR_STORE_PATH
        if os.path.exists(f"{store_path}/index.faiss"):
            try:
                self.vector_store = FAISS.load_local(
                    store_path,
                    self.embeddings,
                    allow_dangerous_deserialization=True,
                )
                print(f"[RAG] Loaded vector store from {store_path}")
            except Exception as e:
                print(f"[RAG] Could not load vector store: {e}")
                self.vector_store = None
        else:
            print("[RAG] No vector store found — will create on first PDF upload.")

    def add_pdf(self, pdf_path: str, source_name: str = "Clinical Guideline") -> int:
        """Ingest a PDF into the FAISS vector store. Returns chunk count."""
        loader = PyPDFLoader(pdf_path)
        docs = loader.load()
        chunks = self.text_splitter.split_documents(docs)

        # Tag with source metadata
        for chunk in chunks:
            chunk.metadata["source"] = source_name
            chunk.metadata["type"] = "guideline"

        if self.vector_store is None:
            self.vector_store = FAISS.from_documents(chunks, self.embeddings)
        else:
            self.vector_store.add_documents(chunks)

        os.makedirs(settings.VECTOR_STORE_PATH, exist_ok=True)
        self.vector_store.save_local(settings.VECTOR_STORE_PATH)
        return len(chunks)

    def _rewrite_query(self, query: str, patient_context: str) -> str:
        """LLM-powered query rewriting for better retrieval."""
        try:
            resp = llm.invoke([
                SystemMessage(content=QUERY_REWRITE_SYSTEM),
                HumanMessage(content=f"Original query: {query}\nPatient context: {patient_context}"),
            ])
            return resp.content.strip()
        except Exception:
            return query

    def _search_faiss(self, query: str, k: int = 5) -> list[dict]:
        """Search local clinical guidelines FAISS store."""
        if self.vector_store is None:
            return []
        try:
            results = self.vector_store.similarity_search_with_score(query, k=k)
            return [
                {
                    "text": doc.page_content,
                    "source": doc.metadata.get("source", "Clinical Guideline"),
                    "score": float(score),
                    "type": "guideline",
                    "page": doc.metadata.get("page", 0),
                }
                for doc, score in results
            ]
        except Exception as e:
            print(f"[RAG] FAISS search error: {e}")
            return []

    def _search_pubmed(self, query: str, max_results: int = 5) -> list[dict]:
        """Search PubMed via NCBI Entrez API."""
        try:
            # Step 1: eSearch — get PMIDs
            search_params = {
                "db": "pubmed",
                "term": query,
                "retmax": max_results,
                "retmode": "json",
                "sort": "relevance",
                "email": settings.NCBI_EMAIL,
            }
            if settings.NCBI_API_KEY:
                search_params["api_key"] = settings.NCBI_API_KEY

            resp = requests.get(f"{PUBMED_BASE}/esearch.fcgi", params=search_params, timeout=10)
            pmids = resp.json().get("esearchresult", {}).get("idlist", [])
            if not pmids:
                return []

            # Step 2: eFetch — get abstracts
            fetch_params = {
                "db": "pubmed",
                "id": ",".join(pmids),
                "retmode": "xml",
                "rettype": "abstract",
                "email": settings.NCBI_EMAIL,
            }
            if settings.NCBI_API_KEY:
                fetch_params["api_key"] = settings.NCBI_API_KEY

            fetch_resp = requests.get(f"{PUBMED_BASE}/efetch.fcgi", params=fetch_params, timeout=15)

            # Parse XML minimally
            chunks = []
            import xml.etree.ElementTree as ET
            root = ET.fromstring(fetch_resp.content)
            for article in root.findall(".//PubmedArticle"):
                pmid_el = article.find(".//PMID")
                title_el = article.find(".//ArticleTitle")
                abstract_el = article.find(".//AbstractText")
                pmid = pmid_el.text if pmid_el is not None else ""
                title = title_el.text if title_el is not None else ""
                abstract = abstract_el.text if abstract_el is not None else ""
                if abstract:
                    chunks.append({
                        "text": f"{title}\n{abstract[:600]}",
                        "source": "PubMed",
                        "pmid": pmid,
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                        "title": title,
                        "score": 0.85,
                        "type": "pubmed",
                    })
            return chunks

        except Exception as e:
            print(f"[RAG] PubMed search error: {e}")
            return []

    def retrieve(self, state: MedAgentState) -> MedAgentState:
        """
        Main retrieval pipeline:
        1. Rewrite query
        2. Search FAISS + PubMed in parallel
        3. Re-rank and deduplicate
        4. Return top-k chunks
        """
        patient = state["patient"]
        query = state["user_query"]

        patient_context = (
            f"{patient.get('age', '?')}y {patient.get('sex', '?')}, "
            f"symptoms: {', '.join(patient.get('symptoms', []))}"
        )

        # Query rewriting
        rewritten = self._rewrite_query(query, patient_context)
        print(f"[RAG] Original: '{query}' → Rewritten: '{rewritten}'")

        # Parallel retrieval (sequential here for simplicity)
        faiss_chunks = self._search_faiss(rewritten, k=5)
        pubmed_chunks = self._search_pubmed(rewritten, max_results=5)

        # Combine and sort by score (higher = more relevant for FAISS, fixed for PubMed)
        all_chunks = faiss_chunks + pubmed_chunks
        all_chunks.sort(key=lambda x: x.get("score", 0), reverse=True)

        # Deduplicate by text similarity (simple: skip near-identical first 100 chars)
        seen_prefixes = set()
        deduped = []
        for chunk in all_chunks:
            prefix = chunk["text"][:80].strip().lower()
            if prefix not in seen_prefixes:
                seen_prefixes.add(prefix)
                deduped.append(chunk)

        top_chunks = deduped[:8]
        print(f"[RAG] Retrieved {len(top_chunks)} chunks ({len(faiss_chunks)} guideline, {len(pubmed_chunks)} pubmed)")

        return {**state, "retrieved_chunks": top_chunks}


# Singleton instance
_rag_router: Optional[RAGRouter] = None


def get_rag_router() -> RAGRouter:
    global _rag_router
    if _rag_router is None:
        _rag_router = RAGRouter()
    return _rag_router


def rag_retrieve_node(state: MedAgentState) -> MedAgentState:
    """LangGraph node wrapper for RAG retrieval."""
    return get_rag_router().retrieve(state)
