from diagnostic_document_engine import is_diagnostic, session_evidence, records
import os
import json
import logging
import datetime
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from flask import Flask, request, jsonify
from dotenv import load_dotenv

from response_formatter import clean_telegram_text, split_telegram_html
from vehicle_engine import detect_vehicle, vehicle_label
from vin_decoder_engine import decode_vin, merge_decoded_vehicle, vin_message
from intent_engine import detect_intent
from context_engine import update_context, clear_context, archive_context, archived_diagnostics_summary, load_context, has_active_diagnostic
from obd_engine import answer_obd
from procedure_engine import answer_procedure
from price_engine import price_answer
from ev_engine import battery_analysis
from service_engine import answer_service
from vision_engine import handle_vehicle_photo
from decision_tree_engine import handle_decision_callback
from decision_session import clear_decision_session
from v36_history import history_menu, restore
from multi_intent_engine import split_intents
from technical_validation_engine import requires_evidence, verified_answer
from diagnostic_continuation_engine import record_outcome
from repair_history_engine import add_repairs
from procedure_engine import answer_followup
from unified_router import resolve_route
from vehicle_profile_engine import get_vehicle_profile, profile_summary
from component_info_engine import answer_component, component_keyboard
from fuse_document_engine import resolve_fuse_documents, fuse_document_caption
from technical_library_engine import register_file, register_resolved_items, library_summary

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("autoelektrikas_ai")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
BASE_DIR = Path(__file__).parent
app = Flask(__name__)
_update_lock = threading.Lock()
_seen_updates = {}
_update_pool = ThreadPoolExecutor(max_workers=1)

START_TEXT = """🚗 <b>AutoElektrikas AI</b>

Automobilių elektros ir elektronikos diagnostikos asistentas.

📋 Įveskite automobilio duomenis ir apibūdinkite gedimą.

📎 Galite pateikti papildomą informaciją: kėbulo numerį (VIN), techninio paso duomenis, prietaisų skydelio pranešimus ar diagnostikos rezultatus – tai padės tiksliau nustatyti gedimą."""

def esc(value):
    return str(value or "").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

def telegram_api(method: str, payload: dict):
    if not BOT_TOKEN:
        logger.warning("TELEGRAM_BOT_TOKEN missing")
        return None
    try:
        r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", json=payload, timeout=25)
        if not r.ok:
            logger.error("Telegram error: %s %s", r.status_code, r.text)
        return r.json()
    except Exception as exc:
        logger.exception("Telegram request failed: %s", exc)
        return None

def send_message(chat_id, text, reply_markup=None):
    text = clean_telegram_text(text or "Atsakymo paruošti nepavyko.")
    chunks = split_telegram_html(text)
    if not chunks:
        chunks = ["Atsakymo paruošti nepavyko."]
    result = None
    for i, chunk in enumerate(chunks):
        payload = {"chat_id":chat_id,"text":chunk,"parse_mode":"HTML","disable_web_page_preview":True}
        if reply_markup and i == len(chunks)-1:
            payload["reply_markup"] = reply_markup
        result = telegram_api("sendMessage", payload)
        if not result or not result.get("ok"):
            logger.error("[V42.1] Delivery failed part=%s/%s", i+1, len(chunks))
            return result
    logger.info("[V42.1] Delivered parts=%s", len(chunks))
    return result

def send_document(chat_id, file_path: str, caption: str = "", reply_markup=None):
    if not BOT_TOKEN:
        return None
    data = {"chat_id": chat_id, "caption": clean_telegram_text(caption), "parse_mode": "HTML"}
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
    try:
        with open(file_path, "rb") as fh:
            r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument", data=data, files={"document": fh}, timeout=60)
        if not r.ok:
            logger.error("Telegram document error: %s %s", r.status_code, r.text)
        return r.json()
    except Exception as exc:
        logger.exception("Telegram document upload failed: %s", exc)
        return None

def send_photo(chat_id, file_path: str, caption: str = "", reply_markup=None):
    if not BOT_TOKEN:
        return None
    data = {"chat_id": chat_id, "caption": clean_telegram_text(caption), "parse_mode": "HTML"}
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
    try:
        with open(file_path, "rb") as fh:
            r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto", data=data, files={"photo": fh}, timeout=60)
        if not r.ok:
            logger.error("Telegram photo error: %s %s", r.status_code, r.text)
        return r.json()
    except Exception as exc:
        logger.exception("Telegram photo upload failed: %s", exc)
        return None

def send_fuse_schematics(chat_id: str, ctx: dict):
    send_message(chat_id, f"🔎 Ieškoma {esc(vehicle_label(ctx.get('vehicle') or {}))} saugiklių schemos...")
    result = resolve_fuse_documents(BASE_DIR, ctx)
    if not result.get("ok"):
        send_message(chat_id, result.get("message") or "Patvirtintos schemos rasti nepavyko.", clean_menu())
        return
    items = result.get("items") or []
    register_resolved_items(BASE_DIR, ctx, items)
    for index, item in enumerate(items):
        markup = clean_menu() if index == len(items) - 1 else None
        caption = fuse_document_caption(ctx, item)
        if item.get("type") == "photo":
            send_photo(chat_id, item.get("path"), caption, markup)
        else:
            send_document(chat_id, item.get("path"), caption, markup)

def clean_menu():
    return {"inline_keyboard":[[{"text":"🆕 Nauja diagnostika","callback_data":"new_diagnostic"}], [{"text":"📂 Ankstesnės diagnostikos","callback_data":"diagnostic_history"}]]}

def component_keyboard_or_menu(ctx: dict):
    vehicle = ctx.get("vehicle") if isinstance(ctx.get("vehicle"), dict) else {}
    if str(vehicle.get("brand", "")).lower() == "bmw" and str(vehicle.get("model", "")).lower().replace(" ", "") == "i3":
        try:
            return component_keyboard(BASE_DIR, ctx) or clean_menu()
        except Exception:
            logger.exception("[V56] Component menu failed")
            return clean_menu()
    return clean_menu()

def fallback_ai_answer(text: str, ctx: dict) -> str:
    profile = get_vehicle_profile(BASE_DIR, ctx)
    if not (ctx.get("vehicle") or {}).get("model"):
        return "Nurodykite automobilio markę, modelį ir metus arba atidarykite ankstesnę diagnostiką."
    if not OPENAI_API_KEY or OpenAI is None:
        return "Parašykite daugiau informacijos apie automobilį, gedimą arba patikros rezultatą."
    system = """Tu esi profesionalus autoelektrikas. Atsakyk lietuviškai, praktiškai ir aiškiai.
Atsakyk iki 150 žodžių. Vartotojo prielaidos nėra faktai. Nenurodyk nepatvirtintų modulių, kontaktų, meniu ar tikimybės procentų. Atskirai vertink atliktus remontus ir matavimus. Nekartok detalės keitimo be naujų įrodymų. Registracija, kodavimas ir programavimas nėra sinonimai.
Griežtai laikykis automobilio profilio. Jei pavaros tipas nežinomas, nekonstatuok, kad automobilis neturi HV baterijos. Nesiūlyk starterio, generatoriaus,
žvakių, ričių ar purkštukų, jei profilyje nurodyta, kad jų nėra."""
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        res = client.responses.create(
            model=OPENAI_MODEL,
            input=[
                {"role":"system","content":system},
                {"role":"user","content":json.dumps({"question":text,"context":ctx,"vehicle_profile":profile_summary(profile)}, ensure_ascii=False)}
            ],
            temperature=0.2,
        )
        return esc(res.output_text) or "Nepavyko paruošti atsakymo."
    except Exception:
        logger.exception("AI fallback failed")
        return "Nepavyko paruošti atsakymo. Parašykite daugiau automobilio duomenų arba gedimo požymių."

def handle_new_diagnostic(chat_id: str):
    clear_decision_session(BASE_DIR, chat_id)
    case_id = archive_context(BASE_DIR, chat_id)
    text = (
        "📂 Ankstesnė diagnostika išsaugota.\n\n"
        "🆕 Nauja diagnostikos sesija pradėta.\n\n"
        "Įveskite automobilio duomenis ir apibūdinkite gedimą."
        if case_id
        else
        "🆕 Nauja diagnostikos sesija pradėta.\n\n"
        "Įveskite automobilio duomenis ir apibūdinkite gedimą."
    )
    send_message(chat_id, text, clean_menu())

@app.route("/", methods=["GET"])
def health():
    return jsonify({"status":"ok","service":"AutoElektrikas AI V56","architecture":"vehicle_profile_first","time":datetime.datetime.now(datetime.UTC).isoformat()})

@app.route("/telegram-webhook", methods=["POST"])
def telegram_webhook():
    update = request.get_json(silent=True) or {}
    uid = update.get("update_id")
    if not isinstance(uid, int):
        return jsonify({"ok":True})
    with _update_lock:
        now = time.monotonic()
        for key in list(_seen_updates):
            if now - _seen_updates[key] > 86400:
                del _seen_updates[key]
        if uid in _seen_updates:
            logger.info("[V41] Duplicate update ignored: %s", uid)
            return jsonify({"ok":True})
        _seen_updates[uid] = now
        _update_pool.submit(_process_update, update)
    return jsonify({"ok":True})

def _process_update(update):
    with app.app_context():
        try:
            _handle_update(update)
        except Exception:
            logger.exception("[V56] Update processing failed")
            msg = update.get("message") or (update.get("callback_query") or {}).get("message") or {}
            chat_id = msg.get("chat", {}).get("id")
            if chat_id:
                send_message(chat_id, "Nepavyko užbaigti analizės. Bandykite dar kartą.", clean_menu())

def _handle_update(update):
    callback = update.get("callback_query")
    if callback:
        if callback.get("id"):
            telegram_api("answerCallbackQuery", {"callback_query_id":callback.get("id")})
        chat_id = str(callback.get("message",{}).get("chat",{}).get("id",""))
        data = callback.get("data","")
        if not chat_id:
            return jsonify({"ok":True})
        if data.startswith("dt:"):
            answer, markup = handle_decision_callback(BASE_DIR, chat_id, data)
            send_message(chat_id, answer, markup)
            return jsonify({"ok":True})
        if data.startswith("comp:"):
            ctx = load_context(BASE_DIR, chat_id)
            topic = data.split(":", 1)[1]
            if topic == "diagram":
                send_fuse_schematics(chat_id, ctx)
                return jsonify({"ok":True})
            if topic == "library":
                send_message(chat_id, library_summary(BASE_DIR, ctx), component_keyboard_or_menu(ctx))
                return jsonify({"ok":True})
            answer, markup = answer_component(BASE_DIR, "", ctx, forced_topic=topic)
            send_message(chat_id, answer or "Šiam automobiliui informacija dar neparuošta.", markup or clean_menu())
            return jsonify({"ok":True})
        if data in {"new_case", "new_diagnostic"}:
            handle_new_diagnostic(chat_id)
            return jsonify({"ok":True})
        if data.startswith("open:"):
            ctx = restore(BASE_DIR, chat_id, data[5:])
            if ctx:
                clear_decision_session(BASE_DIR, chat_id)
                result = ctx.get("diagnostic_result") or {}
                repairs = "\n".join(esc(r.get("text")) for r in ctx.get("repairs", []))
                send_message(chat_id, "🚗 <b>"+esc(vehicle_label(ctx.get("vehicle") or {}))+"</b>\n"+esc(result.get("text"))+"\n"+repairs+"\n\nDiagnostika atidaryta. Įveskite naujus matavimus arba atliktus darbus.", clean_menu())
            else:
                send_message(chat_id, "Diagnostika nerasta.", clean_menu())
            return jsonify({"ok":True})
        if data == "diagnostic_history":
            send_message(chat_id, archived_diagnostics_summary(BASE_DIR, chat_id), history_menu(BASE_DIR, chat_id, clean_menu()))
            return jsonify({"ok":True})
        send_message(chat_id, "Pasirinkimas neatpažintas.")
        return jsonify({"ok":True})

    message = update.get("message",{})
    chat_id = str(message.get("chat",{}).get("id",""))
    if not chat_id:
        return jsonify({"ok":True})

    if message.get("photo") or message.get("document"):
        send_message(chat_id, "Analizuoju…")
        previous_ctx = load_context(BASE_DIR, chat_id)
        active_before_upload = has_active_diagnostic(previous_ctx)
        answer, ctx_extra = handle_vehicle_photo(BASE_DIR, BOT_TOKEN, chat_id, message)
        updated_ctx = previous_ctx
        if ctx_extra:
            vision = ctx_extra.get("_vision_result") or {}
            if vision.get("ok"):
                evidence = session_evidence(previous_ctx, vision) if is_diagnostic(vision) else list(previous_ctx.get("uploaded_diagnostics") or [])
                evidence.append(vision)
                ctx_extra["uploaded_diagnostics"] = evidence[-20:]
                if is_diagnostic(vision):
                    ctx_extra["active_diagnostic"] = True
            context_payload = {k: v for k, v in ctx_extra.items() if not str(k).startswith("_")}
            if context_payload:
                updated_ctx = update_context(BASE_DIR, chat_id, "Įkeltas dokumentas", context_payload)
            uploaded_file = ctx_extra.get("_uploaded_file")
            if uploaded_file:
                stored = register_file(
                    BASE_DIR,
                    updated_ctx,
                    uploaded_file,
                    source_name="Telegram įkėlimas",
                    vision_result=ctx_extra.get("_vision_result") or {},
                    confidence="user_uploaded",
                )
                if stored.get("ok"):
                    logger.info("[V56] Uploaded file registered")
        if ctx_extra and is_diagnostic(ctx_extra.get("_vision_result") or {}):
            current = ctx_extra["_vision_result"]
            prior = session_evidence(previous_ctx, current)
            question = "Išanalizuok naujausią diagnostikos ataskaitą ir ankstesnius tos sesijos diagnostikos duomenis. Prioritetai, galimos priežastys, pasekminiai kodai, konkretūs saugūs tolesni patikrinimai. Būsenų nespėliok. Skirtingų skenavimų nelaikyk vienalaikiais. HV gedimų atveju nesiūlyk atidaryti HV sistemos ar apeiti apsaugų. Naujausi įrašai: " + json.dumps(records(current), ensure_ascii=False) + " Pranešimai: " + json.dumps(current.get("notes") or [], ensure_ascii=False)
            analysis = fallback_ai_answer(question, updated_ctx)
            answer += "\n\n<b>Diagnostikos vertinimas</b>\n" + analysis
            updated_ctx = update_context(BASE_DIR, chat_id, "Diagnostikos ataskaita", {"diagnostic_result": {"text": analysis}, "active_diagnostic": True})
            send_message(chat_id, answer, component_keyboard_or_menu(updated_ctx))
        elif active_before_upload:
            
            send_message(chat_id, answer, component_keyboard_or_menu(updated_ctx))
        else:
            answer += "\n\nDabar apibūdinkite gedimą."
            send_message(chat_id, answer, clean_menu())
        return jsonify({"ok":True})

    text = (message.get("text") or "").strip()
    if not text:
        send_message(chat_id, "Įveskite automobilio duomenis ir apibūdinkite gedimą.")
        return jsonify({"ok":True})

    previous_ctx = load_context(BASE_DIR, chat_id)
    active_before_message = has_active_diagnostic(previous_ctx)
    ctx = update_context(BASE_DIR, chat_id, text)
    intent = detect_intent(text, ctx)

    if intent == "START":
        send_message(chat_id, START_TEXT)
        return jsonify({"ok":True})
    if intent == "NEW_CASE":
        handle_new_diagnostic(chat_id)
        return jsonify({"ok":True})
    if intent == "CLEAR":
        clear_context(BASE_DIR, chat_id)
        send_message(chat_id, "Diagnostikos sesija išvalyta. Galite pradėti iš naujo.", clean_menu())
        return jsonify({"ok":True})

    vehicle = detect_vehicle(text)
    if intent == "VIN" and vehicle.get("vin"):
        decoded = decode_vin(vehicle.get("vin"))
        if not decoded.get("ok"):
            send_message(chat_id, f"⚠️ {esc(decoded.get('error') or 'VIN nepavyko dekoduoti.')}", clean_menu())
            return jsonify({"ok": True})

        merged_vehicle = merge_decoded_vehicle(previous_ctx.get("vehicle"), decoded)
        ctx = update_context(BASE_DIR, chat_id, "VIN susietas", {"vehicle": merged_vehicle})
        markup = component_keyboard_or_menu(ctx) if active_before_message else clean_menu()
        send_message(chat_id, vin_message(ctx.get("vehicle") or merged_vehicle, active_before_message), markup)
        return jsonify({"ok":True})

    outcome = record_outcome(BASE_DIR, chat_id, text, ctx)
    if outcome:
        parts = ["📝 <b>Remonto rezultatas:</b> " + ("gedimas liko." if outcome == "unresolved" else "gedimas pašalintas.")]
        if requires_evidence(text):
            parts.append("Registracijos poreikis nėra patvirtinta gedimo priežastis." if outcome == "unresolved" else "")
            parts.append(verified_answer(text, ctx))
        if outcome == "unresolved":
            parts.append("Kokius klaidų kodus ir matavimų rezultatus gavote po remonto?")
        send_message(chat_id, "\n\n".join(filter(None, parts)), clean_menu())
        return jsonify({"ok":True})
    repairs, questions = split_intents(text)
    if repairs:
        if not (ctx.get("vehicle") or {}).get("model"):
            send_message(chat_id, "Pasirinkite ankstesnę diagnostiką arba nurodykite automobilį.", history_menu(BASE_DIR, chat_id, clean_menu()))
            return jsonify({"ok":True})
        ctx = add_repairs(BASE_DIR, chat_id, repairs)
        parts = ["🚗 <b>" + esc(vehicle_label(ctx.get("vehicle") or {})) + "</b>", "📝 <b>Atliktas remontas įrašytas.</b>\n" + "\n".join(esc(r) for r in repairs)]
        for question in questions:
            answer = answer_followup(BASE_DIR, question, ctx, repairs)
            parts.append(answer or esc(fallback_ai_answer(question, ctx)))
        parts.append("Ar po remonto gedimas išnyko?")
        send_message(chat_id, "\n\n".join(parts), clean_menu())
        return jsonify({"ok":True})

    # Matavimo ir patikros procedūros turi prioritetą prieš komponentų vietų
    # biblioteką. Pvz. „kaip patikrinti 12 V akumuliatorių“ yra procedūra,
    # o ne modelio specifinės komponento vietos užklausa.
    if requires_evidence(text):
        send_message(chat_id, "Analizuoju…")
        send_message(chat_id, verified_answer(text, ctx), clean_menu())
        return jsonify({"ok":True})
    procedure_answer = answer_procedure(BASE_DIR, text, ctx)
    if procedure_answer:
        send_message(chat_id, procedure_answer, clean_menu())
        return jsonify({"ok": True})

    from multi_intent_engine import norm
    import re
    if re.search(r'\b(kaip|procedura|instrukcija|surask internete)\b', norm(text)) and (ctx.get('vehicle') or {}).get('model'):
        send_message(chat_id, "Analizuoju…")
        send_message(chat_id, verified_answer(text, ctx), clean_menu())
        return jsonify({"ok":True})

    component_answer, component_markup = answer_component(BASE_DIR, text, ctx)
    if component_answer:
        send_message(chat_id, component_answer, component_markup)
        return jsonify({"ok":True})

    route = resolve_route(BASE_DIR, chat_id, text, ctx)
    route_name = route.get("route")

    if route_name == "PROFILE_WARNING":
        profile = route.get("profile",{})
        send_message(chat_id, f"🚗 <b>Automobilio profilio patikra</b>\n\nAutomobilis:\n{esc(profile.get('vehicle_label'))}\n\n{esc(route.get('message'))}", clean_menu())
        return jsonify({"ok":True})

    if route_name in ["DECISION_TREE","SYMPTOM_TREE"]:
        answer = route.get("answer")
        if route.get("profile_note"):
            answer = f"🚗 <b>Automobilio profilio patikra</b>\n\n{esc(route.get('profile_note'))}\n\nParinkta EV / READY diagnostikos eiga:\n\n{answer}"
        send_message(chat_id, answer, route.get("markup"))
        return jsonify({"ok":True})

    if route_name == "OBD":
        send_message(chat_id, answer_obd(BASE_DIR, text, ctx), clean_menu())
        return jsonify({"ok":True})
    if route_name == "PRICE":
        send_message(chat_id, price_answer(text, ctx), clean_menu())
        return jsonify({"ok":True})
    service_answer = answer_service(BASE_DIR, text, ctx)
    if service_answer:
        send_message(chat_id, service_answer, clean_menu())
        return jsonify({"ok":True})

    if route_name == "EV":
        send_message(chat_id, battery_analysis(ctx), clean_menu())
        return jsonify({"ok":True})

    if vehicle and len(text.split()) <= 5:
        profile = get_vehicle_profile(BASE_DIR, ctx)
        send_message(chat_id, f"🚗 <b>Automobilio duomenys gauti</b>\n\nAutomobilis:\n{esc(vehicle_label(ctx.get('vehicle') or vehicle))}\n\nPavaros tipas:\n{esc(profile.get('platform'))}\n\nDabar apibūdinkite gedimą.", clean_menu())
        return jsonify({"ok":True})

    send_message(chat_id, fallback_ai_answer(text, ctx), clean_menu())
    return jsonify({"ok":True})

if __name__ == "__main__":
    port = int(os.getenv("PORT","5000"))
    app.run(host="0.0.0.0", port=port)
