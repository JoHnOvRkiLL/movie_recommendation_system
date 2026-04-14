from flask import Flask, request, jsonify, render_template
import os
import pickle
import sqlite3
import requests
import datetime
from dotenv import load_dotenv

load_dotenv()

movies = pickle.load(open('model/movie_list.pkl','rb'))
similarity = pickle.load(open('model/similarity.pkl','rb'))

API_KEY = os.getenv("TMDB_API_KEY")
if not API_KEY:
    raise ValueError("TMDB_API_KEY not set in environment variables")

def fetch_poster(movie_id):
    url = f"https://api.themoviedb.org/3/movie/{movie_id}?api_key={API_KEY}"
    data = requests.get(url).json()
    return "https://image.tmdb.org/t/p/w500" + data['poster_path']

app = Flask(__name__)

def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS user_actions
                 (movie TEXT, action TEXT, timestamp TEXT)''')
    conn.commit()
    conn.close()

init_db()

def recommend(movie):
    idx = movies[movies['title'] == movie].index[0]
    distances = similarity[idx]
    movie_list = sorted(list(enumerate(distances)), reverse=True, key=lambda x: x[1])[1:6]

    results = []
    for i in movie_list:
        movie_id = movies.iloc[i[0]].movie_id
        results.append({
            "title": movies.iloc[i[0]].title,
            "poster": fetch_poster(movie_id),
            "id": movie_id
        })
    return results

def get_suggestions():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()

    c.execute("SELECT movie FROM user_actions WHERE action='liked' ORDER BY timestamp DESC LIMIT 3")
    liked_movies = [row[0] for row in c.fetchall()]

    conn.close()

    recommendations = []
    for movie in liked_movies:
        try:
            recommendations.extend(recommend(movie))
        except:
            continue

    # Remove duplicates
    unique = {r['title']: r for r in recommendations}.values()
    return list(unique)[:10]

@app.route('/recommend', methods=['POST'])
def recommend_api():
    data = request.json
    movie = data['title']
    return jsonify(recommend(movie))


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

    c.execute("SELECT movie FROM user_actions WHERE action='liked' ORDER BY timestamp DESC LIMIT 5")
    liked = [row[0] for row in c.fetchall()]

    conn.close()

    return jsonify({
        "searched": searched,
        "liked": liked,
        "recommended": get_suggestions()
    })

@app.route('/')
def index():
    return render_template('index.html')