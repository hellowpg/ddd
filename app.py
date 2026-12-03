from pathlib import Path

from flask import Flask, jsonify, render_template_string

from index_ratio import get_latest_snapshot, get_ratio_history
from page_html import INDEX_HTML

app = Flask(__name__)
ROOT = Path(__file__).resolve().parent


@app.get("/")
def index():
    # 不用 templates/*.html：公司透明加密(TSD)会导致 Python 读到密文触发 UnicodeDecodeError
    return render_template_string(INDEX_HTML)


@app.get("/shibor")
def shibor():
    """SHIBOR 3M 风格切换助手（单文件 HTML）。"""
    path = ROOT / "shibor_style.html"
    return path.read_text(encoding="utf-8")


@app.get("/api/history")
def api_history():
    return jsonify(get_ratio_history(days=90))


@app.get("/api/latest")
def api_latest():
    return jsonify(get_latest_snapshot())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
