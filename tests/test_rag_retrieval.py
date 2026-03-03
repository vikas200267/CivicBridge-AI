"""
CivicBridge AI — RAG Retrieval Tests
Tests for Retrieval-Augmented Generation infrastructure.
"""
import pytest
import tempfile
import os
from unittest.mock import Mock, MagicMock

from app.infrastructure.ai.retriever import Retriever, RetrievalResult
from app.infrastructure.db.sqlite_repository import SQLiteRepository
from app.domain.models import Scheme, EligibilityCriterion, SchemeCategory


# ---------------------------------------------------------------------------
# Test Data
# ---------------------------------------------------------------------------

def create_test_scheme() -> Scheme:
    """Create a test scheme for indexing."""
    return Scheme(
        schemeId="TEST001",
        name="Test Scholarship",
        description="A scholarship for testing RAG retrieval system.",
        category=SchemeCategory.SCHOLARSHIP,
        eligibilityCriteria=[
            EligibilityCriterion(
                field="age",
                operator="gt",
                value=18,
                required=True,
            ),
            EligibilityCriterion(
                field="income",
                operator="lt",
                value=100000,
                required=True,
            ),
        ],
    )


# ---------------------------------------------------------------------------
# Embedding Tests
# ---------------------------------------------------------------------------

def test_generate_embedding_local_fallback():
    """Test local fallback embedding generation."""
    retriever = Retriever(use_local_fallback=True)
    
    text = "This is a test document for embedding generation."
    embedding = retriever.generate_embedding(text)
    
    assert len(embedding) == 1536  # Titan dimension
    assert all(isinstance(v, float) for v in embedding)
    assert all(-1 <= v <= 1 for v in embedding)  # Normalized


def test_generate_embedding_truncates_long_text():
    """Test that long text is truncated for embedding."""
    retriever = Retriever(use_local_fallback=True)
    
    # Create text longer than 6000 chars
    long_text = "A" * 10000
    embedding = retriever.generate_embedding(long_text)
    
    assert len(embedding) == 1536


def test_generate_embedding_deterministic():
    """Test that same text produces same embedding."""
    retriever = Retriever(use_local_fallback=True)
    
    text = "Deterministic test"
    embedding1 = retriever.generate_embedding(text)
    embedding2 = retriever.generate_embedding(text)
    
    assert embedding1 == embedding2


# ---------------------------------------------------------------------------
# Chunking Tests
# ---------------------------------------------------------------------------

def test_chunk_text_short_text():
    """Test chunking of short text."""
    retriever = Retriever(use_local_fallback=True)
    
    text = "Short text"
    chunks = retriever.chunk_text(text, chunk_size=500)
    
    assert len(chunks) == 1
    assert chunks[0] == text


def test_chunk_text_long_text():
    """Test chunking of long text."""
    retriever = Retriever(use_local_fallback=True)
    
    text = "A" * 1000
    chunks = retriever.chunk_text(text, chunk_size=300, overlap=50)
    
    assert len(chunks) > 1
    # Check overlap
    assert chunks[0][-50:] == chunks[1][:50]


def test_chunk_text_sentence_boundary():
    """Test that chunking respects sentence boundaries."""
    retriever = Retriever(use_local_fallback=True)
    
    text = "First sentence. " * 100  # Create long text with sentences
    chunks = retriever.chunk_text(text, chunk_size=200)
    
    # Most chunks should end with a period
    ending_with_period = sum(1 for c in chunks if c.endswith('.'))
    assert ending_with_period >= len(chunks) - 1


# ---------------------------------------------------------------------------
# Indexing Tests
# ---------------------------------------------------------------------------

def test_index_scheme_creates_chunks():
    """Test that indexing a scheme creates chunks."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        scheme = create_test_scheme()
        scheme_data = scheme.model_dump()
        
        chunk_count = retriever.index_scheme("TEST001", scheme_data)
        
        assert chunk_count > 0
        
        # Verify chunks were stored
        chunks = repo.get_scheme_chunks(scheme_id="TEST001")
        assert len(chunks) == chunk_count
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_index_scheme_stores_embeddings():
    """Test that indexed chunks have embeddings."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        scheme = create_test_scheme()
        scheme_data = scheme.model_dump()
        
        retriever.index_scheme("TEST001", scheme_data)
        
        chunks = repo.get_scheme_chunks(scheme_id="TEST001")
        
        for chunk in chunks:
            assert "embedding" in chunk
            assert len(chunk["embedding"]) == 1536
            
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


# ---------------------------------------------------------------------------
# Retrieval Tests
# ---------------------------------------------------------------------------

def test_retrieve_returns_relevant_chunks():
    """Test that retrieval returns relevant chunks."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        # Index a scheme
        scheme = create_test_scheme()
        scheme_data = scheme.model_dump()
        retriever.index_scheme("TEST001", scheme_data)
        
        # Retrieve with a query
        result = retriever.retrieve("scholarship eligibility", top_k=3)
        
        assert isinstance(result, RetrievalResult)
        assert len(result.chunks) > 0
        assert len(result.chunks) <= 3
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_retrieve_filters_by_scheme_id():
    """Test that retrieval can filter by scheme_id."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        # Index two schemes
        scheme1 = create_test_scheme()
        scheme1.schemeId = "TEST001"
        retriever.index_scheme("TEST001", scheme1.model_dump())
        
        scheme2 = create_test_scheme()
        scheme2.schemeId = "TEST002"
        retriever.index_scheme("TEST002", scheme2.model_dump())
        
        # Retrieve filtered by scheme_id
        result = retriever.retrieve("eligibility", scheme_id="TEST001")
        
        # All chunks should be from TEST001
        for chunk in result.chunks:
            assert chunk["scheme_id"] == "TEST001"
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_retrieve_ranks_by_similarity():
    """Test that retrieval ranks chunks by similarity."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        scheme = create_test_scheme()
        retriever.index_scheme("TEST001", scheme.model_dump())
        
        result = retriever.retrieve("scholarship", top_k=3)
        
        # Check that similarities are in descending order
        similarities = [chunk["similarity"] for chunk in result.chunks]
        assert similarities == sorted(similarities, reverse=True)
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_retrieve_truncates_long_query():
    """Test that long queries are truncated."""
    retriever = Retriever(use_local_fallback=True)
    
    long_query = "A" * 2000
    result = retriever.retrieve(long_query)
    
    # Should not raise exception
    assert isinstance(result, RetrievalResult)


def test_retrieve_returns_empty_when_no_chunks():
    """Test that retrieval returns empty result when no chunks exist."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        result = retriever.retrieve("test query")
        
        assert len(result.chunks) == 0
        assert result.avg_similarity == 0.0
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


# ---------------------------------------------------------------------------
# RetrievalResult Tests
# ---------------------------------------------------------------------------

def test_retrieval_result_to_context_string():
    """Test formatting retrieval result as context string."""
    chunks = [
        {
            "chunk_id": "chunk1",
            "text": "First chunk text",
            "scheme_id": "TEST001",
            "section": "description",
            "similarity": 0.9,
        },
        {
            "chunk_id": "chunk2",
            "text": "Second chunk text",
            "scheme_id": "TEST001",
            "section": "eligibility",
            "similarity": 0.8,
        },
    ]
    
    result = RetrievalResult(chunks=chunks, query="test", avg_similarity=0.85)
    context_str = result.to_context_string()
    
    assert "chunk1" in context_str
    assert "chunk2" in context_str
    assert "First chunk text" in context_str
    assert "Second chunk text" in context_str


def test_retrieval_result_to_dict():
    """Test converting retrieval result to dictionary."""
    chunks = [
        {
            "chunk_id": "chunk1",
            "text": "Text",
            "scheme_id": "TEST001",
            "section": "description",
            "similarity": 0.9,
        },
    ]
    
    result = RetrievalResult(chunks=chunks, query="test", avg_similarity=0.9)
    result_dict = result.to_dict()
    
    assert "sources" in result_dict
    assert "confidence" in result_dict
    assert "num_chunks" in result_dict
    assert result_dict["sources"] == ["chunk1"]
    assert result_dict["confidence"] == 0.9
    assert result_dict["num_chunks"] == 1


# ---------------------------------------------------------------------------
# Cosine Similarity Tests
# ---------------------------------------------------------------------------

def test_cosine_similarity_identical_vectors():
    """Test cosine similarity of identical vectors."""
    retriever = Retriever(use_local_fallback=True)
    
    vec = [1.0, 2.0, 3.0]
    similarity = retriever.cosine_similarity(vec, vec)
    
    assert abs(similarity - 1.0) < 0.001  # Should be 1.0


def test_cosine_similarity_orthogonal_vectors():
    """Test cosine similarity of orthogonal vectors."""
    retriever = Retriever(use_local_fallback=True)
    
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [0.0, 1.0, 0.0]
    similarity = retriever.cosine_similarity(vec1, vec2)
    
    assert abs(similarity) < 0.001  # Should be 0.0


def test_cosine_similarity_different_lengths():
    """Test cosine similarity with different length vectors."""
    retriever = Retriever(use_local_fallback=True)
    
    vec1 = [1.0, 2.0]
    vec2 = [1.0, 2.0, 3.0]
    similarity = retriever.cosine_similarity(vec1, vec2)
    
    assert similarity == 0.0  # Should return 0 for incompatible vectors


# ---------------------------------------------------------------------------
# Integration Tests
# ---------------------------------------------------------------------------

def test_end_to_end_rag_flow():
    """Test complete RAG flow from indexing to retrieval."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        
        # 1. Index a scheme
        scheme = create_test_scheme()
        chunk_count = retriever.index_scheme("TEST001", scheme.model_dump())
        assert chunk_count > 0
        
        # 2. Retrieve relevant chunks
        result = retriever.retrieve("What are the age requirements?", scheme_id="TEST001")
        assert len(result.chunks) > 0
        
        # 3. Format as context
        context = result.to_context_string()
        assert len(context) > 0
        assert "age" in context.lower() or "18" in context
        
        # 4. Get metadata
        metadata = result.to_dict()
        assert metadata["num_chunks"] > 0
        assert -1 <= metadata["confidence"] <= 1  # Cosine similarity range
        
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
