from flask import Flask, request, jsonify, render_template
import os
import pickle
import sqlite3
import requests
import datetime
from dotenv import load_dotenv
from rapidfuzz import process

load_dotenv()

movies = pickle.load(open('model/movie_list.pkl','rb'))
similarity = pickle.load(open('model/similarity.pkl','rb'))

API_KEY = os.getenv("TMDB_API_KEY")
if not API_KEY:
    raise ValueError("TMDB_API_KEY not set in environment variables")

def fetch_poster(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}?api_key={API_KEY}"
    data = requests.get(url).json()

    if data.get('poster_path'):
        return "https://image.tmdb.org/t/p/w500" + data['poster_path']
    return ""

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS user_actions
                 (movie TEXT, action TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_db()

def normalize(text):
    return text.lower().replace(":", "").replace("-", "").strip()

movies['search_title'] = movies['title'].apply(normalize)

def recommend(movie):
    movie = normalize(movie.strip())

    # Prefer precomputed normalized title columns from the model; fallback to runtime normalization.
    title_col = 'clean_title' if 'clean_title' in movies.columns else 'search_title'

    if title_col in movies.columns:
        all_titles = movies[title_col].tolist()
    else:
        all_titles = movies['title'].apply(normalize).tolist()

    match = process.extractOne(movie, all_titles)

    if not match or match[1] < 40:
        return []

    best_match = match[0]

    # Get index of matched movie
    if title_col in movies.columns:
        matches = movies[movies[title_col] == best_match]
    else:
        matches = movies[movies['title'].apply(normalize) == best_match]
    if matches.empty:
        return []
    idx = matches.index[0]

    # Get similarity scores
    distances = similarity[idx]

    movie_list = sorted(
        list(enumerate(distances)),
        reverse=True,
        key=lambda x: x[1]
    )[1:6]

    results = []

    for i in movie_list:
        movie_id = movies.iloc[i[0]].movie_id

        try:
            poster = fetch_poster(movie_id)
        except:
            poster = ""

        results.append({
            "title": movies.iloc[i[0]].title,
            "poster": poster,
            "id": int(movie_id)
        })

    return results

def get_suggestions():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    # 🔥 Fetch latest liked movies
    c.execute("""
        SELECT movie FROM user_actions 
        WHERE action='liked' 
        ORDER BY timestamp DESC 
        LIMIT 3
    """)
    liked_movies = [row[0] for row in c.fetchall()]

    # 🔥 Fetch latest searched movies
    c.execute("""
        SELECT movie FROM user_actions 
        WHERE action='searched' 
        ORDER BY timestamp DESC 
        LIMIT 3
    """)
    searched_movies = [row[0] for row in c.fetchall()]

    conn.close()

    scored = {}

    # ============================
    # ❤️ Strong weight: LIKED
    # ============================
    for movie in liked_movies:
        try:
            recs = recommend(movie)
            for r in recs:
                title = r['title']
                if title not in scored:
                    scored[title] = {"data": r, "score": 0}
                scored[title]["score"] += 3  # strong weight
        except:
            continue

    # ============================
    # 🔍 Medium weight: SEARCHED
    # ============================
    for movie in searched_movies:
        try:
            recs = recommend(movie)
            for r in recs[:3]:  # limit influence
                title = r['title']
                if title not in scored:
                    scored[title] = {"data": r, "score": 0}
                scored[title]["score"] += 1  # weaker weight
        except:
            continue

    # ============================
    # 🧹 Remove already liked movies
    # ============================
    for movie in liked_movies:
        if movie in scored:
            del scored[movie]

    # ============================
    # 🔢 Sort by score
    # ============================
    sorted_movies = sorted(
        scored.values(),
        key=lambda x: x["score"],
        reverse=True
    )

    # ============================
    # 🎬 Return top 10
    # ============================
    return [item["data"] for item in sorted_movies[:10]]

def search_movies(query):
    query = normalize(query)

    results = movies[movies['search_title'].str.contains(query, na=False)]

    if len(results) < 5:
        from rapidfuzz import process

        choices = movies['search_title'].tolist()
        matches = process.extract(query, choices, limit=10)

        matched_titles = [m[0] for m in matches if m[1] > 50]

        results = movies[movies['search_title'].isin(matched_titles)]

    results = results.drop_duplicates(subset='title').head(10)

    output = []

    for _, row in results.iterrows():
        movie_id = int(row.movie_id)

        try:
            poster = fetch_poster(movie_id)
        except:
            poster = ""

        output.append({
            "title": row.title,
            "poster": poster,
            "id": movie_id
        })

    return output

def get_liked_movies():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("""
        SELECT movie, action FROM user_actions
        ORDER BY timestamp DESC
    """)

    rows = c.fetchall()
    conn.close()

    latest_state = {}

    for movie, action in rows:
        if movie not in latest_state:
            latest_state[movie] = action

    liked_movies = [m for m, a in latest_state.items() if a == 'liked']

    results = []

    for title in liked_movies[:5]:
        match = movies[movies['title'] == title]

        if not match.empty:
            row = match.iloc[0]
            movie_id = int(row.movie_id)

            try:
                poster = fetch_poster(movie_id)
            except:
                poster = ""

            results.append({
                "title": row.title,
                "poster": poster,
                "id": movie_id
            })

    return results

@app.route('/recommend', methods=['POST'])
def recommend_api():
    try:
        data = request.json
        movie = data.get('title', '')

        search_results = search_movies(movie)

        # 🔥 also get similarity-based recommendations
        similar_results = recommend(movie)

        # combine both
        combined = search_results + similar_results

        # remove duplicates
        unique = {}
        for r in combined:
            if r['title'] not in unique:
                unique[r['title']] = r

        return jsonify(list(unique.values())[:10])

    except Exception as e:
        print("ERROR:", e)
        return jsonify([])

@app.route('/action', methods=['POST'])
def action():
    data = request.json

    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("INSERT INTO user_actions VALUES (?,?,?)",
              (data['movie'], data['action'], str(datetime.datetime.now())))

    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})

@app.route('/home')
def home():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("SELECT movie FROM user_actions WHERE action='searched' ORDER BY timestamp DESC LIMIT 5")
    searched = [row[0] for row in c.fetchall()]

    conn.close()

    return jsonify({
        "searched": searched,
        "liked": get_liked_movies(), 
        "recommended": get_suggestions()
    })

@app.route('/')
def index():
    return render_template('index.html')

if __name__ == "__main__":
    app.run(debug=True)