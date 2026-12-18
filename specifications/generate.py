"""Generate draft wire schema from the reference operation registry."""
from pathlib import Path
import json
from upaps.engine import FIELDS, HUMAN_ONLY

def generate():
    text = {"type": "string", "minLength": 1, "maxLength": 256}
    uint = {"type": "integer", "minimum": 0, "maximum": 10**12}
    currency = {"type": "string", "pattern": "^[A-Z]{3}$"}
    flags = {"verified", "accept"}
    ints = {"amount_minor", "budget_minor", "expires_at", "renewal_at", "rating", "baseline", "candidate"}
    def schema(field):
        if field in flags: return {"type": "boolean"}
        if field == "rating": return {"type":"integer","minimum":1,"maximum":5}
        if field in {"baseline","candidate"}: return {"type":"integer","minimum":0,"maximum":100}
        if field in ints: return uint
        if field == "currency": return currency
        if field == "action": return {"enum":["purchase","read","book","cancel"]}
        if field == "steps": return {"type":"array","minItems":1,"maxItems":50,"items":text}
        if field == "offers":
            return {"type":"array","maxItems":100,"items":{"type":"object","required":["service","amount_minor","currency"],
                    "additionalProperties":False,"properties":{"service":text,"amount_minor":{"type":"integer","minimum":1,"maximum":10**12},"currency":currency}}}
        if field in {"value","description","comment"}:
            return {"type":"string","minLength":1,"maxLength":4096}
        return text
    branches = []
    for op, fields in FIELDS.items():
        properties = {f: schema(f) for f in fields}
        if op == "transaction.propose":
            properties["amount_minor"] = {"type":"integer","minimum":1,"maximum":10**12}
        branches.append({"properties": {"operation": {"const":op},
            "payload":{"type":"object","required":list(fields),"additionalProperties":False,
                       "properties":properties}},
            "description": "Operator-only" if op in HUMAN_ONLY else "Local agent or operator"})
    root = {"$schema":"https://json-schema.org/draft/2020-12/schema","title":"UPAPS 0.1 request",
            "type":"object","required":["version","id","operation","payload"],"additionalProperties":False,
            "properties":{"version":{"const":"0.1"},"id":text,"operation":{"type":"string"},"payload":{"type":"object"}},
            "oneOf":branches}
    return root

if __name__ == "__main__":
    Path(__file__).with_name("request.schema.json").write_text(json.dumps(generate(),indent=2)+"\n")
