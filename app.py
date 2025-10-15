import os
import google.generativai as genai
import requests
from bs4 import BeautifulSoup
# --- ✨ NEW: render_template and send_from_directory import pannunga ---
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
import PyPDF2
from io import BytesIO

# Load environment variables
load_dotenv()

# --- App and API Configuration ---
# --- ✨ NEW: 'static_folder' add pannunga ---
app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

try:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Gemini API key not found in .env file.")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-pro')
except Exception as e:
    print(f"Error initializing Gemini API: {e}")
    model = None

# --- ✨ NEW: Main page-ku 'index.html' file-a serve panra route ---
@app.route('/')
def serve_index():
    """Serves the index.html file for the root URL."""
    # Assumes index.html is in the same directory as app.py
    return send_from_directory('.', 'index.html')

# --- Helper Functions (No Changes) ---
def get_text_from_url(url):
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        for script in soup(["script", "style"]):
            script.extract()
        text = soup.get_text()
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        return '\n'.join(chunk for chunk in chunks if chunk)
    except requests.RequestException as e:
        print(f"Error fetching URL {url}: {e}")
        return None

def get_text_from_pdf(file_stream):
    try:
        pdf_reader = PyPDF2.PdfReader(file_stream)
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception as e:
        print(f"Error reading PDF file: {e}")
        return None

# --- Main API Endpoint (No Changes) ---
@app.route('/summarize', methods=['POST'])
def summarize():
    if not model:
        return jsonify({"error": "Gemini API is not configured."}), 500

    text_to_summarize = ""
    
    if 'file' in request.files:
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected."}), 400
        if file and file.filename.endswith('.pdf'):
            text_to_summarize = get_text_from_pdf(BytesIO(file.read()))
            if not text_to_summarize:
                return jsonify({"error": "Could not extract text from PDF."}), 500
            length = request.form.get('length', 'medium')
            output_format = request.form.get('format', 'paragraph')
        else:
            return jsonify({"error": "Invalid file type. Please upload a PDF."}), 400
    else:
        data = request.json
        input_type = data.get('type')
        content = data.get('content')
        length = data.get('length', 'medium')
        output_format = data.get('format', 'paragraph')

        if not content:
            return jsonify({"error": "No content provided."}), 400

        if input_type == 'url':
            text_to_summarize = get_text_from_url(content)
            if not text_to_summarize:
                return jsonify({"error": f"Failed to get content from URL: {content}"}), 400
        else:
            text_to_summarize = content
    
    prompt = f"""
    Analyze the following text and provide a concise summary.
    Instructions:
    1. Summary Length: **{length}**.
    2. Output Format: **{output_format}**.
    3. For bullet points, start each point with '*' or '-'.
    Text to summarize:
    ---
    {text_to_summarize}
    ---
    """

    try:
        response = model.generate_content(prompt)
        return jsonify({"summary": response.text})
    except Exception as e:
        print(f"Error generating summary: {e}")
        return jsonify({"error": "Failed to generate summary from AI."}), 500

# --- Running the App (No Changes) ---
if __name__ == '__main__':
    app.run(debug=True)
