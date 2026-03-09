"""
CivicBridge AI — Retriever (RAG Infrastructure)
Implements Retrieval-Augmented Generation using Amazon Titan Embeddings.
Stores and retrieves scheme document chunks with semantic search.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

# Make boto3 optional for local testing
try:
    import boto3
    from botocore.exceptions import ClientError
    BOTO3_AVAILABLE = True
except ImportError:
    BOTO3_AVAILABLE = False
    ClientError = Exception  # Fallback

logger = logging.getLogger(__name__)


class RetrievalResult:
    """Structured result from retrieval operation."""
    
    def __init__(
        self,
        chunks: List[Dict[str, Any]],
        query: str,
        avg_similarity: float = 0.0,
    ):
        self.chunks = chunks
        self.query = query
        self.avg_similarity = avg_similarity
        self.chunk_ids = [c.get("chunk_id", "") for c in chunks]
    
    def to_context_string(self) -> str:
        """Format chunks as context string for LLM injection."""
        if not self.chunks:
            return ""
        
        context_parts = []
        for i, chunk in enumerate(self.chunks, 1):
            context_parts.append(
                f"[Source {i} - {chunk.get('chunk_id', 'unknown')}]\n"
                f"{chunk.get('text', '')}\n"
            )
        
        return "\n".join(context_parts)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses."""
        return {
            "sources": self.chunk_ids,
            "confidence": round(self.avg_similarity, 2),
            "num_chunks": len(self.chunks),
        }


class Retriever:
    """
    Retrieval-Augmented Generation infrastructure.
    
    Uses Amazon Titan Embeddings for semantic search.
    Stores embeddings in repository (SQLite/DynamoDB).
    """
    
    def __init__(
        self,
        repository: Optional[Any] = None,
        region: str = "us-east-1",
        use_local_fallback: bool = False,
    ):
        """
        Initialize retriever.
        
        Args:
            repository: Repository for storing embeddings
            region: AWS region for Bedrock
            use_local_fallback: If True, use local embeddings (for testing)
        """
        self.repository = repository
        self.region = region
        self.use_local_fallback = use_local_fallback
        
        # Initialize Bedrock client for embeddings
        if not use_local_fallback:
            if not BOTO3_AVAILABLE:
                logger.warning("boto3 not available. Using local fallback.")
                self.use_local_fallback = True
            else:
                try:
                    self.bedrock_runtime = boto3.client(
                        "bedrock-runtime",
                        region_name=region,
                    )
                    logger.info("Initialized Bedrock client for embeddings")
                except Exception as e:
                    logger.warning(f"Failed to initialize Bedrock: {e}. Using local fallback.")
                    self.use_local_fallback = True
        
        # Embedding model configuration
        self.embedding_model = "amazon.titan-embed-text-v1"
        self.embedding_dimension = 1536  # Titan embeddings dimension
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for text.
        
        Args:
            text: Input text (max 8192 tokens for Titan)
        
        Returns:
            Embedding vector (1536 dimensions for Titan)
        """
        # Truncate text to safe length (roughly 6000 chars = ~1500 tokens)
        if len(text) > 6000:
            text = text[:6000]
            logger.warning("Truncated text for embedding generation")
        
        if self.use_local_fallback:
            # Simple local fallback: hash-based pseudo-embedding
            return self._generate_local_embedding(text)
        
        try:
            # Call Amazon Titan Embeddings
            response = self.bedrock_runtime.invoke_model(
                modelId=self.embedding_model,
                contentType="application/json",
                accept="application/json",
                body=json.dumps({"inputText": text}),
            )
            
            response_body = json.loads(response["body"].read())
            embedding = response_body.get("embedding", [])
            
            if len(embedding) != self.embedding_dimension:
                logger.error(f"Unexpected embedding dimension: {len(embedding)}")
                return self._generate_local_embedding(text)
            
            return embedding
            
        except ClientError as e:
            logger.error(f"Bedrock embedding failed: {e}")
            return self._generate_local_embedding(text)
    
    def _generate_local_embedding(self, text: str) -> List[float]:
        """
        Generate simple local embedding for fallback.
        Uses character frequency distribution as pseudo-embedding.
        """
        # Create a simple 1536-dim vector based on text characteristics
        import hashlib
        
        # Use hash to generate deterministic pseudo-random values
        hash_obj = hashlib.sha256(text.encode('utf-8'))
        hash_bytes = hash_obj.digest()
        
        # Expand to 1536 dimensions
        embedding = []
        for i in range(self.embedding_dimension):
            # Use hash bytes cyclically
            byte_val = hash_bytes[i % len(hash_bytes)]
            # Normalize to [-1, 1]
            embedding.append((byte_val / 255.0) * 2 - 1)
        
        return embedding
    
    def cosine_similarity(
        self,
        vec1: List[float],
        vec2: List[float],
    ) -> float:
        """Calculate cosine similarity between two vectors."""
        if len(vec1) != len(vec2):
            return 0.0
        
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)
    
    def chunk_text(
        self,
        text: str,
        chunk_size: int = 800,
        overlap: int = 80,
    ) -> List[str]:
        """
        Split text into overlapping chunks.
        
        Args:
            text: Input text
            chunk_size: Target chunk size in characters
            overlap: Overlap between chunks
        
        Returns:
            List of text chunks
        """
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Try to break at sentence boundary
            if end < len(text):
                # Look for sentence end in last 100 chars
                search_start = max(start, end - 100)
                last_period = text.rfind('.', search_start, end)
                if last_period > start:
                    end = last_period + 1
            
            chunks.append(text[start:end].strip())
            start = end - overlap
        
        return chunks
    
    def index_scheme(
        self,
        scheme_id: str,
        scheme_data: Dict[str, Any],
    ) -> int:
        """
        Index a scheme by generating embeddings for its chunks.
        
        Args:
            scheme_id: Scheme identifier
            scheme_data: Scheme data dictionary
        
        Returns:
            Number of chunks indexed
        """
        logger.info(f"Indexing scheme {scheme_id}")
        
        # Extract text sections from scheme
        sections = []
        
        # Description
        if scheme_data.get("description"):
            sections.append(("description", scheme_data["description"]))
        
        # Eligibility criteria
        if scheme_data.get("eligibilityCriteria"):
            criteria_text = "Eligibility Criteria:\n"
            for criterion in scheme_data["eligibilityCriteria"]:
                field = criterion.get("field", "")
                operator = criterion.get("operator", "")
                value = criterion.get("value", "")
                criteria_text += f"- {field} {operator} {value}\n"
            sections.append(("eligibility", criteria_text))
        
        # Documents required
        if scheme_data.get("documents"):
            docs_text = "Required Documents:\n"
            for doc in scheme_data["documents"]:
                doc_type = doc.get("type", "")
                required = "Required" if doc.get("required") else "Optional"
                docs_text += f"- {doc_type} ({required})\n"
            sections.append(("documents", docs_text))
        
        # Application process
        if scheme_data.get("applicationProcess"):
            process = scheme_data["applicationProcess"]
            process_text = "Application Process:\n"
            if process.get("portal"):
                process_text += f"Portal: {process['portal']}\n"
            if process.get("deadline"):
                process_text += f"Deadline: {process['deadline']}\n"
            if process.get("steps"):
                process_text += "Steps:\n"
                for step in process["steps"]:
                    process_text += f"- {step}\n"
            sections.append(("application_process", process_text))
        
        # Generate chunks and embeddings
        chunk_count = 0
        
        for section_name, section_text in sections:
            # Chunk the section
            chunks = self.chunk_text(section_text)
            
            for i, chunk_text in enumerate(chunks):
                chunk_id = f"{scheme_id}_{section_name}_{i}"
                
                # Generate embedding
                embedding = self.generate_embedding(chunk_text)
                
                # Store in repository
                if self.repository:
                    self.repository.save_scheme_chunk(
                        scheme_id=scheme_id,
                        chunk_id=chunk_id,
                        text=chunk_text,
                        embedding=embedding,
                        section=section_name,
                    )
                
                chunk_count += 1
        
        logger.info(f"Indexed {chunk_count} chunks for scheme {scheme_id}")
        return chunk_count
    
    def retrieve(
        self,
        query: str,
        top_k: int = 2,
        scheme_id: Optional[str] = None,
    ) -> RetrievalResult:
        """
        Retrieve top-k relevant chunks for a query.
        
        Args:
            query: Search query
            top_k: Number of chunks to retrieve
            scheme_id: Optional scheme filter
        
        Returns:
            RetrievalResult with chunks and metadata
        """
        # Validate and truncate query
        if len(query) > 1000:
            query = query[:1000]
            logger.warning("Truncated query for retrieval")
        
        # Generate query embedding
        query_embedding = self.generate_embedding(query)
        
        # Retrieve all chunks (or filtered by scheme_id)
        if not self.repository:
            logger.warning("No repository configured for retrieval")
            return RetrievalResult(chunks=[], query=query)
        
        all_chunks = self.repository.get_scheme_chunks(scheme_id=scheme_id)
        
        if not all_chunks:
            logger.warning(f"No chunks found for retrieval (scheme_id={scheme_id})")
            return RetrievalResult(chunks=[], query=query)
        
        # Calculate similarities
        scored_chunks = []
        for chunk in all_chunks:
            chunk_embedding = chunk.get("embedding", [])
            if not chunk_embedding:
                continue
            
            similarity = self.cosine_similarity(query_embedding, chunk_embedding)
            scored_chunks.append((similarity, chunk))
        
        # Sort by similarity descending
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        
        # Take top-k
        top_chunks = scored_chunks[:top_k]
        
        # Calculate average similarity
        avg_similarity = (
            sum(score for score, _ in top_chunks) / len(top_chunks)
            if top_chunks else 0.0
        )
        
        # Extract chunks
        result_chunks = [
            {
                "chunk_id": chunk.get("chunk_id", ""),
                "text": chunk.get("text", ""),
                "scheme_id": chunk.get("scheme_id", ""),
                "section": chunk.get("section", ""),
                "similarity": score,
            }
            for score, chunk in top_chunks
        ]
        
        logger.info(
            f"Retrieved {len(result_chunks)} chunks for query "
            f"(avg_similarity={avg_similarity:.2f})"
        )
        
        return RetrievalResult(
            chunks=result_chunks,
            query=query,
            avg_similarity=avg_similarity,
        )
