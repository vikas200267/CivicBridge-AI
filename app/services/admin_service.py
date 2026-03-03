"""
CivicBridge AI — Admin Service
Administrative operations including scheme reindexing for RAG.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.domain.eligibility_engine import load_schemes

logger = logging.getLogger(__name__)


class AdminService:
    """Service for administrative operations."""
    
    def __init__(
        self,
        retriever: Optional[Any] = None,
        repository: Optional[Any] = None,
    ):
        self.retriever = retriever
        self.repository = repository
    
    def reindex_schemes(self) -> Dict[str, Any]:
        """
        Reindex all schemes for RAG retrieval.
        
        This operation:
        1. Loads all schemes from schemes.json
        2. Deletes existing chunks
        3. Generates new embeddings
        4. Stores chunks in repository
        
        Returns:
            Dict with reindexing statistics
        """
        if not self.retriever:
            return {
                "success": False,
                "error": "No retriever configured",
            }
        
        logger.info("Starting scheme reindexing")
        
        # Load all schemes
        schemes = load_schemes()
        
        total_schemes = len(schemes)
        total_chunks = 0
        errors = []
        
        for scheme in schemes:
            try:
                # Delete existing chunks for this scheme
                if self.repository:
                    self.repository.delete_scheme_chunks(scheme.schemeId)
                
                # Index the scheme
                scheme_data = scheme.model_dump()
                chunk_count = self.retriever.index_scheme(
                    scheme_id=scheme.schemeId,
                    scheme_data=scheme_data,
                )
                
                total_chunks += chunk_count
                logger.info(f"Indexed scheme {scheme.schemeId}: {chunk_count} chunks")
                
            except Exception as e:
                error_msg = f"Failed to index scheme {scheme.schemeId}: {e}"
                logger.error(error_msg)
                errors.append(error_msg)
        
        result = {
            "success": len(errors) == 0,
            "total_schemes": total_schemes,
            "total_chunks": total_chunks,
            "errors": errors,
        }
        
        logger.info(
            f"Reindexing complete: {total_schemes} schemes, "
            f"{total_chunks} chunks, {len(errors)} errors"
        )
        
        return result
    
    def reindex_single_scheme(self, scheme_id: str) -> Dict[str, Any]:
        """
        Reindex a single scheme.
        
        Args:
            scheme_id: Scheme identifier
        
        Returns:
            Dict with reindexing statistics
        """
        if not self.retriever:
            return {
                "success": False,
                "error": "No retriever configured",
            }
        
        logger.info(f"Reindexing scheme {scheme_id}")
        
        # Load schemes and find the target
        schemes = load_schemes()
        target_scheme = None
        
        for scheme in schemes:
            if scheme.schemeId == scheme_id:
                target_scheme = scheme
                break
        
        if not target_scheme:
            return {
                "success": False,
                "error": f"Scheme {scheme_id} not found",
            }
        
        try:
            # Delete existing chunks
            if self.repository:
                self.repository.delete_scheme_chunks(scheme_id)
            
            # Index the scheme
            scheme_data = target_scheme.model_dump()
            chunk_count = self.retriever.index_scheme(
                scheme_id=scheme_id,
                scheme_data=scheme_data,
            )
            
            logger.info(f"Indexed scheme {scheme_id}: {chunk_count} chunks")
            
            return {
                "success": True,
                "scheme_id": scheme_id,
                "chunks_indexed": chunk_count,
            }
            
        except Exception as e:
            error_msg = f"Failed to index scheme {scheme_id}: {e}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg,
            }
