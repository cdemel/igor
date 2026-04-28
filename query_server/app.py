import time
from flask import Flask, request, jsonify

app = Flask(__name__)

RETRY_DELAY = 1  # seconds to wait before retrying a failed search

def perform_search(query: str) -> str:
    from ddgs import DDGS

    for attempt in range(2):
        try:
            results = []
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=3):
                    if 'body' in r:
                        results.append(r['body'])

            if results:
                return "\n".join(results)

            return "No clear results found."
        except Exception as e:
            if attempt == 0:
                print(f"Search attempt failed ({e}), retrying in {RETRY_DELAY}s...")
                time.sleep(RETRY_DELAY)
            else:
                return f"Error performing search: {str(e)}"

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        data = request.get_json()
        query = data.get('query', '')
    else:
        query = request.args.get('query', '')

    if not query:
        return jsonify({"error": "No query provided"}), 400

    result_text = perform_search(query)
    return jsonify({"result": result_text})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
