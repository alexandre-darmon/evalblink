"""Offline cost estimation for ``evalblink run --dry-run``.

Pure logic: given a benchmark config and a pricing catalog (from
``openrouter.fetch_models``), estimate what a full run would cost *without*
calling the completions API. Like ``analysis``/``compare``, this module only
decides — ``reporter.render_estimate`` formats the result.

Estimates are deliberately rough and honest:
- prompt tokens ≈ ``len(text) / 4`` (the ~4-chars-per-token rule of thumb),
- completion tokens = the configured ``max_tokens`` (a ceiling — real outputs
  are usually shorter), capped at the model's own output limit from the catalog;
  a budget above that limit is reported in ``over_output_limit``,
- every one of ``repeats`` runs of a case is a full call,
- a local model (``ollama:llama3.2``) needs no catalog: it costs its
  provider's ``pricing`` (USD per million tokens), or nothing when the provider
  sets no ``pricing``; a provider with ``pricing`` that doesn't price the model
  leaves its cost unknown,
- a model without a price (absent from the catalog, or priced ``None`` there)
  has an unknown cost: ``None`` in its rows, left out of the totals.
"""

from __future__ import annotations

import difflib
import math

from . import providers, reco
from .dataset import judge_setting
from .runner import render_template
from .schemas import DEFAULT_JUDGE_MAX_TOKENS, DEFAULT_MAX_TOKENS, setting


def _est_tokens(text) -> int:
    """Rough token count for ``text`` using the ~4-chars-per-token heuristic."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def _endpoint(model, providers_config):
    try:
        return providers.resolve(model, providers_config)
    except providers.ProviderError:  # `validate` rejects it first
        return None


def _configured_price(model, providers_config) -> bool:
    """True when ``model``'s provider ``pricing`` gives it a price."""
    endpoint = _endpoint(model, providers_config)
    return endpoint is not None and endpoint.price is not None


def _local_price(model, providers_config):
    """``(input, output)`` USD per token for a local / gateway ``model``: its
    provider's ``pricing``; ``(0, 0)`` when the provider sets none; ``None``
    when it sets ``pricing`` without a price for this model."""
    endpoint = _endpoint(model, providers_config)
    if endpoint is None:
        return 0.0, 0.0
    if endpoint.price is not None:
        return endpoint.price
    return None if endpoint.has_pricing else (0.0, 0.0)


def _price(models_meta, model, missing, providers_config=None):
    """Pricing for ``model``; records a miss (and returns ``None``) when unknown —
    absent from the catalog, or priced ``None`` there (``openrouter`` maps a
    negative / non-numeric catalog price to ``None``), or a local model its
    provider's ``pricing`` leaves out."""
    if providers.is_local(model):  # your own server or gateway: its `pricing`
        price = _local_price(model, providers_config)
        if price is None and model not in missing:
            missing.append(model)
        return price
    meta = models_meta.get(model)
    if meta is None or meta.get("prompt") is None or meta.get("completion") is None:
        if model not in missing:
            missing.append(model)
        return None
    return meta["prompt"], meta["completion"]


def _capped(limits, model, budget, setting, over):
    """``budget`` capped at ``model``'s output limit; records each excess once."""
    cap = limits.get(model)
    if cap is None or budget <= cap:
        return budget
    entry = {"model": model, "setting": setting, "budget": budget, "limit": cap}
    if entry not in over:
        over.append(entry)
    return cap


def estimate(config, models_meta) -> dict:
    """Estimate the cost of running ``config`` against ``models_meta`` pricing.

    Returns a dict of per-(model, prompt_id) rows plus grand totals, the set of
    models with no pricing, and the ``max_cost_usd`` budget verdict. A row's
    ``est_cost`` (``est_judge_cost``) is ``None`` when the candidate (judge) has
    no price; the totals leave such costs out rather than count them as $0.
    """
    inference = config.get("inference") or {}
    max_tokens = setting(inference, "max_tokens", DEFAULT_MAX_TOKENS)
    evaluation = config.get("evaluation") or {}
    judge_model = evaluation.get("judge_model")
    judge_max_tokens = evaluation.get("judge_max_tokens")
    if judge_max_tokens is None:
        judge_max_tokens = DEFAULT_JUDGE_MAX_TOKENS
    # Each model's output limit; a vendor's own (`openai:…`) under the id the
    # config gives it (`main._with_catalog_prices`).
    limits = {m: meta.get("max_output") for m, meta in models_meta.items()}
    limits.update(config.get("_max_output") or {})
    missing: list = []
    over: list = []
    providers_config = config.get("providers")
    # Every repeat is a full, paid call (and judge call).
    repeats = config.get("repeats") or 1

    rows = []
    total_cost = 0.0
    total_judge_cost = 0.0

    for model in config["models"]:
        cand_price = _price(models_meta, model, missing, providers_config)
        cand_tokens = _capped(limits, model, max_tokens, "inference.max_tokens", over)
        for prompt in config["prompts"]:
            est_prompt_tokens = 0
            est_completion_tokens = 0
            est_cost = 0.0
            est_judge_cost = 0.0
            judge_unpriced = False
            for test_case in config["test_cases"]:
                rendered, rendered_system = render_template(
                    prompt, config.get("variables"), test_case
                )
                prompt_tok = _est_tokens((rendered_system or "") + rendered)
                est_prompt_tokens += prompt_tok * repeats
                est_completion_tokens += cand_tokens * repeats
                if cand_price is not None:
                    est_cost += repeats * (
                        prompt_tok * cand_price[0] + cand_tokens * cand_price[1]
                    )
                if test_case.get("evaluation") == "llm_judge":
                    judge_price = _price(
                        models_meta, judge_model, missing, providers_config
                    )
                    # The judge sees the rendered prompt, the criteria, and the
                    # candidate's response (unknown here — assume its full budget).
                    judge_prompt_tok = (
                        prompt_tok
                        + _est_tokens(test_case.get("criteria", ""))
                        + cand_tokens
                    )
                    judge_tokens = _capped(
                        limits,
                        judge_model,
                        judge_max_tokens,
                        judge_setting(config, "judge_max_tokens"),
                        over,
                    )
                    if judge_price is None:
                        judge_unpriced = True
                    else:
                        est_judge_cost += repeats * (
                            judge_prompt_tok * judge_price[0]
                            + judge_tokens * judge_price[1]
                        )
            rows.append(
                {
                    "model": model,
                    "prompt_id": prompt["id"],
                    "est_prompt_tokens": est_prompt_tokens,
                    "est_completion_tokens": est_completion_tokens,
                    # None: no price, so no estimate (never a made-up $0).
                    "est_cost": None if cand_price is None else est_cost,
                    "est_judge_cost": None if judge_unpriced else est_judge_cost,
                }
            )
            total_cost += est_cost + est_judge_cost
            total_judge_cost += est_judge_cost

    # `advanced_reco.auto`: one advisor call after the run, at its worst.
    advisor = None
    model = reco.advisor(config)
    if model is not None:
        settings = reco.settings(config)
        prompt_tok, completion_tok = reco.estimate_tokens(config, settings)
        completion_tok = _capped(
            limits, model, completion_tok, "advanced_reco.max_tokens", over
        )
        price = _price(models_meta, model, missing, providers_config)
        cost = None
        if price is not None:
            cost = prompt_tok * price[0] + completion_tok * price[1]
            total_cost += cost
        advisor = {
            "model": model,
            "est_prompt_tokens": prompt_tok,
            "est_completion_tokens": completion_tok,
            "est_cost": cost,
        }

    # Absent from a non-empty catalog: almost always a typo, and every call to
    # it would fail — unlike a listed model whose price is just unknown. A
    # local model is never in the catalog.
    unknown = [
        m
        for m in missing
        if models_meta and m not in models_meta and not providers.is_local(m)
    ]
    unknown_models = [
        {
            "model": m,
            "suggestion": next(
                iter(difflib.get_close_matches(str(m), models_meta, n=1)), None
            ),
        }
        for m in unknown
    ]

    called = providers.called_models(config)
    local = [m for m in called if providers.is_local(m)]
    # Local models priced by their provider's `pricing`, and those at $0.
    priced = [m for m in local if _configured_price(m, providers_config)]
    # A vendor's model at its OpenRouter price: `main` has said so already.
    from_catalog = config.get("_catalog_priced") or []
    max_cost_usd = config.get("max_cost_usd")
    over_budget = max_cost_usd is not None and total_cost > max_cost_usd
    return {
        "rows": rows,
        "total_cost": total_cost,
        "judge_cost": total_judge_cost,
        # The `advanced_reco` advisor call (`auto: true`), else None.
        "advisor": advisor,
        "missing_pricing": [m for m in missing if m not in unknown],
        "unknown_models": unknown_models,
        "over_output_limit": over,
        "max_cost_usd": max_cost_usd,
        "over_budget": over_budget,
        # Local models at $0 (their provider sets no `pricing`), and those
        # priced from `providers.<name>.pricing`.
        "local_models": [m for m in local if m not in priced and m not in missing],
        "priced_local_models": [m for m in priced if m not in from_catalog],
    }
