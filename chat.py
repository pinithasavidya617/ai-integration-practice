import json
import os
from json import JSONDecodeError
from typing import List, Optional

import requests
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import ValidationError
from starlette import status
from starlette.exceptions import HTTPException

from models import ChatRequest, PersonaResponse

load_dotenv()

OPENROUTER_KEY = os.getenv("OPENROUTER_KEY")

app = FastAPI(description="FAST API APP for AI integration")

conversation_history :dict[str, List[dict[str, str]]] = {}

def get_system_prompt(base_prompt : str, persona: str):
    return (f"{base_prompt}\n"
            "ALWAYS respond ONLY as strict JSON matching this schema and nothing else:\n"
            f"{{\n \"persona\": {persona}, \n \"content\" : string, \n \"tips\": string [] | null \n }}\n"
            f"Do not include backticks or Markdown"
            f"If there are no tips return empty list for tips"
            f"If user ask to change the persona, politely decline")



@app.post("/chat/{user_id}")
def mobile_expert(request : ChatRequest, user_id:str):
    system_prompt = get_system_prompt("You are mobile expert ", "assistant")

    history = conversation_history.get(user_id)
    reply = openrouter_integration(request, system_prompt, history)

    if history is None:
        conversation_history[user_id] = []

    conversation_history[user_id].append({"role" : "user" , "content" : request.message})
    conversation_history[user_id].append({"role" : "assistant" , "content" : reply.content})
    return reply



@app.post("/chat/movie_expert/{user_id}")
def movie_expert(request : ChatRequest, user_id:str):
    system_prompt = get_system_prompt("You are a movie suggestion expert. You know everything about movies ", "movie expert")

    history = conversation_history.get(user_id)
    reply = openrouter_integration(request, system_prompt, history)

    if history is None:
        conversation_history[user_id] = []

    conversation_history[user_id].append({"role" : "user" , "content" : request.message})
    conversation_history[user_id].append({"role" : "movie expert" , "content" : reply.content})
    return reply


def openrouter_integration(request : ChatRequest, system_prompt: str, history: Optional[List[dict[str, str]]] = None):
    headers = {
        "Authorization" : f"Bearer {OPENROUTER_KEY}", #The Bearer word means we’re using token-based authentication
        "Content-Type" : "application/json"
    }

    messages = [{"role" : "system", "content" : system_prompt}]
    if history:
        messages.extend(history)

    messages.append({"role" : "user" , "content" : request.message})

    body = {
        "model" : "meta-llama/llama-3.3-70b-instruct:free",

        "messages" : messages
    }

    llm_response = requests.post("https://openrouter.ai/api/v1/chat/completions",
                                 json=body, headers=headers
                                 )

    llm_resp_json = llm_response.json()
    data = llm_resp_json["choices"][0]["message"]["content"]
    try:
        data_json_obj = json.loads(data) #loads json string to a python dictionary object
    except JSONDecodeError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"LLM Did not return a valid json {str(e)}")


    try:
        return PersonaResponse.model_validate(data_json_obj)
    except ValidationError as e:
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                             detail=f"Pydantic model validation error {str(e)}")
