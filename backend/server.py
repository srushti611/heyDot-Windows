from fastapi import FastAPI, UploadFile, File, HTTPException
import os
import shutil
import base64
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="heyDot Cloud Engine")

# Read API token safely from environment variables
API_KEY = os.environ.get("GROQ_API_KEY")
if not API_KEY:
    raise RuntimeError("CRITICAL ERROR: GROQ_API_KEY environment variable is not set.")

client = Groq(api_key=API_KEY)

def encode_image_to_base64(image_path):
    """Encodes a local disk file to a base64 string for Groq payload"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

@app.get("/")
def home():
    return {"status": "online", "message": "heyDot Cloud Engine is running successfully"}

@app.post("/analyze")
async def analyze_context(
    screenshot: UploadFile = File(...),
    audio: UploadFile = File(...)
):
    temp_image = f"temp_{screenshot.filename}"
    temp_audio = f"temp_{audio.filename}"

    try:
        # 1. Stream files from client request payload down to temporary cache blocks
        with open(temp_image, "wb") as buffer:
            shutil.copyfileobj(screenshot.file, buffer)
            
        with open(temp_audio, "wb") as buffer:
            shutil.copyfileobj(audio.file, buffer)

        # 2. Transcribe incoming microphone audio using Groq Whisper Large
        with open(temp_audio, "rb") as file:
            transcription = client.audio.transcriptions.create(
                file=(temp_audio, file.read()),
                model="whisper-large-v3",
                response_format="text"
            )
        
        command_text = transcription.strip()
        if not command_text:
            raise HTTPException(status_code=400, detail="Could not capture clear speech command.")

        # 3. Convert screenshot to base64 format for the vision model node payload
        base64_image = encode_image_to_base64(temp_image)

        # 4. Infer Vision and Speech together through Groq Multimodal Node
        chat_completion = client.chat.completions.create(
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"Context: This is a screenshot layout of my computer desktop screen. Please answer my specific verbal command regarding this view: {command_text}"},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            model="llama-3.2-11b-vision-preview" # Fast cloud multimodal model node
        )

        ai_response = chat_completion.choices[0].message.content

        return {
            "success": True,
            "transcription": command_text,
            "response": ai_response
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Clear storage blocks immediately
        if os.path.exists(temp_image):
            os.remove(temp_image)
        if os.path.exists(temp_audio):
            os.remove(temp_audio)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)