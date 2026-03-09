"""
CivicBridge AI — Background Task Worker
Handles heavy operations asynchronously to keep API responses fast.

Tasks:
- AI explanation generation
- Opportunity recomputation
- Sync queue processing
- RAG index rebuilding
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class BackgroundWorker:
    """
    Background task worker for heavy operations.
    
    Uses asyncio for non-blocking execution.
    Tasks are queued and processed in order.
    """
    
    def __init__(self):
        self._tasks: Dict[str, asyncio.Task] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
    
    async def start(self):
        """Start the background worker."""
        if self._running:
            return
        
        self._running = True
        self._worker_task = asyncio.create_task(self._process_queue())
        logger.info("✅ Background worker started")
    
    async def stop(self):
        """Stop the background worker gracefully."""
        self._running = False
        
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Background worker stopped")
    
    async def _process_queue(self):
        """Process tasks from the queue."""
        while self._running:
            try:
                # Get next task (with timeout to allow checking _running)
                try:
                    task_func, task_args, task_kwargs = await asyncio.wait_for(
                        self._queue.get(),
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue
                
                # Execute task
                try:
                    import inspect
                    if inspect.iscoroutinefunction(task_func):
                        await task_func(*task_args, **task_kwargs)
                    else:
                        task_func(*task_args, **task_kwargs)
                    
                    logger.debug(f"Background task completed: {task_func.__name__}")
                
                except Exception as e:
                    logger.error(f"Background task failed: {task_func.__name__} - {e}")
                
                finally:
                    self._queue.task_done()
            
            except Exception as e:
                logger.error(f"Queue processing error: {e}")
    
    def submit(
        self,
        task_func: Callable,
        *args,
        **kwargs
    ) -> None:
        """
        Submit a task to the background queue.
        
        Args:
            task_func: Function to execute (can be sync or async)
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function
        """
        try:
            self._queue.put_nowait((task_func, args, kwargs))
            logger.debug(f"Task queued: {task_func.__name__}")
        except asyncio.QueueFull:
            logger.warning(f"Task queue full, dropping task: {task_func.__name__}")
    
    def submit_ai_explanation(
        self,
        llm_client: Any,
        result: Dict[str, Any],
        scheme_id: str,
    ) -> None:
        """
        Queue AI explanation generation.
        
        This is a heavy operation that can be done in background.
        """
        async def generate_explanation():
            try:
                explanation = llm_client.explain_eligibility(result, scheme_id=scheme_id)
                logger.info(f"Generated AI explanation for scheme {scheme_id}")
                return explanation
            except Exception as e:
                logger.error(f"AI explanation failed for {scheme_id}: {e}")
        
        self.submit(generate_explanation)
    
    def submit_opportunity_recompute(
        self,
        opportunity_service: Any,
        user_id: str,
        user_profile: Dict[str, Any],
        prioritize_emergency: bool = False,
    ) -> None:
        """
        Queue opportunity recomputation.
        
        This is triggered by profile changes and can be done in background.
        """
        async def recompute():
            try:
                result = opportunity_service.recompute_for_user(
                    user_id=user_id,
                    user_profile=user_profile,
                    prioritize_emergency=prioritize_emergency,
                )
                logger.info(
                    f"Recomputed opportunities for {user_id}: "
                    f"{result['eligible_count']} eligible"
                )
                return result
            except Exception as e:
                logger.error(f"Opportunity recompute failed for {user_id}: {e}")
        
        self.submit(recompute)
    
    def submit_sync_processing(
        self,
        sync_manager: Any,
    ) -> None:
        """
        Queue sync queue processing.
        
        Processes pending offline operations.
        """
        def process_sync():
            try:
                result = sync_manager.process_sync_queue()
                logger.info(
                    f"Processed sync queue: {result['processed']} operations, "
                    f"{result['succeeded']} succeeded"
                )
                return result
            except Exception as e:
                logger.error(f"Sync processing failed: {e}")
        
        self.submit(process_sync)
    
    def submit_rag_reindex(
        self,
        admin_service: Any,
        scheme_id: Optional[str] = None,
    ) -> None:
        """
        Queue RAG index rebuild.
        
        This is a heavy operation that should be done in background.
        """
        def reindex():
            try:
                if scheme_id:
                    result = admin_service.reindex_single_scheme(scheme_id)
                    logger.info(f"Reindexed scheme {scheme_id}")
                else:
                    result = admin_service.reindex_schemes()
                    logger.info(f"Reindexed all schemes: {result['indexed_count']} schemes")
                return result
            except Exception as e:
                logger.error(f"RAG reindex failed: {e}")
        
        self.submit(reindex)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get worker statistics."""
        return {
            "running": self._running,
            "queue_size": self._queue.qsize(),
            "active_tasks": len(self._tasks),
        }


# Global worker instance
_worker_instance: Optional[BackgroundWorker] = None


def get_worker() -> BackgroundWorker:
    """Get or create global worker instance."""
    global _worker_instance
    if _worker_instance is None:
        _worker_instance = BackgroundWorker()
    return _worker_instance
