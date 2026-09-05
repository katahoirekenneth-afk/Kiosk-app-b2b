"""Server-side gateway. Keep GEMINI_API_KEY, ANTHROPIC_API_KEY and OPENAI_API_KEY here, never in Android."""
import hashlib, json, math, os
from datetime import datetime, timezone
from typing import Literal
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Katahoire Force Systems Gateway", version="0.1.0")

class RunInput(BaseModel):
    mass_kg: float = Field(20, ge=0); height_m: float = Field(5, ge=0)
    pressure_pa: float = Field(600000, ge=0); volume_m3: float = Field(.02, ge=0)
    rpm: float = Field(1500, ge=0); inertia_kg_m2: float = Field(.08, ge=0)
    voltage_v: float = Field(230, ge=0); current_a: float = Field(10, ge=0); duration_s: float = Field(60, ge=0)
    efficiency: float = Field(.75, ge=0, le=1)

class AssistRequest(BaseModel):
    provider: Literal["gemini", "claude", "gpt"]
    question: str = Field(min_length=3, max_length=4000)
    project_snapshot: dict

SYSTEM = """You are an engineering design assistant. Separate USER FRAMEWORK, STANDARD, ASSISTANT-DERIVED PROPOSAL, HYPOTHESIS, OBSERVED, and FAILED/REJECTED. Never claim validation, certification, free energy, or safe fabrication. Show assumptions and ask for qualified review for pressure, mains/high voltage, thermal, or rotating hardware. Do not reveal hidden reasoning; give concise calculations, evidence, and checks."""

@app.get("/health")
def health(): return {"status":"ok","time":datetime.now(timezone.utc).isoformat()}

@app.post("/simulate")
def simulate(i: RunInput):
    gravity=i.mass_kg*9.80665*i.height_m; pressure=i.pressure_pa*i.volume_m3
    omega=i.rpm*2*math.pi/60; rotation=.5*i.inertia_kg_m2*omega**2
    electrical=i.voltage_v*i.current_a*i.duration_s; total=gravity+pressure+rotation+electrical
    payload={"gravity_j":gravity,"pressure_bound_j":pressure,"rotation_j":rotation,"electrical_j":electrical,"useful_output_j":total*i.efficiency,"losses_j":total*(1-i.efficiency),"provenance":{"equations":"STANDARD","efficiency":"HYPOTHESIS"}}
    payload["run_hash"]=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    return payload

@app.post("/assist")
async def assist(r: AssistRequest):
    # Provider calls stay server-side. Responses are intentionally plain text and auditable.
    if r.provider == "gemini":
        key=os.getenv("GEMINI_API_KEY"); model=os.getenv("GEMINI_MODEL","gemini-2.0-flash")
        if not key: raise HTTPException(503,"GEMINI_API_KEY is not configured")
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        body={"systemInstruction":{"parts":[{"text":SYSTEM}]},"contents":[{"role":"user","parts":[{"text":json.dumps({"question":r.question,"snapshot":r.project_snapshot})}]}]}
        async with httpx.AsyncClient(timeout=60) as c: response=await c.post(url,json=body)
        response.raise_for_status(); data=response.json(); text=data["candidates"][0]["content"]["parts"][0]["text"]
    elif r.provider == "claude":
        key=os.getenv("ANTHROPIC_API_KEY"); model=os.getenv("ANTHROPIC_MODEL","claude-3-5-sonnet-latest")
        if not key: raise HTTPException(503,"ANTHROPIC_API_KEY is not configured")
        headers={"x-api-key":key,"anthropic-version":"2023-06-01"}; body={"model":model,"max_tokens":1800,"system":SYSTEM,"messages":[{"role":"user","content":json.dumps({"question":r.question,"snapshot":r.project_snapshot})}]}
        async with httpx.AsyncClient(timeout=60) as c: response=await c.post("https://api.anthropic.com/v1/messages",headers=headers,json=body)
        response.raise_for_status(); text=response.json()["content"][0]["text"]
    else:
        key=os.getenv("OPENAI_API_KEY"); model=os.getenv("OPENAI_MODEL","gpt-5-mini")
        if not key: raise HTTPException(503,"OPENAI_API_KEY is not configured")
        headers={"Authorization":f"Bearer {key}"}; body={"model":model,"instructions":SYSTEM,"input":json.dumps({"question":r.question,"snapshot":r.project_snapshot})}
        async with httpx.AsyncClient(timeout=60) as c: response=await c.post("https://api.openai.com/v1/responses",headers=headers,json=body)
        response.raise_for_status(); data=response.json(); text=next(part["text"] for item in data.get("output",[]) for part in item.get("content",[]) if part.get("type")=="output_text")
    return {"provider":r.provider,"answer":text,"provenance":"ASSISTANT-DERIVED PROPOSAL"}

