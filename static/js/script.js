// =============================
// 🔍 SEARCH FUNCTION
// =============================
async function searchMovie() {
    const movie = document.getElementById("searchBox").value.trim();
    const loader = document.getElementById("loader");

    if (!movie) return;

    loader.classList.remove("hidden");

    try {
        // Log search action
        await fetch('/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ movie: movie, action: 'searched' })
        });

        // Get recommendations based on search
        const res = await fetch('/recommend', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title: movie })
        });

        if (!res.ok) throw new Error("API failed");

        const data = await res.json();

        displaySearchResults(data);

    } catch (err) {
        console.error(err);
        document.getElementById("results").innerHTML = "<p>Error fetching results.</p>";
    }

    loader.classList.add("hidden");
}


// =============================
// 🎯 LOAD HOME (RECOMMENDATIONS)
// =============================
window.onload = function () {
    loadHome();
};

async function loadHome() {
    try {
        const res = await fetch('/home');
        const data = await res.json();

        displayMovies("recommended", data.recommended, false);
        displayMovies("liked", data.liked, true);

    } catch (err) {
        console.error("Home load failed:", err);
    }
}


// =============================
// 🎬 DISPLAY SEARCH RESULTS
// =============================
function displaySearchResults(movies) {
    const container = document.getElementById("results");
    container.innerHTML = "";

    if (!movies || !Array.isArray(movies)) {
        container.innerHTML = "<p>Something went wrong.</p>";
        return;
    }

    if (movies.length === 0) {
        container.innerHTML = "<p>No results found.</p>";
        return;
    }

    movies.forEach(m => {
        const card = createMovieCard(m);
        container.appendChild(card);
    });
}


// =============================
// 🎬 DISPLAY RECOMMENDED SECTION
// =============================
function displayMovies(sectionId, movies, isLikedSection = false) {
    const container = document.getElementById(sectionId);
    container.innerHTML = "";

    movies.forEach(m => {
        const card = createMovieCard(m, isLikedSection);
        container.appendChild(card);
    });
}

// =============================
// 🎴 CREATE MOVIE CARD (REUSABLE)
// =============================
function createMovieCard(m, isLiked = false) {
    const card = document.createElement("div");
    card.classList.add("card");

    const imageSrc = m.poster && m.poster !== "null"
        ? m.poster
        : "https://via.placeholder.com/150?text=No+Image";

    const img = document.createElement("img");
    img.src = imageSrc;

    const title = document.createElement("p");
    title.innerText = m.title;

    const button = document.createElement("button");

    if (isLiked) {
        button.innerText = "❌ Remove";
        button.classList.add("liked");
    } else {
        button.innerText = "❤️ Like";
    }

    button.addEventListener("click", () => {
        toggleLike(m.title, button, isLiked);
    });

    card.appendChild(img);
    card.appendChild(title);
    card.appendChild(button);

    return card;
}

async function toggleLike(movie, btn, isLiked) {
    const actionType = isLiked ? "unliked" : "liked";

    await fetch('/action', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            movie: movie,
            action: actionType
        })
    });

    if (isLiked) {
        btn.innerText = "❤️ Like";
        btn.classList.remove("liked");
    } else {
        btn.innerText = "❌ Remove";
        btn.classList.add("liked");
    }

    // reload state
    loadHome();
}

// =============================
// ❤️ LIKE MOVIE
// =============================
async function likeMovie(movie, btn) {
    console.log("Sending like:", movie);

    try {
        const res = await fetch('/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ movie: movie, action: 'liked' })
        });

        console.log("Response:", res.status);

        btn.classList.add("liked");
        btn.innerText = "Liked ✓";
        btn.disabled = true;

        loadHome();

    } catch (err) {
        console.error("Like failed:", err);
    }
}