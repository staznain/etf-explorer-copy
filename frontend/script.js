/*
 * Structured ETF Search page.
 * This file converts beginner-friendly form selections into query parameters,
 * calls Flask's /explore endpoint, and renders matching ETF cards and explanations.
 */

const API_URL = "http://127.0.0.1:5000";

const grid = document.getElementById("etfGrid");
const resultCount = document.getElementById("resultCount");
const activeFilters = document.getElementById("activeFilters");

// A Set prevents duplicate sector filters while supporting multi-select behavior.
const selectedSectors = new Set();
// Format decimal ratios such as 0.25 as user-facing percentages.


function percent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return (value * 100).toFixed(2) + "%";
}
// Format a numeric latest price while leaving unavailable values blank.


function formatPrice(value) {
    if (value === null || value === undefined) {
        return "";
    }

    return "$" + Number(value).toFixed(2);
}
// Abbreviate fund assets into readable billions/trillions for ETF cards.


function formatAUM(value) {
    if (!value) {
        return "N/A";
    }

    if (value >= 1_000_000_000_000) {
        return "$" + (value / 1_000_000_000_000).toFixed(2) + "T";
    }

    if (value >= 1_000_000_000) {
        return "$" + (value / 1_000_000_000).toFixed(1) + "B";
    }

    return "$" + value.toLocaleString();
}
// Format whole-number metrics such as holdings count with separators.


function formatNumber(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return Number(value).toLocaleString();
}
// Read the current structured-search form state from the page.


function getSelections() {
    return {
        goal: document.getElementById("goal").value,
        risk: document.getElementById("risk").value,
        diversification: document.getElementById("diversification").value,
        fees: document.getElementById("fees").value,
        income: document.getElementById("income").value,
        expenseRatio: document.getElementById("expenseRatio").value,
        aum: document.getElementById("aum").value,
        dividendYield: document.getElementById("dividendYield").value,
        volatility: document.getElementById("volatility").value,
        holdingsCount: document.getElementById("holdingsCount").value
    };
}
// Translate selected UI values into the query-string names expected by Flask.


function buildQueryParams() {
    const values = getSelections();
    const params = new URLSearchParams();

    if (values.goal) {
        params.append("goal", values.goal);
    }

    if (values.risk) {
        params.append("risk", values.risk);
    }

    if (values.diversification) {
        params.append("diversification", values.diversification);
    }

    if (values.fees) {
        params.append("fees", values.fees);
    }

    if (values.income) {
        params.append("income", values.income);
    }

    if (values.expenseRatio) {
        params.append("max_expense_ratio", values.expenseRatio);
    }

    if (values.aum) {
        params.append("min_aum", values.aum);
    }

    if (values.dividendYield) {
        params.append("min_dividend_yield", values.dividendYield);
    }

    if (values.volatility) {
        params.append("max_volatility", values.volatility);
    }

    if (values.holdingsCount) {
        params.append("min_holdings", values.holdingsCount);
    }

    selectedSectors.forEach(sector => {
        params.append("sector", sector);
    });

    return params;
}
// Create human-readable labels for the currently active filters.


function getFilterLabels() {
    const values = getSelections();
    const labels = [];

    const readable = {
        goal: {
            broad: "Broad diversification",
            income: "Income",
            stability: "More stability"
        },
        risk: {
            lower: "Lower risk",
            moderate: "Moderate risk",
            higher: "Higher risk"
        },
        diversification: {
            very: "Very diversified",
            balanced: "Balanced diversification",
            focused: "More focused"
        },
        fees: {
            very: "Very low fees",
            somewhat: "Lower fees",
            not: "Fees not prioritized"
        },
        income: {
            prioritize: "Prioritize dividends",
            some: "Some dividend income",
            not: "Income not prioritized"
        }
    };

    ["goal", "risk", "diversification", "fees", "income"].forEach(key => {
        if (values[key] && readable[key][values[key]]) {
            labels.push(readable[key][values[key]]);
        }
    });

    selectedSectors.forEach(sector => {
        const chip = document.querySelector(
            `.sector-chip[data-sector="${CSS.escape(sector)}"]`
        );

        labels.push(
            chip ? chip.textContent.trim() : sector
        );
    });

    return labels;
}
// Update the filter-summary chips shown above the results.


function renderActiveFilters() {
    const labels = getFilterLabels();

    if (labels.length === 0) {
        activeFilters.innerHTML = "";
        return;
    }

    activeFilters.innerHTML = labels
        .map(label => `<span class="active-filter-chip">${label}</span>`)
        .join("");
}
// Generate a short beginner-friendly description from an ETF's returned metrics.


function describeETF(etf) {
    const parts = [];

    if (etf.expense_ratio !== null && etf.expense_ratio <= 0.001) {
        parts.push("low-cost");
    }

    if (etf.holdings_count >= 500) {
        parts.push("broadly diversified");
    } else if (etf.top_10_concentration >= 0.45) {
        parts.push("more focused");
    }

    if (etf.dividend_yield >= 0.01) {
        parts.push("income-paying");
    }

    if (etf.top_sector) {
        parts.push(`with its largest exposure in ${formatSectorName(etf.top_sector)}`);
    }

    if (parts.length === 0) {
        return "A diversified ETF with a mix of market exposures.";
    }

    return capitalize(
        parts.join(", ") + "."
    );
}
// Convert stored sector labels into cleaner display text.


function formatSectorName(value) {
    if (!value) {
        return "";
    }

    return value
        .toLowerCase()
        .replace(/\b\w/g, char => char.toUpperCase());
}
// Capitalize a short display label without changing the underlying data.


function capitalize(value) {
    if (!value) {
        return value;
    }

    return value.charAt(0).toUpperCase() + value.slice(1);
}
// Build compact metric/sector tags used on each result card.


function buildTags(etf) {
    const tags = [];

    if (etf.expense_ratio !== null && etf.expense_ratio <= 0.001) {
        tags.push("Low fee");
    }

    if (etf.holdings_count >= 500) {
        tags.push("Highly diversified");
    } else if (etf.top_10_concentration >= 0.45) {
        tags.push("More focused");
    }

    if (etf.volatility !== null) {
        if (etf.volatility <= 0.18) {
            tags.push("Lower volatility");
        } else if (etf.volatility >= 0.25) {
            tags.push("Higher volatility");
        }
    }

    if (etf.dividend_yield >= 0.01) {
        tags.push("Income");
    }

    return tags.slice(0, 3);
}
// Explain which selected preferences caused an ETF to appear in the result set.


function buildWhyMatch(etf) {
    const values = getSelections();
    const reasons = [];

    if (values.fees && etf.expense_ratio !== null) {
        reasons.push(`${percent(etf.expense_ratio)} expense ratio`);
    }

    if (
        values.diversification &&
        etf.holdings_count !== null
    ) {
        reasons.push(
            `${formatNumber(etf.holdings_count)} holdings`
        );
    }

    if (
        values.risk &&
        etf.volatility !== null
    ) {
        reasons.push(
            `${percent(etf.volatility)} volatility`
        );
    }

    if (
        values.income &&
        etf.dividend_yield !== null
    ) {
        reasons.push(
            `${percent(etf.dividend_yield)} dividend yield`
        );
    }

    if (selectedSectors.size > 0) {
        const matched = etf.matched_sectors || [];

        if (matched.length > 0) {
            reasons.push(
                `exposure to ${matched.map(formatSectorName).join(", ")}`
            );
        }
    }

    if (values.goal === "broad") {
        reasons.push(
            `${formatNumber(etf.holdings_count)} holdings`
        );
    }

    if (values.goal === "income") {
        reasons.push(
            `${percent(etf.dividend_yield)} dividend yield`
        );
    }

    if (values.goal === "stability" && etf.volatility !== null) {
        reasons.push(
            `${percent(etf.volatility)} volatility`
        );
    }

    const uniqueReasons = [...new Set(reasons)].slice(0, 3);

    if (uniqueReasons.length === 0) {
        return "Matches your current search with no extra preferences applied.";
    }

    return uniqueReasons.join(" · ");
}
// Call the /explore API using the current selections and refresh the result grid.


async function loadETFs() {
    const params = buildQueryParams();

    grid.innerHTML = `
        <div class="loading">
            Finding ETFs that match...
        </div>
    `;

    renderActiveFilters();

    try {
        const response = await fetch(
            `${API_URL}/explore?${params.toString()}`
        );

        if (!response.ok) {
            throw new Error("ETF search request failed");
        }

        const data = await response.json();

        displayETFs(data);

    } catch (error) {
        console.error(error);

        grid.innerHTML = `
            <div class="loading">
                Unable to connect to the ETF API.
            </div>
        `;
    }
}
// Render ETF result cards and their beginner-friendly supporting information.


function displayETFs(etfs) {
    resultCount.textContent = etfs.length;

    grid.innerHTML = "";

    if (etfs.length === 0) {
        grid.innerHTML = `
            <div class="empty-search-state">
                <strong>No ETFs match all of those preferences.</strong>
                <span>Try loosening one or two filters.</span>
            </div>
        `;

        return;
    }

    etfs.forEach(etf => {
        const card = document.createElement("article");

        card.className = "etf-card search-etf-card";

        const tags = buildTags(etf);

        card.innerHTML = `
            <div class="card-top search-card-top">
                <div>
                    <div class="ticker search-ticker-line">
                        <span>${etf.symbol}</span>
                        <span class="search-ticker-price">${formatPrice(etf.latest_price)}</span>
                    </div>
                    <p class="etf-card-description">
                        ${describeETF(etf)}
                    </p>
                </div>

                <div class="badge">
                    ETF
                </div>
            </div>

            <div class="etf-tag-row">
                ${tags
                    .map(tag => `<span class="etf-tag">${tag}</span>`)
                    .join("")}
            </div>

            <div class="metric-grid search-metric-grid">

                <div class="metric">
                    <label>Expense Ratio</label>
                    <p>${percent(etf.expense_ratio)}</p>
                </div>

                <div class="metric">
                    <label>Fund Size</label>
                    <p>${formatAUM(etf.net_assets)}</p>
                </div>

                <div class="metric">
                    <label>Holdings</label>
                    <p>${formatNumber(etf.holdings_count)}</p>
                </div>

                <div class="metric">
                    <label>Volatility</label>
                    <p>${percent(etf.volatility)}</p>
                </div>

            </div>

            <div class="match-reason">
                <span>Why it matches</span>
                <p>${buildWhyMatch(etf)}</p>
            </div>

            <a
                class="view-details-link"
                href="detail.html?symbol=${encodeURIComponent(etf.symbol)}"
            >
                View ETF Details
                <span>→</span>
            </a>
        `;

        grid.appendChild(card);
    });
}


document
    .querySelectorAll(".sector-chip")
    .forEach(button => {
        button.addEventListener("click", () => {
            const sector = button.dataset.sector;

            if (selectedSectors.has(sector)) {
                selectedSectors.delete(sector);
                button.classList.remove("selected");
            } else {
                selectedSectors.add(sector);
                button.classList.add("selected");
            }
        });
    });


document
    .getElementById("applyFilters")
    .addEventListener("click", loadETFs);


document
    .getElementById("resetFilters")
    .addEventListener("click", () => {
        [
            "goal",
            "risk",
            "diversification",
            "fees",
            "income",
            "expenseRatio",
            "aum",
            "dividendYield",
            "volatility",
            "holdingsCount"
        ].forEach(id => {
            document.getElementById(id).value = "";
        });

        selectedSectors.clear();

        document
            .querySelectorAll(".sector-chip")
            .forEach(button => {
                button.classList.remove("selected");
            });

        loadETFs();
    });


loadETFs();