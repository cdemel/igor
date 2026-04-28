import os
import requests
from flask import Flask, request, jsonify
from huggingface_hub import hf_hub_download
from llama_cpp import Llama

app = Flask(__name__)

# Global flag: when True, the caller should speak the response via TTS
speak = os.getenv("GEMMA_SPEAK", "true").lower() in ("true", "1", "yes")

# NOTE: This is a gated model. You must be logged in with 'huggingface-cli login'
# and have accepted the Gemma license at https://huggingface.co/google/gemma-2b-it-GGUF
MODEL_REPO = os.getenv("MODEL_REPO", "google/gemma-2b-it-GGUF")
MODEL_FILE = os.getenv("MODEL_FILE", "gemma-2b-it.gguf")
HF_TOKEN = os.getenv("HF_TOKEN")

print(f"Downloading/Loading model {MODEL_REPO}/{MODEL_FILE}...")
llm = None
try:
    model_path = hf_hub_download(repo_id=MODEL_REPO, filename=MODEL_FILE, token=HF_TOKEN)
    llm = Llama(model_path=model_path, n_ctx=2048, verbose=False)
    print("Model loaded successfully.")
except Exception as e:
    print(f"Error loading model: {e}.")
    if "401" in str(e) or "403" in str(e):
        print("This is likely an authentication error. Please ensure your HF_TOKEN is valid and you have accepted the model's license terms on Hugging Face.")

QUERY_SERVER_URL = os.getenv("QUERY_SERVER_URL", "http://query_server:5000/search")

@app.route('/ask', methods=['POST'])
def ask():
    data = request.get_json()
    prompt = data.get('prompt', '')

    if not llm:
        return jsonify({"error": "Model not loaded properly"}), 500

    if not prompt:
        return jsonify({"error": "No prompt provided"}), 400

    search_results = ""
    # Naive tool-trigger logic
    if "search" in prompt.lower() or "look up" in prompt.lower() or "who is" in prompt.lower() or "what is" in prompt.lower():
        try:
            r = requests.get(QUERY_SERVER_URL, params={"query": prompt}, timeout=5)
            if r.status_code == 200:
                search_results = r.json().get('result', '')
        except Exception as e:
            print(f"Error calling query server: {e}")

    if search_results:
        enhanced_prompt = f"<bos><start_of_turn>user\nHere is some context from a web search:\n{search_results}\n\nPlease answer the question based on this context. Question: {prompt}<end_of_turn>\n<start_of_turn>model\n"
    else:
        enhanced_prompt = f"<bos><start_of_turn>user\n{prompt}<end_of_turn>\n<start_of_turn>model\n"

    output = llm(
        enhanced_prompt,
        max_tokens=256,
        stop=["<end_of_turn>"],
        echo=False
    )
    
    answer = output['choices'][0]['text']

    return jsonify({"response": answer.strip(), "speak": speak})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=14159)
