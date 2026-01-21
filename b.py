import os
import pandas as pd
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)


class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False
        self.description = ""

class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word, description):
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
        node.is_end = True
        node.description = description

    def autocomplete(self, prefix):
        node = self.root
        for char in prefix:
            if char not in node.children:
                return []
            node = node.children[char]
        results = []
        self._dfs(node, prefix, results)
        return results

    def _dfs(self, node, path, results):
        if node.is_end:
            results.append({"word": path, "meaning": node.description, "type": "자동완성"})
        for char, child_node in node.children.items():
            self._dfs(child_node, path + char, results)

    def fuzzy_search(self, word, max_cost=2):
        current_row = range(len(word) + 1)
        results = []
        for char, child_node in self.root.children.items():
            self._search_recursive(child_node, char, word, current_row, results, max_cost, char)
        return results

    def _search_recursive(self, node, char, word, last_row, results, max_cost, path):
        columns = len(word) + 1
        current_row = [last_row[0] + 1]
        for column in range(1, columns):
            insert_cost = current_row[column - 1] + 1
            delete_cost = last_row[column] + 1
            replace_cost = last_row[column - 1] + (0 if word[column - 1] == char else 1)
            current_row.append(min(insert_cost, delete_cost, replace_cost))

        if current_row[-1] <= max_cost and node.is_end:
            results.append({"word": path, "meaning": node.description, "dist": current_row[-1], "type": "유사검색"})

        if min(current_row) <= max_cost:
            for next_char, next_node in node.children.items():
                self._search_recursive(next_node, next_char, word, current_row, results, max_cost, path + next_char)

# --- [데이터 로드] ---
trie = Trie()
CSV_PATH = 'idioms.csv' # 파일이 같은 폴더에 있어야 함

if os.path.exists(CSV_PATH):
    try:
        df = pd.read_csv(CSV_PATH, encoding='utf-8-sig')
        for _, row in df.iterrows():
            trie.insert(str(row['Description']).strip(), str(row['Meaning']).strip())
        print(f"✅ 데이터 로드 성공: {len(df)}개 항목")
    except Exception as e:
        print(f"❌ 데이터 로드 에러: {e}")
else:
    print(f"❌ 에러: {CSV_PATH} 파일을 찾을 수 없습니다.")

# --- [웹 라우팅] ---
@app.route('/')
def index():
    # 404 방지를 위해 HTML을 직접 리턴
    return render_template_string(HTML_TEMPLATE)

@app.route('/search')
def search():
    query = request.args.get('q', '').strip()
    if not query: return jsonify([])
    
    print(f"\n[Request] 검색어: '{query}'")
    
    # 1. 자동완성
    res = trie.autocomplete(query)
    # 2. 퍼지서치 (결과가 부족할 때만 실행하거나 항상 실행하도록 설정 가능)
    fuzzy_res = trie.fuzzy_search(query, max_cost=2)
    
    # 병합 (중복 제거)
    combined = {item['word']: item for item in res}
    for item in fuzzy_res:
        if item['word'] not in combined:
            combined[item['word']] = item
            
    # 거리순/타입순 정렬
    final_results = sorted(combined.values(), key=lambda x: x.get('dist', 0))
    print(f"[Response] 검색 결과 {len(final_results)}건 반환")
    return jsonify(final_results[:10])

# --- [프론트엔드] ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>속담 검색 시스템</title>
    <style>
        body { font-family: sans-serif; max-width: 600px; margin: 50px auto; line-height: 1.6; }
        input { width: 100%; padding: 12px; font-size: 16px; border: 2px solid #ddd; border-radius: 4px; }
        .item { padding: 10px; border-bottom: 1px solid #eee; }
        .type { font-size: 12px; color: #ff4757; font-weight: bold; }
        .meaning { font-size: 13px; color: #666; display: block; }
    </style>
</head>
<body>
    <h2>🔍 속담/관용구 검색 (Trie + Fuzzy)</h2>
    <input type="text" id="q" placeholder="오타를 내보세요 (예: 가가 뒤 자)" onkeyup="doSearch()">
    <div id="out"></div>

    <script>
        async function doSearch() {
            const val = document.getElementById('q').value;
            if(!val) { document.getElementById('out').innerHTML = ''; return; }
            
            const r = await fetch('/search?q=' + encodeURIComponent(val));
            const data = await r.json();
            
            document.getElementById('out').innerHTML = data.map(i => `
                <div class="item">
                    <span class="type">[${i.type}]</span> <strong>${i.word}</strong>
                    <span class="meaning">${i.meaning}</span>
                </div>
            `).join('');
        }
    </script>
</body>
</html>
"""

if __name__ == '__main__':
    # 5000번 포트에서 실행
    app.run(host='127.0.0.1', port=5000, debug=True)