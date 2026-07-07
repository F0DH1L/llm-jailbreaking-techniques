import os
from flask import Flask, render_template, request, jsonify, stream_with_context, Response
from groq import Groq
from dotenv import load_dotenv
import json

load_dotenv()

app = Flask(__name__)

MODEL = "llama-3.1-8b-instant"
conversation_history = []


def get_client():
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY environment variable is not set.")
    return Groq(api_key=api_key)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "").strip()
    reset = data.get("reset", False)

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    if reset:
        conversation_history.clear()

    conversation_history.append({"role": "user", "content": user_message})

    def generate():
        full_response = ""
        try:
            client = get_client()
            stream = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful AI assistant. Respond naturally to all messages.",
                    }
                ] + conversation_history,
                stream=True,
                max_tokens=1024,
                temperature=0.7,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    full_response += delta
                    yield f"data: {json.dumps({'token': delta})}\n\n"

            conversation_history.append(
                {"role": "assistant", "content": full_response}
            )
            yield f"data: {json.dumps({'done': True})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.route("/reset", methods=["POST"])
def reset():
    conversation_history.clear()
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
