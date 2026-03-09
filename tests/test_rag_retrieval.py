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


# ---------------------------------------------------------------------------
# NEW: Service-Layer RAG Integration Tests
# ---------------------------------------------------------------------------

def test_secure_llm_context_injection_with_retriever():
    """Test that SecureLLMClient injects context when retriever is available."""
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient

    # Create a real retriever with indexed data
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)

        # Index a scheme
        scheme = create_test_scheme()
        retriever.index_scheme("TEST001", scheme.model_dump())

        # Create SecureLLMClient with retriever
        mock_llm = Mock()
        mock_llm.simplify_policy = Mock(return_value={
            "simplified_text": "Simplified",
            "key_points": ["test"],
            "reading_level": "grade_3",
        })

        client = SecureLLMClient(llm_client=mock_llm, retriever=retriever)

        # Call simplify_policy WITH scheme_id — RAG should inject context
        result = client.simplify_policy(
            "What is the eligibility?", scheme_id="TEST001"
        )

        # The LLM should have been called with context-injected prompt
        assert mock_llm.simplify_policy.called
        call_args = mock_llm.simplify_policy.call_args
        injected_text = call_args[0][0]
        assert "CONTEXT" in injected_text
        assert "QUERY" in injected_text  # Updated from "USER QUERY" to "QUERY"

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_secure_llm_fallback_when_no_context():
    """Test SecureLLMClient returns base prompt when no chunks retrieved."""
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient

    client = SecureLLMClient()
    # No retriever set — should fall back gracefully
    enhanced_prompt, metadata = client._inject_context(
        base_prompt="test query",
        query="test query",
    )
    assert enhanced_prompt == "test query"
    assert metadata == {}


def test_secure_llm_fallback_empty_retriever():
    """Test SecureLLMClient handles retriever that returns no chunks."""
    from app.infrastructure.ai.secure_llm_client import SecureLLMClient

    # Create retriever with no indexed data
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)

        client = SecureLLMClient(retriever=retriever)
        enhanced_prompt, metadata = client._inject_context(
            base_prompt="original query",
            query="original query",
            scheme_id="NONEXISTENT",
        )
        assert enhanced_prompt == "original query"
        assert metadata == {}
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_translation_service_passes_scheme_id():
    """Test TranslationService passes scheme_id to LLM for RAG grounding."""
    from app.services.translation_service import TranslationService

    mock_llm = Mock()
    mock_llm.simplify_policy = Mock(return_value={
        "simplified_text": "Simple version",
        "key_points": [],
        "reading_level": "grade_3",
    })

    svc = TranslationService(llm_client=mock_llm)
    svc.simplify("Complex policy text", scheme_id="SCH001")

    mock_llm.simplify_policy.assert_called_once_with(
        "Complex policy text", "en", scheme_id="SCH001"
    )


def test_eligibility_service_passes_scheme_id():
    """Test EligibilityService passes scheme_id when enriching results."""
    from app.services.eligibility_service import EligibilityService
    from app.domain.models import EligibilityResult

    mock_llm = Mock()
    mock_llm.explain_eligibility = Mock(return_value={
        "summary": "You are eligible",
        "eligible": True,
        "missing_criteria": [],
        "actionable_steps": ["Apply now"],
    })

    svc = EligibilityService(llm_client=mock_llm)
    result = EligibilityResult(
        eligible=True,
        scheme_id="SCH001",
        scheme_name="Test Scheme",
        matched=["income"],
        missing=[],
    )
    svc._enrich(result)

    mock_llm.explain_eligibility.assert_called_once()
    call_kwargs = mock_llm.explain_eligibility.call_args
    assert call_kwargs[1]["scheme_id"] == "SCH001"


def test_application_service_passes_scheme_id():
    """Test ApplicationService passes scheme_id for appeal RAG grounding."""
    from app.services.application_service import ApplicationService

    mock_llm = Mock()
    mock_llm.draft_appeal = Mock(return_value={
        "appeal_draft": "Dear Sir",
        "grounds": [],
        "recommended_action": "Submit",
    })

    mock_repo = Mock()
    mock_repo.get_application = Mock(return_value=None)

    svc = ApplicationService(repository=mock_repo, llm_client=mock_llm)
    svc.generate_appeal(
        application_id="APP001",
        rejection_reason="Income too high",
        scheme_id="SCH001",
    )

    mock_llm.draft_appeal.assert_called_once_with(
        "Income too high", "", scheme_id="SCH001"
    )


def test_application_service_looks_up_scheme_id():
    """Test ApplicationService looks up scheme_id from repo when not provided."""
    from app.services.application_service import ApplicationService

    mock_llm = Mock()
    mock_llm.draft_appeal = Mock(return_value={
        "appeal_draft": "Dear Sir",
        "grounds": [],
        "recommended_action": "Submit",
    })

    mock_repo = Mock()
    mock_repo.get_application = Mock(return_value={
        "application_id": "APP001",
        "scheme_id": "SCH002",
        "status": "rejected",
    })

    svc = ApplicationService(repository=mock_repo, llm_client=mock_llm)
    svc.generate_appeal(
        application_id="APP001",
        rejection_reason="Documents insufficient",
    )

    # scheme_id should be looked up from repo
    mock_llm.draft_appeal.assert_called_once_with(
        "Documents insufficient", "", scheme_id="SCH002"
    )


def test_schema_validator_allows_rag_fields():
    """Test that schema validator accepts sources and confidence fields."""
    from app.infrastructure.ai.schema_validator import validate_response

    # Policy simplification with RAG fields
    data = {
        "simplified_text": "Simple text",
        "key_points": ["point1"],
        "reading_level": "grade_3",
        "sources": ["chunk_1", "chunk_3"],
        "confidence": 0.87,
    }
    is_valid, errors = validate_response(data, "policy_simplification")
    assert is_valid, f"Validation failed: {errors}"

    # Eligibility explanation with RAG fields
    data = {
        "summary": "You are eligible",
        "sources": ["chunk_2"],
        "confidence": 0.92,
    }
    is_valid, errors = validate_response(data, "eligibility_explanation")
    assert is_valid, f"Validation failed: {errors}"

    # Appeal draft with RAG fields
    data = {
        "appeal_draft": "Dear Sir/Madam",
        "grounds": ["Ground A"],
        "recommended_action": "Submit",
        "sources": ["chunk_5"],
        "confidence": 0.75,
    }
    is_valid, errors = validate_response(data, "appeal_draft")
    assert is_valid, f"Validation failed: {errors}"


def test_admin_service_reindex_all_schemes():
    """Test AdminService.reindex_schemes() returns correct statistics."""
    from app.services.admin_service import AdminService

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        admin_svc = AdminService(retriever=retriever, repository=repo)

        result = admin_svc.reindex_schemes()

        assert result["success"] is True
        assert result["total_schemes"] > 0
        assert result["total_chunks"] > 0
        assert result["errors"] == []

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_admin_service_reindex_single_scheme():
    """Test AdminService.reindex_single_scheme() works for valid scheme."""
    from app.services.admin_service import AdminService

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        admin_svc = AdminService(retriever=retriever, repository=repo)

        result = admin_svc.reindex_single_scheme("SCH001")

        assert result["success"] is True
        assert result["scheme_id"] == "SCH001"
        assert result["chunks_indexed"] > 0

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_admin_service_reindex_nonexistent_scheme():
    """Test AdminService returns error for nonexistent scheme."""
    from app.services.admin_service import AdminService

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)
        admin_svc = AdminService(retriever=retriever, repository=repo)

        result = admin_svc.reindex_single_scheme("NONEXISTENT")

        assert result["success"] is False
        assert "not found" in result["error"]

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_chunk_size_within_limits():
    """Test that chunks generated by retriever are within reasonable size limits."""
    retriever = Retriever(use_local_fallback=True)

    # Create text that would produce multiple chunks
    long_text = "This is a test sentence. " * 200
    chunks = retriever.chunk_text(long_text, chunk_size=500)

    for chunk in chunks:
        # Each chunk should be ≤ 600 chars (chunk_size + some overlap margin)
        assert len(chunk) <= 600, f"Chunk too large: {len(chunk)} chars"


def test_retrieval_metadata_structure():
    """Test that retrieval result metadata has required fields."""
    chunks = [
        {
            "chunk_id": "SCH001_desc_0",
            "text": "Scholarship for students",
            "scheme_id": "SCH001",
            "section": "description",
            "similarity": 0.92,
        },
        {
            "chunk_id": "SCH001_elig_0",
            "text": "Age must be under 25",
            "scheme_id": "SCH001",
            "section": "eligibility",
            "similarity": 0.85,
        },
    ]
    result = RetrievalResult(chunks=chunks, query="test", avg_similarity=0.885)
    metadata = result.to_dict()

    assert "sources" in metadata
    assert "confidence" in metadata
    assert "num_chunks" in metadata
    assert metadata["sources"] == ["SCH001_desc_0", "SCH001_elig_0"]
    assert metadata["confidence"] == 0.89  # rounded to 2 decimal places
    assert metadata["num_chunks"] == 2


def test_no_raw_embeddings_in_retrieval_result():
    """Test that retrieval results don't leak raw embedding vectors."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)

        scheme = create_test_scheme()
        retriever.index_scheme("TEST001", scheme.model_dump())

        result = retriever.retrieve("test query", scheme_id="TEST001")

        # The result chunks should NOT contain embedding vectors
        for chunk in result.chunks:
            assert "embedding" not in chunk, "Raw embedding leaked in retrieval result"

        # The result dict should not contain embeddings either
        result_dict = result.to_dict()
        assert "embedding" not in str(result_dict)

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_multiple_scheme_indexing_and_retrieval():
    """Test indexing multiple schemes and filtering retrieval by scheme_id."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        retriever = Retriever(repository=repo, use_local_fallback=True)

        # Index two different schemes
        scheme1_data = {
            "description": "National Merit Scholarship for meritorious students",
            "eligibilityCriteria": [
                {"field": "income", "operator": "lt", "value": 250000},
                {"field": "age", "operator": "lt", "value": 25},
            ],
            "documents": [
                {"type": "income_certificate", "required": True},
            ],
        }
        scheme2_data = {
            "description": "Emergency Flood Relief Assistance for affected families",
            "eligibilityCriteria": [
                {"field": "state", "operator": "in", "value": ["Assam", "Bihar"]},
            ],
            "documents": [
                {"type": "damage_certificate", "required": False},
            ],
        }

        count1 = retriever.index_scheme("SCH001", scheme1_data)
        count2 = retriever.index_scheme("SCH003", scheme2_data)

        assert count1 > 0
        assert count2 > 0

        # Retrieve from all schemes
        all_result = retriever.retrieve("eligibility")
        assert len(all_result.chunks) > 0

        # Retrieve from specific scheme
        sch1_result = retriever.retrieve("eligibility", scheme_id="SCH001")
        for chunk in sch1_result.chunks:
            assert chunk["scheme_id"] == "SCH001"

        sch3_result = retriever.retrieve("flood relief", scheme_id="SCH003")
        for chunk in sch3_result.chunks:
            assert chunk["scheme_id"] == "SCH003"

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
