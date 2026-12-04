import json
import logging
import os

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

logger = logging.getLogger("autoelektrikas_ai.web_search")


def web_search_answer(query: str, vehicle: dict | None = None) -> dict:
    """
    Naudoja OpenAI web_search įrankį, jei paskyra/modelis tai palaiko.
    Jei nepalaiko, grąžina ok=False.
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_SEARCH_MODEL", os.getenv("OPENAI_MODEL", "gpt-4.1-mini")).strip()

    if not api_key or OpenAI is None:
        return {"ok": False, "error": "OpenAI web search neprieinamas."}

    vehicle = vehicle or {}
    prompt = {
        "query": query,
        "vehicle": vehicle,
        "instruction": (
            "Ieškok patikimos automobilių techninės informacijos. "
            "Pirmenybė gamintojo dokumentacijai. Patikrink modelį ir metus. "
            "Jei šaltinis nepatvirtina konkretaus modulio ar meniu kelio, jo nenurodyk. "
            "Atskirk hipotezes nuo faktų, registraciją nuo kodavimo. Iki 150 žodžių. "
            "Jei nerandi patikimo šaltinio, pasakyk, kad procedūra nepatvirtinta. "
            "Atsakyk lietuviškai. Nenaudok žodžio nulaužti/nulaužimas serviso atstatymui."
        ),
    }

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=model,
            tools=[{"type": "web_search_preview"}],
            tool_choice="required",
            input=[
                {
                    "role": "system",
                    "content": "Tu esi autoelektriko techninių šaltinių paieškos modulis. Nesugalvok procedūrų be šaltinio."
                },
                {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
            ],

        )
        sources = []
        for item in response.output:
            for content in getattr(item, "content", []) or []:
                for annotation in getattr(content, "annotations", []) or []:
                    url = getattr(annotation, "url", "")
                    if getattr(annotation, "type", "") == "url_citation" and url.startswith("https://") and url not in [x["url"] for x in sources]:
                        sources.append({"url": url})
        return {"ok": bool(sources), "sources": sources, "answer": response.output_text}

    except Exception as exc:
        logger.exception("OpenAI web search failed")
        return {"ok": False, "error": str(exc)}
