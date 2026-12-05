"""Conservative routing for source-dependent technical claims."""
import re
from multi_intent_engine import norm
from html import escape

def requires_evidence(text):
    return bool(re.search(r'registr|adapt|kodav|koduot|programav|programuot|pririst|reset|atstat|kalibr|pinout|kontaktu numer|per kuri modul', norm(text)))

def verified_answer(text, ctx):
    from online_sources.openai_web_search import web_search_answer
    vehicle = ctx.get('vehicle') or {}
    if not vehicle.get('model'):
        return 'Nurodykite automobilio markę, modelį ir metus.'
    result = web_search_answer(text, {k:vehicle[k] for k in ('brand','model','year','engine','variant','fuel','platform') if k in vehicle})
    if not result.get('ok') or not result.get('sources'):
        return 'Tikslios procedūros patvirtinti nepavyko. '+escape(result.get('reason') or 'Nepakanka patikimų techninių duomenų.')
    from technical_research_engine import format_result
    from vehicle_engine import vehicle_label
    return '🚗 <b>'+escape(vehicle_label(vehicle))+'</b>\n\n'+format_result(result)
