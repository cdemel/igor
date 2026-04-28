import subprocess
import time
import requests
import sys
import os

def main():
    print("Starting query server...")
    # Start the server using the current python executable (useful if running in a venv)
    server = subprocess.Popen([sys.executable, "../app.py"], cwd=os.path.dirname(__file__))
    
    print("Waiting 2 seconds for server to initialize...")
    time.sleep(2)
    
    queries = [
        "how babby is formed",
        "what is the tallest mountain in the world?",
        "who directed the movie inception?"
    ]
    
    try:
        for q in queries:
            print(f"\n---------------------------------------")
            print(f"Sending Query: '{q}'")
            try:
                response = requests.post("http://localhost:5000/search", json={"query": q}, timeout=10)
                print(f"Status Code: {response.status_code}")
                # The response is JSON: {"result": "..."}
                res_json = response.json()
                print(f"Server Result:\n{res_json.get('result', 'No result field found')}")
            except Exception as e:
                print(f"Request failed: {e}")
                
    finally:
        print("\n---------------------------------------")
        print("Stopping query server...")
        server.terminate()
        server.wait()
        print("Done.")

if __name__ == "__main__":
    main()
