/*
 * ETF Detail page.
 * This file combines profile, holdings, sectors, analytics, and historical-return data
 * from several Flask endpoints into one beginner-friendly ETF view.
 */

const API_URL = "http://127.0.0.1:5000";

const params = new URLSearchParams(window.location.search);
const symbol = params.get("symbol");

document.getElementById("detailSymbol").textContent = symbol || "ETF";

const SECTOR_COLORS = [
    "#7667ff",
    "#24c7d9",
    "#a56eff",
    "#ffb85c",
    "#ff6d8b",
    "#4fd39c",
    "#5d9cff",
    "#df7cff",
    "#8ecb62",
    "#f38f5b",
    "#6dd4ff"
];
// Format ratio metrics as percentages.


function percent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return (value * 100).toFixed(2) + "%";
}
// Format return values with an explicit sign.


function signedPercent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    const sign = value > 0 ? "+" : "";

    return sign + (value * 100).toFixed(2) + "%";
}
// Format the latest ETF price as currency.


function formatPrice(value) {
    if (value === null || value === undefined) {
        return "";
    }

    return "$" + Number(value).toFixed(2);
}
// Present net assets using readable billions/trillions.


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

    if (value >= 1_000_000) {
        return "$" + (value / 1_000_000).toFixed(1) + "M";
    }

    return "$" + value.toLocaleString();
}
// Format integer-like values such as holdings count.


function number(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return Number(value).toLocaleString();
}
// Format generic decimal metrics such as the Sharpe ratio.


function decimal(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return Number(value).toFixed(2);
}
// Generate the reusable HTML structure for one explanatory metric card.


function metricCard(label, value, explanation) {
    return `
        <div class="detail-card">
            <div class="detail-card-top">
                <label>${label}</label>
            </div>
            <p>${value}</p>
            <span class="detail-card-explainer">
                ${explanation}
            </span>
        </div>
    `;
}
// Classify the expense ratio into a simple beginner-facing fee label.


function getExpenseTag(value) {
    if (value === null || value === undefined) {
        return null;
    }

    if (value <= 0.001) {
        return "Low fee";
    }

    if (value <= 0.003) {
        return "Moderate fee";
    }

    return "Higher fee";
}
// Classify fund size into a simple AUM label.


function getSizeTag(value) {
    if (!value) {
        return null;
    }

    if (value >= 100_000_000_000) {
        return "Very large fund";
    }

    if (value >= 10_000_000_000) {
        return "Large fund";
    }

    if (value >= 1_000_000_000) {
        return "Established fund";
    }

    return "Smaller fund";
}
// Build the high-level ETF tags shown near the page header.


function buildTags(profile, sectors, analytics) {
    const tags = [];

    const expenseTag = getExpenseTag(profile.expense_ratio);
    const sizeTag = getSizeTag(profile.net_assets);

    if (expenseTag) {
        tags.push(expenseTag);
    }

    if (sizeTag) {
        tags.push(sizeTag);
    }

    if (sectors.length > 0 && sectors[0].weight >= 0.40) {
        tags.push(`${sectors[0].sector} heavy`);
    }

    if (
        analytics.top_10_concentration !== null &&
        analytics.top_10_concentration !== undefined
    ) {
        if (analytics.top_10_concentration < 0.35) {
            tags.push("More spread out");
        } else if (analytics.top_10_concentration >= 0.45) {
            tags.push("More concentrated");
        }
    }

    const container = document.getElementById("detailTags");

    container.innerHTML = tags
        .map(tag => `<span class="detail-tag">${tag}</span>`)
        .join("");
}
// Create the short plain-English interpretation shown before detailed metrics.


function buildQuickRead(profile, sectors, holdings, analytics) {
    const parts = [];

    if (profile.expense_ratio !== null && profile.expense_ratio !== undefined) {
        if (profile.expense_ratio <= 0.001) {
            parts.push("Its fee is relatively low.");
        } else {
            parts.push("Its fee is worth comparing with lower-cost alternatives.");
        }
    }

    if (sectors.length > 0) {
        parts.push(
            `${sectors[0].sector} is its largest sector at ${percent(sectors[0].weight)}.`
        );
    }

    if (holdings.length > 0) {
        parts.push(
            `${holdings[0].symbol} is its largest individual holding.`
        );
    }

    if (analytics.one_year_return !== null) {
        parts.push(
            `Its 1-year return is ${signedPercent(analytics.one_year_return)}.`
        );
    }

    document.getElementById("quickRead").textContent =
        parts.join(" ") || "Fund data is available below.";

    document.getElementById("detailSummary").textContent =
        `A simple breakdown of ${symbol}'s cost, diversification, portfolio mix, return, and risk.`;
}
// Fetch the ETF profile, holdings, sectors, and analytics in parallel and populate the page.


async function loadETFDetails() {
    if (!symbol) {
        document.getElementById("detailSummary").textContent =
            "No ETF symbol was provided.";
        return;
    }

    try {
        const [
            profileResponse,
            sectorsResponse,
            holdingsResponse,
            analyticsResponse
        ] = await Promise.all([
            fetch(`${API_URL}/etf/${symbol}`),
            fetch(`${API_URL}/etf/${symbol}/sectors`),
            fetch(`${API_URL}/etf/${symbol}/holdings`),
            fetch(`${API_URL}/etf/${symbol}/analytics`)
        ]);

        if (
            !profileResponse.ok ||
            !sectorsResponse.ok ||
            !holdingsResponse.ok ||
            !analyticsResponse.ok
        ) {
            throw new Error("ETF detail request failed");
        }

        const profile = await profileResponse.json();
        const sectors = await sectorsResponse.json();
        const holdings = await holdingsResponse.json();
        const analytics = await analyticsResponse.json();

        document.getElementById("detailSymbol").innerHTML =
            `<span>${profile.symbol}</span><span class="detail-hero-price">${formatPrice(profile.latest_price)}</span>`;

        displayProfile(profile, analytics);
        displaySectors(sectors);
        displayHoldings(holdings);
        displayPortfolioHighlights(sectors, holdings, analytics);
        buildTags(profile, sectors, analytics);
        buildQuickRead(profile, sectors, holdings, analytics);
        displayPerformanceChart(analytics.five_year_series || []);

    } catch (error) {
        console.error(error);

        document.getElementById("detailSummary").textContent =
            "Unable to load this ETF. Make sure the Flask API and historical price data are available.";

        document.getElementById("performanceChart").innerHTML =
            '<div class="loading">Performance data is unavailable.</div>';
    }
}
// Render top-level ETF identity, price, size, fee, and income information.


function displayProfile(profile, analytics) {
    const grid = document.getElementById("profileGrid");

    grid.innerHTML = `
        ${metricCard(
            "Expense Ratio",
            percent(profile.expense_ratio),
            "The annual fund fee. Lower means less of your return is lost to fees."
        )}

        ${metricCard(
            "Fund Size",
            formatAUM(profile.net_assets),
            "How much money is invested in the fund. Larger funds are usually more established."
        )}

        ${metricCard(
            "Dividend Yield",
            percent(profile.dividend_yield),
            "The income the ETF pays relative to its value."
        )}

        ${metricCard(
            "Number of Holdings",
            number(analytics.holdings_count),
            "How many individual investments are inside the ETF. More can mean broader diversification."
        )}

        ${metricCard(
            "1-Year Return",
            signedPercent(analytics.one_year_return),
            "How much the ETF has gained or lost over roughly the last year."
        )}

        ${metricCard(
            "Volatility",
            percent(analytics.volatility),
            "How much returns tend to move around. Higher volatility generally means a bumpier ride."
        )}

        ${metricCard(
            "Max Drawdown",
            percent(analytics.max_drawdown),
            "The worst peak-to-trough decline during the last five years."
        )}

        ${metricCard(
            "Sharpe Ratio",
            decimal(analytics.sharpe_ratio),
            "Return earned for the risk taken. Higher is generally better. Uses a 4% annual risk-free assumption."
        )}
    `;
}
// Render diversification, risk, return, and concentration metrics with explanations.


function displayPortfolioHighlights(sectors, holdings, analytics) {
    const largestSector = document.getElementById("largestSector");
    const largestHolding = document.getElementById("largestHolding");
    const topTenConcentration = document.getElementById("topTenConcentration");

    if (sectors.length > 0) {
        largestSector.textContent =
            `${sectors[0].sector} · ${percent(sectors[0].weight)}`;
    } else {
        largestSector.textContent = "N/A";
    }

    if (holdings.length > 0) {
        largestHolding.textContent =
            `${holdings[0].symbol} · ${percent(holdings[0].weight)}`;
    } else {
        largestHolding.textContent = "N/A";
    }

    topTenConcentration.textContent =
        percent(analytics.top_10_concentration);
}
// Render sector exposures as proportional horizontal bars.


function displaySectors(sectors) {
    const list = document.getElementById("sectorList");

    list.innerHTML = "";

    sectors.forEach((sector, index) => {
        const item = document.createElement("div");

        item.className = "sector-item";

        const color = SECTOR_COLORS[index % SECTOR_COLORS.length];

        item.innerHTML = `
            <div class="sector-row sector-chart-label">
                <span>${sector.sector}</span>
                <span class="sector-percent">${percent(sector.weight)}</span>
            </div>

            <div class="sector-bar sector-chart-bar">
                <div
                    class="sector-fill"
                    style="
                        width: ${Math.min((sector.weight || 0) * 100, 100)}%;
                        background: ${color};
                        box-shadow: 0 0 18px ${color}33;
                    ">
                </div>
            </div>
        `;

        list.appendChild(item);
    });
}
// Render top holdings and make each ticker clickable for stock-history drill-down.


function displayHoldings(holdings) {
    const list = document.getElementById("holdingsList");

    list.innerHTML = "";

    holdings.forEach((holding, index) => {
        const row = document.createElement("div");

        row.className = "holding-row";

        const fallbackText = (holding.symbol || "?")
            .replace(/[^A-Za-z0-9]/g, "")
            .slice(0, 2)
            .toUpperCase();

        row.innerHTML = `
            <div class="holding-rank">
                ${index + 1}
            </div>

            <div class="holding-company">
                <div class="holding-logo-wrap">
                    <img
                        class="holding-logo"
                        src="https://logoapi.sh/ticker/${encodeURIComponent(holding.symbol)}.svg"
                        alt="${holding.symbol} logo"
                        loading="lazy"
                    >
                    <div class="holding-logo-fallback">
                        ${fallbackText}
                    </div>
                </div>

                <div class="holding-info">
                    <strong>${holding.symbol}</strong>
                    <span>${holding.description || ""}</span>
                </div>
            </div>

            <div class="holding-weight">
                ${percent(holding.weight)}
            </div>
        `;

        const logo = row.querySelector(".holding-logo");

        logo.addEventListener("load", () => {
            logo.parentElement.classList.add("has-logo");
        });

        logo.addEventListener("error", () => {
            logo.remove();
        });

        row.classList.add("holding-row-clickable");
        row.title = `View ${holding.symbol} historical price`;
        row.addEventListener("click", () => {
            window.location.href =
                `stock.html?symbol=${encodeURIComponent(holding.symbol)}`;
        });

        list.appendChild(row);
    });
}
// Draw the five-year cumulative-return SVG chart and interactive hover state.


function displayPerformanceChart(series) {
    const container = document.getElementById("performanceChart");
    const latest = document.getElementById("performanceLatest");

    if (!series || series.length < 2) {
        container.innerHTML = `
            <div class="loading">
                Historical price data has not been loaded yet.
            </div>
        `;

        latest.innerHTML = "";
        return;
    }

    const width = 1000;
    const height = 330;
    const padding = {
        top: 28,
        right: 34,
        bottom: 42,
        left: 72
    };

    const values = series.map(point => point.return);
    const rawMin = Math.min(...values);
    const rawMax = Math.max(...values);
    const range = Math.max(rawMax - rawMin, 0.10);
    const minValue = rawMin - range * 0.10;
    const maxValue = rawMax + range * 0.10;

    const chartWidth = width - padding.left - padding.right;
    const chartHeight = height - padding.top - padding.bottom;

    const x = index =>
        padding.left +
        (index / (series.length - 1)) * chartWidth;

    const y = value =>
        padding.top +
        ((maxValue - value) / (maxValue - minValue)) *
        chartHeight;

    const linePoints = series
        .map((point, index) =>
            `${x(index).toFixed(2)},${y(point.return).toFixed(2)}`
        )
        .join(" ");

    const areaPoints = [
        `${x(0)},${padding.top + chartHeight}`,
        ...series.map((point, index) =>
            `${x(index).toFixed(2)},${y(point.return).toFixed(2)}`
        ),
        `${x(series.length - 1)},${padding.top + chartHeight}`
    ].join(" ");

    const gridLines = 4;
    let gridMarkup = "";

    for (let i = 0; i <= gridLines; i++) {
        const ratio = i / gridLines;
        const value = maxValue - ratio * (maxValue - minValue);
        const gridY = padding.top + ratio * chartHeight;

        gridMarkup += `
            <line
                x1="${padding.left}"
                x2="${width - padding.right}"
                y1="${gridY}"
                y2="${gridY}"
                class="performance-grid-line"
            />
            <text
                x="${padding.left - 14}"
                y="${gridY + 4}"
                text-anchor="end"
                class="performance-axis-label"
            >
                ${(value * 100).toFixed(0)}%
            </text>
        `;
    }

    const startDate = new Date(series[0].date);
    const endDate = new Date(series[series.length - 1].date);

    const startLabel = startDate.toLocaleDateString(
        "en-US",
        { year: "numeric", month: "short" }
    );

    const endLabel = endDate.toLocaleDateString(
        "en-US",
        { year: "numeric", month: "short" }
    );

    const latestReturn = series[series.length - 1].return;

    latest.innerHTML = `
        <span>5Y cumulative return</span>
        <strong class="${latestReturn >= 0 ? "positive-return" : "negative-return"}">
            ${signedPercent(latestReturn)}
        </strong>
    `;

    container.innerHTML = `
        <div class="performance-chart-inner">
            <svg
                class="performance-svg"
                viewBox="0 0 ${width} ${height}"
                role="img"
                aria-label="${symbol} five year cumulative return chart"
            >
                <defs>
                    <linearGradient id="returnAreaGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="#7667ff" stop-opacity="0.30" />
                        <stop offset="100%" stop-color="#7667ff" stop-opacity="0.01" />
                    </linearGradient>
                </defs>

                ${gridMarkup}

                <polygon
                    points="${areaPoints}"
                    fill="url(#returnAreaGradient)"
                />

                <polyline
                    points="${linePoints}"
                    class="performance-line"
                />

                <line
                    id="hoverLine"
                    class="performance-hover-line"
                    x1="0"
                    x2="0"
                    y1="${padding.top}"
                    y2="${padding.top + chartHeight}"
                />

                <circle
                    id="hoverDot"
                    class="performance-hover-dot"
                    cx="0"
                    cy="0"
                    r="5"
                />

                <circle
                    cx="${x(series.length - 1)}"
                    cy="${y(latestReturn)}"
                    r="5"
                    class="performance-end-dot"
                />

                <rect
                    id="chartHoverArea"
                    x="${padding.left}"
                    y="${padding.top}"
                    width="${chartWidth}"
                    height="${chartHeight}"
                    fill="transparent"
                    style="cursor: crosshair;"
                />

                <text
                    x="${padding.left}"
                    y="${height - 12}"
                    class="performance-axis-label"
                >
                    ${startLabel}
                </text>

                <text
                    x="${width - padding.right}"
                    y="${height - 12}"
                    text-anchor="end"
                    class="performance-axis-label"
                >
                    ${endLabel}
                </text>
            </svg>

            <div id="performanceTooltip" class="performance-tooltip">
                <span id="performanceTooltipDate"></span>
                <strong id="performanceTooltipReturn"></strong>
            </div>
        </div>
    `;

    const svg = container.querySelector(".performance-svg");
    const hoverArea = container.querySelector("#chartHoverArea");
    const hoverLine = container.querySelector("#hoverLine");
    const hoverDot = container.querySelector("#hoverDot");
    const tooltip = container.querySelector("#performanceTooltip");
    const tooltipDate = container.querySelector("#performanceTooltipDate");
    const tooltipReturn = container.querySelector("#performanceTooltipReturn");

    function updateHover(event) {
        const rect = svg.getBoundingClientRect();
        const scaleX = width / rect.width;
        const pointerX = (event.clientX - rect.left) * scaleX;

        const clampedX = Math.max(
            padding.left,
            Math.min(pointerX, width - padding.right)
        );

        const ratio = (clampedX - padding.left) / chartWidth;
        const index = Math.round(
            ratio * (series.length - 1)
        );

        const point = series[index];
        const pointX = x(index);
        const pointY = y(point.return);

        hoverLine.setAttribute("x1", pointX);
        hoverLine.setAttribute("x2", pointX);
        hoverLine.classList.add("visible");

        hoverDot.setAttribute("cx", pointX);
        hoverDot.setAttribute("cy", pointY);
        hoverDot.classList.add("visible");

        const date = new Date(point.date);

        tooltipDate.textContent = date.toLocaleDateString(
            "en-US",
            {
                year: "numeric",
                month: "short",
                day: "numeric"
            }
        );

        tooltipReturn.textContent = signedPercent(point.return);

        const tooltipX =
            ((pointX / width) * rect.width);

        const tooltipY =
            ((pointY / height) * rect.height);

        tooltip.style.left = tooltipX + "px";
        tooltip.style.top = tooltipY + "px";
        tooltip.classList.add("visible");
    }

    function hideHover() {
        hoverLine.classList.remove("visible");
        hoverDot.classList.remove("visible");
        tooltip.classList.remove("visible");
    }

    hoverArea.addEventListener("mousemove", updateHover);
    hoverArea.addEventListener("mouseenter", updateHover);
    hoverArea.addEventListener("mouseleave", hideHover);
}


loadETFDetails();
