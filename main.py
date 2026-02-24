from google import genai
from google.genai import types
from dotenv import load_dotenv
import os
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prompt import EXAM_MODE, RESEARCH_MODE, SHORT_NOTES_MODE, CONCEPT_BREAKDOWN_MODE, INTERVIEW_MODE, PROGRAMMING_MODE
import json
from detection import detect_mode
from file_uplode import extract_text_pdf,extract_text_doc
#++++++++++++++++++++++
#json helper function +
#++++++++++++++++++++++
MEMORY_FILE = "memory.json"

def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r") as f:
                return json.load(f)
        except:
            return {"sessions":{},"cache":{}}
    return {"sessions":{},"cache":{}}

def save_memory(memory_data):
    with open(MEMORY_FILE, "w") as f:
        json.dump(memory_data, f, indent=4)
        f.flush()
        os.fsync(f.fileno())

# Load environment variables
load_dotenv()

# Initialize FastAPI app
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Gemini client
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# -----------------------------
# Request Model
# -----------------------------
class Query(BaseModel):
    question: str
    session_id:str
    mode: str = "exam"  # default mode

# -----------------------------
# Root Route
# -----------------------------
@app.get("/")
def home():
    return {"message": "AI Smart Student Assistant Backend Running"}

@app.get("/history")
def get_history():
    data = load_memory()
    sessions = data.get("sessions", {})
    # Return last 10 sessions or flatten them?
    # User asked for "previous 10 message". Let's return the last 10 messages from the active session or a flattened list.
    # Actually, let's return all sessions so the sidebar can show them, and the frontend can slice.
    return sessions


# -----------------------------
# Chat Route
# -----------------------------
@app.post("/ask")
def chat(query: Query):

    data = load_memory()
    sessions = data.setdefault("sessions", {})
    cache = data.setdefault("cache", {})

    if not query.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    # Ensure session exists and is a list
    if query.session_id not in sessions or not isinstance(sessions[query.session_id], list):
        sessions[query.session_id] = []

    # -----------------------------
    # Auto Mode Detection
    # -----------------------------
    if query.mode == "auto":
        detected_mode = detect_mode(query.question)
    else:
        detected_mode = query.mode

    # -----------------------------
    # Mode Selection
    # -----------------------------
    if detected_mode == "exam":
        system_prompt = EXAM_MODE
    elif detected_mode == "short_notes":
        system_prompt = SHORT_NOTES_MODE
    elif detected_mode == "programming":
        system_prompt = PROGRAMMING_MODE
    elif detected_mode == "concept_breakdown":
        system_prompt = CONCEPT_BREAKDOWN_MODE
    elif detected_mode == "interview":
        system_prompt = INTERVIEW_MODE
    elif detected_mode == "research":
        system_prompt = RESEARCH_MODE
    else:
        system_prompt = EXAM_MODE

    # -----------------------------
    # 🔥 CACHE CHECK (IMPORTANT)
    # -----------------------------
    normalized_question = query.question.strip().lower()
    cache_key = f"{detected_mode}::{normalized_question}"

    if cache_key in cache:
        return {
            "mode_used": detected_mode,
            "answer": cache[cache_key],
            "cached": True
        }

    # -----------------------------
    # Save User Message
    # -----------------------------
    sessions[query.session_id].append({
        "role": "user",
        "content": query.question
    })

    sessions[query.session_id] = sessions[query.session_id][-10:]

    # -----------------------------
    # Build History
    # -----------------------------
    history_text = ""
    for msg in sessions[query.session_id]:
        history_text += f"{msg['role'].upper()}: {msg['content']}\n"

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"""
{system_prompt}

Conversation History:
{history_text}

Current Question:
{query.question}
""",
            config=types.GenerateContentConfig(
                temperature=0.3,
                top_p=0.9,
                max_output_tokens=2048
            )
        )

        answer_text = response.text

        # Save assistant response
        sessions[query.session_id].append({
            "role": "assistant",
            "content": answer_text
        })

        sessions[query.session_id] = sessions[query.session_id][-10:]

        # 🔥 STORE IN CACHE
        cache[cache_key] = answer_text

        # Save everything
        data["sessions"] = sessions
        data["cache"] = cache
        save_memory(data)

        return {
            "mode_used": detected_mode,
            "answer": answer_text,
            "cached": False
        }

    except Exception as e:
        return {"error": str(e)}
    
@app.post("/upload")
def upload_text(file: UploadFile = File(...)):
    if file.filename.endswith(".pdf"):
        extracted_text = extract_text_pdf(file)

    elif file.filename.endswith(".docx"):
        extracted_text = extract_text_doc(file)

    else:
        raise HTTPException(status_code=400, detail="Only PDF and DOCX allowed")

    if not extracted_text.strip():
        raise HTTPException(status_code=400, detail="File contains no readable text")

    # Send extracted text to Gemini
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"""
You are a University Academic Study Assistant.

Analyze the following document content and:

1. Summarize it
2. Extract important exam questions
3. Highlight key concepts
4. Provide short revision notes

Document Content:
{extracted_text[:10000]}
""",
        config=types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=1024
        )
    )

    return {
        "filename": file.filename,
        "analysis": response.text
    }