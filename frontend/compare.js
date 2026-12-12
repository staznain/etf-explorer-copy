/*
 * ETF Comparison page.
 * This file loads two ETFs, requests comparison data from Flask, and presents the
 * differences through a summary, side-by-side metrics, sector exposure, and shared holdings.
 */

const API_URL = "http://127.0.0.1:5000";

let currentLeft = "";
let currentRight = "";

const SECTOR_COLORS = {
    "INFORMATION TECHNOLOGY": "#7667ff",
    "HEALTHCARE": "#24c7d9",
    "FINANCIALS": "#a56eff",
    "CONSUMER DISCRETIONARY": "#ffb85c",
    "ENERGY": "#ff6d8b",
    "INDUSTRIALS": "#4fd39c",
    "COMMUNICATION SERVICES": "#5d9cff",
    "REAL ESTATE": "#df7cff",
    "UTILITIES": "#8ecb62",
    "MATERIALS": "#f38f5b",
    "CONSUMER STAPLES": "#6dd4ff"
};
// Format a decimal ratio as a percentage for comparison metrics.


function percent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return (value * 100).toFixed(2) + "%";
}
// Format returns with an explicit plus sign when positive.


function signedPercent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    const sign = value > 0 ? "+" : "";
    return sign + (value * 100).toFixed(2) + "%";
}
// Format a generic numeric metric to a fixed number of decimal places.


function decimal(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return Number(value).toFixed(2);
}
// Format the latest ETF price as currency.


function formatPrice(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return "$" + Number(value).toFixed(2);
}
// Convert net assets into readable fund-size units.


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
// Format counts with locale separators.


function formatNumber(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return Number(value).toLocaleString();
}
// Populate both ETF selectors from the backend ETF universe.


async function loadETFOptions() {
    try {
        const response = await fetch(`${API_URL}/etfs`);
        const etfs = await response.json();

        const options = document.getElementById("etfOptions");

        options.innerHTML = etfs
            .map(etf => `<option value="${etf.symbol}"></option>`)
            .join("");

        const params = new URLSearchParams(window.location.search);
        const etf1 = params.get("etf1");
        const etf2 = params.get("etf2");

        if (etf1) {
            document.getElementById("leftETF").value = etf1.toUpperCase();
        }

        if (etf2) {
            document.getElementById("rightETF").value = etf2.toUpperCase();
        }

        if (etf1 && etf2) {
            runComparison();
        }

    } catch (error) {
        console.error(error);
    }
}
// Build one side-by-side metric row and visually identify the stronger value.


function metricRow(label, leftValue, rightValue, winner = null, note = "") {
    return `
        <div class="comparison-row comparison-row-v2">
            <div class="comparison-label">
                <span>${label}</span>
                ${note ? `<small>${note}</small>` : ""}
            </div>

            <div class="comparison-value ${winner === "left" ? "metric-winner" : ""}">
                ${leftValue}
                ${winner === "left" ? '<span class="winner-chip">Better</span>' : ""}
            </div>

            <div class="comparison-value ${winner === "right" ? "metric-winner" : ""}">
                ${rightValue}
                ${winner === "right" ? '<span class="winner-chip">Better</span>' : ""}
            </div>
        </div>
    `;
}
// Return which ETF is preferable when a lower metric value is better.


function compareLower(left, right) {
    if (left === null || right === null || left === undefined || right === undefined) {
        return null;
    }

    if (left === right) {
        return null;
    }

    return left < right ? "left" : "right";
}
// Return which ETF is preferable when a higher metric value is better.


function compareHigher(left, right) {
    if (left === null || right === null || left === undefined || right === undefined) {
        return null;
    }

    if (left === right) {
        return null;
    }

    return left > right ? "left" : "right";
}
// Create a plain-English comparison summary before showing detailed numbers.


function renderSummary(profileData, leftAnalytics, rightAnalytics) {
    const container = document.getElementById("comparisonSummary");

    const left = profileData.etfs[currentLeft];
    const right = profileData.etfs[currentRight];

    const summaryItems = [];

    const cheaper = compareLower(left.expense_ratio, right.expense_ratio);
    if (cheaper) {
        summaryItems.push({
            label: "Lower cost",
            winner: cheaper === "left" ? currentLeft : currentRight,
            text: `${cheaper === "left" ? currentLeft : currentRight} has the lower expense ratio.`
        });
    }

    const moreDiversified = compareLower(
        leftAnalytics.top_10_concentration,
        rightAnalytics.top_10_concentration
    );

    if (moreDiversified) {
        summaryItems.push({
            label: "More spread out",
            winner: moreDiversified === "left" ? currentLeft : currentRight,
            text: `${moreDiversified === "left" ? currentLeft : currentRight} has less of its portfolio concentrated in its top 10 holdings.`
        });
    }

    const betterReturn = compareHigher(
        leftAnalytics.one_year_return,
        rightAnalytics.one_year_return
    );

    if (betterReturn) {
        summaryItems.push({
            label: "Stronger 1Y return",
            winner: betterReturn === "left" ? currentLeft : currentRight,
            text: `${betterReturn === "left" ? currentLeft : currentRight} has the stronger one-year return.`
        });
    }

    const lowerRisk = compareLower(
        leftAnalytics.volatility,
        rightAnalytics.volatility
    );

    if (lowerRisk) {
        summaryItems.push({
            label: "Lower volatility",
            winner: lowerRisk === "left" ? currentLeft : currentRight,
            text: `${lowerRisk === "left" ? currentLeft : currentRight} has had the smoother ride historically.`
        });
    }

    container.innerHTML = summaryItems
        .slice(0, 4)
        .map(item => `
            <div class="comparison-summary-card">
                <span>${item.label}</span>
                <strong>${item.winner}</strong>
                <p>${item.text}</p>
            </div>
        `)
        .join("");
}
// Render the core side-by-side comparison table.


function renderMetrics(profileData, leftAnalytics, rightAnalytics) {
    const container = document.getElementById("compareMetrics");

    const left = profileData.etfs[currentLeft];
    const right = profileData.etfs[currentRight];

    container.innerHTML = `
        <div class="comparison-row comparison-header-row comparison-header-v2">
            <div>Metric</div>
            <div class="comparison-symbol">${currentLeft}</div>
            <div class="comparison-symbol">${currentRight}</div>
        </div>

        ${metricRow(
            "Price",
            formatPrice(left.latest_price),
            formatPrice(right.latest_price)
        )}

        ${metricRow(
            "Expense Ratio",
            percent(left.expense_ratio),
            percent(right.expense_ratio),
            compareLower(left.expense_ratio, right.expense_ratio),
            "Lower is usually better"
        )}

        ${metricRow(
            "Fund Size",
            formatAUM(left.net_assets),
            formatAUM(right.net_assets),
            compareHigher(left.net_assets, right.net_assets),
            "Larger funds are usually more established"
        )}

        ${metricRow(
            "Dividend Yield",
            percent(left.dividend_yield),
            percent(right.dividend_yield),
            compareHigher(left.dividend_yield, right.dividend_yield),
            "Higher means more income"
        )}

        ${metricRow(
            "Number of Holdings",
            formatNumber(leftAnalytics.holdings_count),
            formatNumber(rightAnalytics.holdings_count),
            compareHigher(leftAnalytics.holdings_count, rightAnalytics.holdings_count),
            "More holdings can mean broader diversification"
        )}

        ${metricRow(
            "Top 10 Concentration",
            percent(leftAnalytics.top_10_concentration),
            percent(rightAnalytics.top_10_concentration),
            compareLower(leftAnalytics.top_10_concentration, rightAnalytics.top_10_concentration),
            "Lower means less concentration"
        )}

        ${metricRow(
            "1-Year Return",
            signedPercent(leftAnalytics.one_year_return),
            signedPercent(rightAnalytics.one_year_return),
            compareHigher(leftAnalytics.one_year_return, rightAnalytics.one_year_return),
            "Past performance is not a guarantee"
        )}

        ${metricRow(
            "Volatility",
            percent(leftAnalytics.volatility),
            percent(rightAnalytics.volatility),
            compareLower(leftAnalytics.volatility, rightAnalytics.volatility),
            "Lower generally means a smoother ride"
        )}

        ${metricRow(
            "Max Drawdown",
            percent(leftAnalytics.max_drawdown),
            percent(rightAnalytics.max_drawdown),
            compareHigher(leftAnalytics.max_drawdown, rightAnalytics.max_drawdown),
            "Closer to zero means a smaller historical drop"
        )}

        ${metricRow(
            "Sharpe Ratio",
            decimal(leftAnalytics.sharpe_ratio),
            decimal(rightAnalytics.sharpe_ratio),
            compareHigher(leftAnalytics.sharpe_ratio, rightAnalytics.sharpe_ratio),
            "Higher means more return for the risk taken"
        )}
    `;
}
// Render sector exposures so differences in portfolio composition are visible.


function renderSectors(data) {
    const container = document.getElementById("sectorComparison");

    const leftSectors = data.sectors[currentLeft] || {};
    const rightSectors = data.sectors[currentRight] || {};

    const allSectors = [
        ...new Set([
            ...Object.keys(leftSectors),
            ...Object.keys(rightSectors)
        ])
    ];

    allSectors.sort((a, b) => {
        const aWeight = Math.max(leftSectors[a] || 0, rightSectors[a] || 0);
        const bWeight = Math.max(leftSectors[b] || 0, rightSectors[b] || 0);
        return bWeight - aWeight;
    });

    container.innerHTML = `
        <div class="comparison-row comparison-header-row comparison-header-v2">
            <div>Sector</div>
            <div class="comparison-symbol">${currentLeft}</div>
            <div class="comparison-symbol">${currentRight}</div>
        </div>

        ${allSectors.map((sector, index) => {
            const leftValue = leftSectors[sector] || 0;
            const rightValue = rightSectors[sector] || 0;
            const color = SECTOR_COLORS[sector] || "#7667ff";

            return `
                <div class="comparison-row comparison-row-v2">
                    <div class="comparison-label comparison-sector-label">
                        <span
                            class="comparison-sector-dot"
                            style="background: ${color}; box-shadow: 0 0 12px ${color}55;"
                        ></span>
                        <span>${sector}</span>
                    </div>

                    <div class="comparison-sector-value">
                        <span>${percent(leftValue)}</span>
                        <div class="mini-bar">
                            <div
                                class="mini-bar-fill"
                                style="
                                    width: ${Math.min(leftValue * 100, 100)}%;
                                    background: ${color};
                                    box-shadow: 0 0 14px ${color}33;
                                "
                            ></div>
                        </div>
                    </div>

                    <div class="comparison-sector-value">
                        <span>${percent(rightValue)}</span>
                        <div class="mini-bar">
                            <div
                                class="mini-bar-fill"
                                style="
                                    width: ${Math.min(rightValue * 100, 100)}%;
                                    background: ${color};
                                    box-shadow: 0 0 14px ${color}33;
                                "
                            ></div>
                        </div>
                    </div>
                </div>
            `;
        }).join("")}
    `;
}
// Render securities owned by both ETFs with each fund's portfolio weight.


function renderSharedHoldings(data) {
    const container = document.getElementById("sharedHoldings");
    const holdings = data.shared_holdings || [];

    if (holdings.length === 0) {
        container.innerHTML = `
            <div class="comparison-empty-inline">
                No shared holdings were found.
            </div>
        `;
        return;
    }

    container.innerHTML = `
        <div class="comparison-row comparison-header-row comparison-header-v2">
            <div>Holding</div>
            <div class="comparison-symbol">${currentLeft}</div>
            <div class="comparison-symbol">${currentRight}</div>
        </div>

        ${holdings.map(holding => {
            const fallbackText = (holding.symbol || "?")
                .replace(/[^A-Za-z0-9]/g, "")
                .slice(0, 2)
                .toUpperCase();

            return `
                <div class="comparison-row comparison-row-v2 shared-holding-row">
                    <div class="shared-company shared-company-with-logo">
                        <div class="holding-logo-wrap comparison-holding-logo-wrap">
                            <img
                                class="holding-logo comparison-holding-logo"
                                src="https://logoapi.sh/ticker/${encodeURIComponent(holding.symbol)}.svg"
                                alt="${holding.symbol} logo"
                                loading="lazy"
                            >
                            <div class="holding-logo-fallback">
                                ${fallbackText}
                            </div>
                        </div>

                        <div class="shared-company-copy">
                            <strong>${holding.symbol}</strong>
                            <span>${holding.description || ""}</span>
                        </div>
                    </div>

                    <div class="comparison-value">
                        ${percent(holding[`${currentLeft}_weight`])}
                    </div>

                    <div class="comparison-value">
                        ${percent(holding[`${currentRight}_weight`])}
                    </div>
                </div>
            `;
        }).join("")}
    `;
}
// Fetch comparison and analytics data for the selected pair and update every comparison section.


async function runComparison() {
    const left = document.getElementById("leftETF").value
        .trim()
        .toUpperCase();

    const right = document.getElementById("rightETF").value
        .trim()
        .toUpperCase();

    if (!left || !right) {
        return;
    }

    if (left === right) {
        document.getElementById("comparisonEmptyState").innerHTML = `
            <div class="comparison-empty-icon">!</div>
            <strong>Choose two different ETFs</strong>
            <span>Comparison works best when the two ticker symbols are different.</span>
        `;
        return;
    }

    currentLeft = left;
    currentRight = right;

    document.getElementById("comparisonEmptyState").classList.add("hidden");
    document.getElementById("comparisonResults").classList.remove("hidden");

    document.getElementById("compareMetrics").innerHTML =
        '<div class="loading">Loading comparison...</div>';

    try {
        const [
            comparisonResponse,
            leftAnalyticsResponse,
            rightAnalyticsResponse
        ] = await Promise.all([
            fetch(`${API_URL}/compare/${left}/${right}`),
            fetch(`${API_URL}/etf/${left}/analytics`),
            fetch(`${API_URL}/etf/${right}/analytics`)
        ]);

        if (
            !comparisonResponse.ok ||
            !leftAnalyticsResponse.ok ||
            !rightAnalyticsResponse.ok
        ) {
            throw new Error("Comparison request failed");
        }

        const comparison = await comparisonResponse.json();
        const leftAnalytics = await leftAnalyticsResponse.json();
        const rightAnalytics = await rightAnalyticsResponse.json();

        if (!comparison.etfs[left] || !comparison.etfs[right]) {
            throw new Error("ETF not found");
        }

        renderSummary(comparison, leftAnalytics, rightAnalytics);
        renderMetrics(comparison, leftAnalytics, rightAnalytics);
        renderSectors(comparison);
        renderSharedHoldings(comparison);

        const url = new URL(window.location.href);
        url.searchParams.set("etf1", left);
        url.searchParams.set("etf2", right);
        window.history.replaceState({}, "", url);

    } catch (error) {
        console.error(error);

        document.getElementById("comparisonResults").classList.add("hidden");
        document.getElementById("comparisonEmptyState").classList.remove("hidden");
        document.getElementById("comparisonEmptyState").innerHTML = `
            <div class="comparison-empty-icon">!</div>
            <strong>We couldn't compare those tickers</strong>
            <span>Check that both symbols exist in the ETF dataset and try again.</span>
        `;
    }
}


document
    .getElementById("runComparison")
    .addEventListener("click", runComparison);


["leftETF", "rightETF"].forEach(id => {
    document
        .getElementById(id)
        .addEventListener("keydown", event => {
            if (event.key === "Enter") {
                runComparison();
            }
        });
});


loadETFOptions();
