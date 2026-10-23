from flask import Flask, render_template, request, jsonify, send_from_directory
from chatbot import brain
import os

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/debug', methods=['POST'])
def debug():
    data = request.get_json() or {}
    code = data.get('code', '').strip()
    filename = data.get('filename', 'main.py')
    
    if not code:
        return jsonify({'error': 'No code provided'}), 400
    
    result = brain.analyze_code(code, filename)
    return jsonify(result)

@app.route('/robots.txt')
def robots_txt():
    return send_from_directory(app.root_path, 'robots.txt')

@app.route('/sitemap.xml')
def sitemap_xml():
    return send_from_directory(app.root_path, 'sitemap.xml')

if __name__ == '__main__':
    app.run(debug=True)