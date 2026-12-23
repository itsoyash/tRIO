"""Call-scoped Pico tools. Services and authorization come from the authenticated gateway."""
import asyncio
import json
import time
from google.genai import types


def audit(context, tool, outcome, started):
    if context is not None:
        print("pico_tool", json.dumps(dict(context, tool=tool, outcome=outcome,
              ms=round((time.monotonic()-started)*1000))), flush=True)


_NE_SMALL = """शून्य एक दुई तीन चार पाँच छ सात आठ नौ
दस एघार बाह्र तेह्र चौध पन्ध्र सोह्र सत्र अठार उन्नाइस
बीस एक्काइस बाइस तेइस चौबीस पच्चीस छब्बीस सत्ताइस अठ्ठाइस उनन्तीस
तीस एकतीस बत्तीस तेत्तीस चौँतीस पैँतीस छत्तीस सैँतीस अठतीस उनन्चालीस
चालीस एकचालीस बयालीस त्रिचालीस चवालीस पैँतालीस छयालीस सतचालीस अठचालीस उनन्चास
पचास एकाउन्न बाउन्न त्रिपन्न चौवन्न पचपन्न छपन्न सन्ताउन्न अन्ठाउन्न उनन्साठी
साठी एकसट्ठी बयसट्ठी त्रिसट्ठी चौसट्ठी पैँसट्ठी छयसट्ठी सतसट्ठी अठसट्ठी उनन्सत्तरी
सत्तरी एकहत्तर बहत्तर त्रिहत्तर चौहत्तर पचहत्तर छयहत्तर सतहत्तर अठहत्तर उनासी
असी एकासी बयासी त्रियासी चौरासी पचासी छयासी सतासी अठासी उनान्नब्बे
नब्बे एकान्नब्बे बयानब्बे त्रियानब्बे चौरानब्बे पन्चानब्बे छयानब्बे सन्तानब्बे अन्ठानब्बे उनान्सय""".split()


def nepali_number(n):
    """Spell numeric fields only. Product names, barcodes and shelf IDs stay intact."""
    if type(n) is not int or n < 0:
        return str(n)
    if n < 100:
        return _NE_SMALL[n]
    for scale, word in ((10**11,"खर्ब"), (10**9,"अर्ब"), (10**7,"करोड"),
                        (10**5,"लाख"), (1000,"हजार"), (100,"सय")):
        if n >= scale:
            count, rest = divmod(n, scale)
            return f"{nepali_number(count)} {word}" + (" " + nepali_number(rest) if rest else "")


def shop_answer(row, intent, english=False, *, spoken=False):
    number = nepali_number if spoken and not english else str
    name = row["name"] if english else row.get("nepali") or row["name"]
    if intent=='location':
        shelf = row.get('shelf')
        if not shelf:
            return "No shelf recorded." if english else "कहाँ राखेको हो, लेखिएको छैन।"
        return f"{name} is at {shelf}." if english else f"{name} {shelf} मा छ।"
    if intent=='stock' and row.get('stockPending'):
        return "Quantity unspecified. Enter a count before selling." if english else "कति वटा छ भनेर राखिएको छैन। बेच्नुअघि गनेर राख्नुस्।"
    if intent=='stock':
        unit = row["unit"]
        if english:
            return f"{name}: {row['stock']} {unit}."
        if row['stock'] == 0:
            return f"{name} सकियो।"
        unit_ne = {"piece":"वटा","pcs":"वटा","packet":"प्याकेट","pack":"प्याकेट","box":"बट्टा",
                  "kg":"किलो","g":"ग्राम","litre":"लिटर","bottle":"बोतल"}.get(unit.lower(),unit)
        return f"{name} {number(row['stock'])} {unit_ne} बाँकी छ।"
    if intent=='expiry':
        return str(row.get('best_before') or ("No date recorded." if english else "मिति लेखिएको छैन।"))
    rupees, paisa = divmod(row["price_paisa"], 100)
    if english:
        price = f"{rupees}.{paisa:02d}".rstrip("0").rstrip(".")
        return f"{name}, {price} rupees."
    amount = f"{number(rupees)} रुपैयाँ" if rupees or not paisa else ""
    if paisa:
        amount = f"{amount} {number(paisa)} पैसा".strip()
    return f"{name}, {amount} पर्छ।"


def suggestion(row, answer, english=False):
    name = row['name'] if english else row.get('nepali') or row['name']
    question = f"Is this {name}?" if english else f"यो {name} हो?"
    return f"{question} {answer.removeprefix(name + ', ')}"


async def product_response(call, lookup, visual=None, english=False):
    result = {"error":"Lookup unavailable"}
    if lookup and call.name == "lookup_product":
        try:
            args = call.args or {}
            term = str(args.get("term") or '').strip()
            camera = args.get('camera') is True or term.lower() in ('','camera','this','yo','यो')
            rows = await visual() if visual and camera else []
            if not rows and term and term.lower() not in ('camera','यो','this','yo'):
                rows = await asyncio.wait_for(asyncio.to_thread(lookup, term), 5)
            if not rows and visual and not camera:
                rows = await visual()
            result = {"matches":[dict(r,price_npr=r['price_paisa']/100) for r in rows]}
            if len(rows)==1:
                row = rows[0]
                result['answer'] = shop_answer(row,args.get('intent'),english)
                if row.get('possible_match'):
                    result['answer'] = suggestion(row, result['answer'], english)
            elif rows:
                options = " / ".join(r["name"] for r in rows[:3])
                result["answer"] = ("Which one? " if english else "कुन हो? ") + options
            else:
                if camera:
                    result['answer'] = "Can you turn it a little?" if english else "अलि घुमाएर देखाउनुस् न।"
                else:
                    result['answer'] = "Which item did you mean?" if english else "कुन सामान भन्नुभएको हो?"
        except Exception:
            # Never send database details to the model.
            pass
    return types.FunctionResponse(id=call.id, name=call.name, response=result)


def draft_fields(args):
    if not isinstance(args,dict):
        return None
    draft = {}
    for field in ("name","sku","shelf","unit"):
        value = args.get(field)
        if isinstance(value,str) and 0 < len(value.strip()) <= 150:
            draft[field] = value.strip()
    for field in ("stock","price"):
        value = args.get(field)
        if type(value) in (int,float) and 0 <= value <= 90071992547409:
            if field == "price" or int(value) == value:
                draft[field] = value
    return draft or None


def handlers(socket, lookup, drafts, visual, english, report, draft, memory, context):
    allowed = {"lookup_product":lookup, "shop_report":report,
               "save_note":memory, "propose_product":drafts}

    async def execute(fc):
        if memory and fc.name == "save_note":
            try:
                args = fc.args or {}
                note = {k:args.get(k) for k in ("subject","information")}
                await asyncio.to_thread(memory,note)
                result = {"saved":True}
                await socket.send_json({"savedNote":note["subject"]})
            except Exception:
                result = {"saved":False,"error":"Check note length or remove a saved note."}
            return result
        elif report and fc.name == "shop_report":
            try:
                days = (fc.args or {}).get("days",1)
                scope = (fc.args or {}).get('scope','current')
                name = (fc.args or {}).get('name','')
                if type(days) is not int or days not in (1,7,30) or scope not in ("current","named","all"):
                    raise ValueError
                result = await asyncio.wait_for(asyncio.to_thread(report,days,scope,name),10)
            except Exception:
                result = {"error":"Report unavailable. Do not guess."}
            return result
        elif drafts and fc.name == "propose_product":
            if (fc.args or {}).get("cancel") is True:
                draft.clear()
                await socket.send_json({"cancelDraft":True})
                result = {"status":"cancelled"}
            else:
                patch = draft_fields(fc.args) or {}
                draft.update(patch)
                missing = next((key for key in ("name","price","stock") if key not in draft),None)
                result = {"status":"collecting" if missing else "pending_owner_review",
                          "item":dict(draft),"next_field":missing}
                await socket.send_json({"draft":patch})
            return result
        else:
            response = await product_response(fc, lookup, visual, english)
            matches = response.response.get('matches',[])
            if report and len(matches)==1 and not matches[0].get('possible_match'):
                await socket.send_json({'recentName':matches[0]['name']})
            if visual and response.response.get('answer'):
                await socket.send_json({'shopAnswer':response.response['answer'],
                                        'matched':len(matches)==1 and not matches[0].get('possible_match')})
            if len(matches)==1 and not english:
                line = shop_answer(matches[0],(fc.args or {}).get("intent"),spoken=True)
                response.response["answer"] = suggestion(matches[0],line) if matches[0].get("possible_match") else line
            return response.response

    async def invoke(fc):
        start = time.monotonic()
        name = fc.name if fc.name in allowed else "unknown"
        outcome = "failed"
        try:
            if not allowed.get(name):
                outcome = "denied"
                return {"error":"Tool unavailable."}
            result = await execute(fc)
            if "error" not in result:
                outcome = "ok"
            return result
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        finally:
            audit(context, name, outcome, start)

    async def batch(calls):
        # Reuse identical reads only inside this batch. A write is a barrier.
        results = []
        cache = {}
        async with asyncio.TaskGroup() as group:
            for fc in calls:
                if fc.name in ("lookup_product","shop_report"):
                    key = (fc.name,json.dumps(fc.args,sort_keys=True))
                    if key not in cache:
                        if len(cache) >= 4:
                            break
                        cache[key] = group.create_task(invoke(fc))
                    results.append(cache[key])
                else:
                    break
        responses = [types.FunctionResponse(id=fc.id,name=fc.name,response=task.result())
                     for fc,task in zip(calls,results)]
        for fc in calls[len(results):]:
            responses.append(types.FunctionResponse(id=fc.id,name=fc.name,response=await invoke(fc)))
        return responses
    return batch
