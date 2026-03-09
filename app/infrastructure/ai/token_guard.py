"""
CivicBridge AI — Token & Cost Guard
Estimates token usage, enforces budget limits, and logs usage metrics.

Cost model (Claude 3 Sonnet on Amazon Bedrock):
  Input:  $0.003 / 1K tokens  ($3.00 / 1M tokens)
  Output: $0.015 / 1K tokens  ($15.00 / 1M tokens)

Budget target: $200–$250 AWS credit allocation for Bedrock usage.
At $0.003/1K input + $0.015/1K output, this supports roughly:
  - ~10M input tokens + ~10M output tokens  (mixed workload)
  - ~50,000 typical requests  (avg 200 input + 200 output tokens each)

Guard strategy:
  1. Estimate token count before every call
  2. Reject inputs exceeding MAX_INPUT_TOKENS
  3. Cap output tokens per template via PromptConfig.max_tokens
  4. Log every invocation with token counts for CloudWatch monitoring
  5. Alert if per-call cost exceeds MAX_SINGLE_CALL_COST
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Claude 3 Sonnet pricing (per token)
INPUT_COST_PER_TOKEN = 0.003 / 1000     # $0.000003
OUTPUT_COST_PER_TOKEN = 0.015 / 1000     # $0.000015

# Guard limits (optimized for lower latency)
MAX_INPUT_TOKENS = 2000        # Reject inputs longer than this
MAX_OUTPUT_TOKENS = 400        # Absolute ceiling regardless of template
MAX_SINGLE_CALL_COST = 0.10   # $0.10 per call ceiling

# Budget tracking
TOTAL_BUDGET = 250.00          # $250 credit budget


# ---------------------------------------------------------------------------
# Token estimation
# ---------------------------------------------------------------------------

def estimate_tokens(text: str) -> int:
    """
    Estimate token count for a text string.

    Uses char/4 heuristic which is a reasonable approximation for Claude
    on English text.  Claude's actual tokenizer averages ~3.5–4.5 chars
    per token depending on content.

    Args:
        text: input text string

    Returns:
        Estimated token count (integer)
    """
    if not text:
        return 0
    return max(1, len(text) // 4)


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    """
    Estimate the cost of a Bedrock invocation in USD.

    Args:
        input_tokens:  estimated input token count
        output_tokens: max output tokens configured

    Returns:
        Estimated cost in USD
    """
    return (
        input_tokens * INPUT_COST_PER_TOKEN
        + output_tokens * OUTPUT_COST_PER_TOKEN
    )


# ---------------------------------------------------------------------------
# Budget check
# ---------------------------------------------------------------------------

class TokenBudgetExceeded(Exception):
    """Raised when a request would exceed token or cost limits."""
    pass


def check_budget(
    input_text: str,
    max_output_tokens: int,
    model_id: str = "anthropic.claude-3-sonnet-20240229-v1:0",
) -> Dict[str, Any]:
    """
    Pre-flight check before invoking Bedrock.

    Validates:
      1. Input tokens ≤ MAX_INPUT_TOKENS
      2. Output tokens ≤ MAX_OUTPUT_TOKENS
      3. Estimated cost ≤ MAX_SINGLE_CALL_COST

    Args:
        input_text:        the full prompt text (system + user)
        max_output_tokens: the max_tokens setting for this call
        model_id:          Bedrock model identifier

    Returns:
        Dict with estimation details if approved

    Raises:
        TokenBudgetExceeded: if any limit is breached
    """
    input_tokens = estimate_tokens(input_text)
    output_tokens = min(max_output_tokens, MAX_OUTPUT_TOKENS)
    cost = estimate_cost(input_tokens, output_tokens)

    details = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": round(cost, 6),
        "model_id": model_id,
        "approved": True,
    }

    if input_tokens > MAX_INPUT_TOKENS:
        details["approved"] = False
        details["reason"] = (
            f"Input tokens ({input_tokens}) exceed limit ({MAX_INPUT_TOKENS})"
        )
        logger.warning(f"TokenGuard: REJECTED — {details['reason']}")
        raise TokenBudgetExceeded(details["reason"])

    if output_tokens > MAX_OUTPUT_TOKENS:
        details["approved"] = False
        details["reason"] = (
            f"Output tokens ({output_tokens}) exceed limit ({MAX_OUTPUT_TOKENS})"
        )
        logger.warning(f"TokenGuard: REJECTED — {details['reason']}")
        raise TokenBudgetExceeded(details["reason"])

    if cost > MAX_SINGLE_CALL_COST:
        details["approved"] = False
        details["reason"] = (
            f"Estimated cost (${cost:.4f}) exceeds per-call limit "
            f"(${MAX_SINGLE_CALL_COST})"
        )
        logger.warning(f"TokenGuard: REJECTED — {details['reason']}")
        raise TokenBudgetExceeded(details["reason"])

    logger.debug(
        f"TokenGuard: APPROVED — input={input_tokens}, "
        f"output={output_tokens}, cost=${cost:.6f}"
    )
    return details


# ---------------------------------------------------------------------------
# Usage logging (CloudWatch-compatible structured JSON)
# ---------------------------------------------------------------------------

def log_usage(
    feature: str,
    input_tokens: int,
    output_tokens: int,
    duration_ms: float,
    model_id: str,
    success: bool,
    error: Optional[str] = None,
) -> None:
    """
    Log Bedrock usage metrics in structured JSON for CloudWatch.

    Fields are designed for CloudWatch Logs Insights queries:
        fields feature, input_tokens, output_tokens, cost_usd, duration_ms
        | filter success = true
        | stats sum(cost_usd) as total_cost by feature

    No PII is included in these logs.
    """
    cost = estimate_cost(input_tokens, output_tokens)
    metric = {
        "metric_type": "bedrock_usage",
        "feature": feature,
        "model_id": model_id,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cost_usd": round(cost, 6),
        "duration_ms": round(duration_ms, 1),
        "success": success,
        "timestamp": time.time(),
    }
    if error:
        metric["error"] = error[:200]  # Truncate to avoid log bloat

    # Emit as structured JSON line for CloudWatch parsing
    logger.info(f"BEDROCK_USAGE: {json.dumps(metric)}")
