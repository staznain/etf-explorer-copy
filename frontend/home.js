/*
 * Homepage natural-language search behavior.
 * The browser sends the user's sentence to Flask, then redirects to the returned
 * ETF detail page. The backend performs rule-based intent mapping and scoring.
 */

const API_URL = "http://127.0.0.1:5000";

// Cache the few homepage elements used by the search interaction.
const form = document.getElementById("aiSearchForm");
const input = document.getElementById("aiSearchInput");
const button = document.getElementById("aiSearchButton");
const status = document.getElementById("aiSearchStatus");
// Submit a plain-English investment prompt to the Flask ranking endpoint and open the best ETF match.


async function runAISearch(event) {
    event.preventDefault();

    const prompt = input.value.trim();

    if (!prompt) {
        return;
    }

    button.disabled = true;
    form.classList.add("searching");
    status.textContent = "Finding the closest ETF match...";

    try {
        const response = await fetch(
            `${API_URL}/ai-search`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    prompt
                })
            }
        );

        if (!response.ok) {
            throw new Error("AI search request failed");
        }

        const result = await response.json();

        if (!result.symbol) {
            throw new Error("No ETF match returned");
        }

        status.textContent =
            `Best match: ${result.symbol}. Opening fund details...`;

        window.location.href =
            `detail.html?symbol=${encodeURIComponent(result.symbol)}`;

    } catch (error) {
        console.error(error);

        status.textContent =
            "Unable to find a match. Make sure the Flask API is running.";

        button.disabled = false;
        form.classList.remove("searching");
    }
}


form.addEventListener("submit", runAISearch);
