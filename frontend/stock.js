/*
 * Stock Detail drill-down page.
 * A ticker selected from an ETF holding is passed in the URL, fetched from Flask,
 * and rendered as an interactive historical-price chart with selectable time ranges.
 */

const API_URL = "http://127.0.0.1:5000";

const params = new URLSearchParams(window.location.search);
const symbol = (params.get("symbol") || "NVDA").toUpperCase();

// The API returns the full available series once. Range buttons filter this local
// copy instead of issuing a new network request for every time window.
let fullSeries = [];
let selectedRangeDays = 365;

document.getElementById("stockSymbol").textContent = symbol;
document.title = `${symbol} Stock History | ETF Explorer`;

const stockLogo = document.getElementById("stockLogo");
stockLogo.src = `https://logoapi.sh/ticker/${encodeURIComponent(symbol)}.svg`;
stockLogo.alt = `${symbol} logo`;
stockLogo.addEventListener("error", () => {
    const wrap = stockLogo.closest(".stock-company-logo-wrap");
    if (wrap) {
        wrap.style.display = "none";
    }
});
// Format stored historical prices as currency.

function formatPrice(value) {
    return value == null ? "N/A" : "$" + Number(value).toFixed(2);
}
// Format one-year return with a positive/negative sign.

function signedPercent(value) {
    if (value == null) return "N/A";
    return (value > 0 ? "+" : "") + (value * 100).toFixed(2) + "%";
}
// Trim the full historical series to the selected client-side date window.

function filterSeriesByDays(series, days) {
    if (!series.length) return [];

    const endDate = new Date(series[series.length - 1].date);
    const cutoff = new Date(endDate);
    cutoff.setDate(cutoff.getDate() - days);

    return series.filter(point => new Date(point.date) >= cutoff);
}
// Fetch company metadata and the full price history for the ticker in the page URL.

async function loadStock() {
    try {
        const response = await fetch(`${API_URL}/stock/${symbol}/history`);

        if (!response.ok) {
            throw new Error("Stock history request failed");
        }

        const data = await response.json();

        document.getElementById("stockCompanyName").textContent =
            data.company_name || symbol;

        document.getElementById("stockLatestPrice").textContent =
            formatPrice(data.latest_price);

        const oneYear = document.getElementById("stockOneYearReturn");
        oneYear.textContent = signedPercent(data.one_year_return);
        oneYear.className =
            data.one_year_return >= 0 ? "positive-return" : "negative-return";

        fullSeries = data.series || [];
        drawChart(filterSeriesByDays(fullSeries, selectedRangeDays));
    } catch (error) {
        console.error(error);
        document.getElementById("stockChart").innerHTML =
            '<div class="loading">Historical price data is unavailable for this holding.</div>';
    }
}
// Render the selected price window as an SVG area/line chart with axes and hover details.

function drawChart(series) {
    const container = document.getElementById("stockChart");

    if (!series || series.length < 2) {
        container.innerHTML =
            '<div class="loading">Historical data unavailable for this range.</div>';
        return;
    }

    const width = 1100;
    const height = 440;
    const padding = { top: 32, right: 34, bottom: 58, left: 88 };

    const values = series.map(point => point.price);
    const rawMin = Math.min(...values);
    const rawMax = Math.max(...values);
    const range = Math.max(rawMax - rawMin, Math.max(rawMax * 0.02, 1));
    const minValue = rawMin - range * 0.10;
    const maxValue = rawMax + range * 0.10;

    const chartWidth = width - padding.left - padding.right;
    const chartHeight = height - padding.top - padding.bottom;

    const x = index =>
        padding.left + (index / (series.length - 1)) * chartWidth;

    const y = value =>
        padding.top +
        ((maxValue - value) / (maxValue - minValue)) * chartHeight;

    const linePoints = series
        .map((point, index) =>
            `${x(index).toFixed(2)},${y(point.price).toFixed(2)}`
        )
        .join(" ");

    const areaPoints = [
        `${x(0)},${padding.top + chartHeight}`,
        ...series.map((point, index) =>
            `${x(index).toFixed(2)},${y(point.price).toFixed(2)}`
        ),
        `${x(series.length - 1)},${padding.top + chartHeight}`
    ].join(" ");

    let gridMarkup = "";
    const yTicks = 5;

    for (let i = 0; i <= yTicks; i++) {
        const ratio = i / yTicks;
        const value = maxValue - ratio * (maxValue - minValue);
        const gridY = padding.top + ratio * chartHeight;

        gridMarkup += `
            <line
                x1="${padding.left}"
                x2="${width - padding.right}"
                y1="${gridY}"
                y2="${gridY}"
                class="stock-grid-line"
            />
            <text
                x="${padding.left - 16}"
                y="${gridY + 5}"
                text-anchor="end"
                class="stock-axis-label stock-price-axis-label"
            >
                $${value.toFixed(0)}
            </text>
        `;
    }

    let xAxisMarkup = "";
    const xTicks = Math.min(5, series.length - 1);

    for (let i = 0; i <= xTicks; i++) {
        const index = Math.round((i / xTicks) * (series.length - 1));
        const point = series[index];
        const tickX = x(index);
        const date = new Date(point.date);

        xAxisMarkup += `
            <line
                x1="${tickX}"
                x2="${tickX}"
                y1="${padding.top + chartHeight}"
                y2="${padding.top + chartHeight + 6}"
                class="stock-axis-tick"
            />
            <text
                x="${tickX}"
                y="${height - 20}"
                text-anchor="${i === 0 ? "start" : i === xTicks ? "end" : "middle"}"
                class="stock-axis-label"
            >
                ${date.toLocaleDateString("en-US", {
                    month: "short",
                    day: selectedRangeDays <= 90 ? "numeric" : undefined,
                    year: selectedRangeDays > 180 ? "numeric" : undefined
                })}
            </text>
        `;
    }

    container.innerHTML = `
        <div class="performance-chart-inner stock-chart-inner">
            <svg class="performance-svg stock-price-svg" viewBox="0 0 ${width} ${height}">
                <defs>
                    <linearGradient id="stockAreaGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stop-color="#786cff" stop-opacity="0.34" />
                        <stop offset="100%" stop-color="#786cff" stop-opacity="0.015" />
                    </linearGradient>
                    <filter id="stockLineGlow">
                        <feGaussianBlur stdDeviation="2.2" result="blur"/>
                        <feMerge>
                            <feMergeNode in="blur"/>
                            <feMergeNode in="SourceGraphic"/>
                        </feMerge>
                    </filter>
                </defs>

                ${gridMarkup}

                <line
                    x1="${padding.left}"
                    x2="${padding.left}"
                    y1="${padding.top}"
                    y2="${padding.top + chartHeight}"
                    class="stock-axis-line"
                />

                <line
                    x1="${padding.left}"
                    x2="${width - padding.right}"
                    y1="${padding.top + chartHeight}"
                    y2="${padding.top + chartHeight}"
                    class="stock-axis-line"
                />

                ${xAxisMarkup}

                <polygon points="${areaPoints}" fill="url(#stockAreaGradient)" />

                <polyline
                    points="${linePoints}"
                    class="performance-line stock-price-line"
                />

                <line
                    id="stockHoverLine"
                    class="performance-hover-line"
                    x1="0"
                    x2="0"
                    y1="${padding.top}"
                    y2="${padding.top + chartHeight}"
                />

                <circle
                    id="stockHoverDot"
                    class="performance-hover-dot"
                    cx="0"
                    cy="0"
                    r="5"
                />

                <rect
                    id="stockHoverArea"
                    x="${padding.left}"
                    y="${padding.top}"
                    width="${chartWidth}"
                    height="${chartHeight}"
                    fill="transparent"
                    style="cursor: crosshair;"
                />
            </svg>

            <div id="stockTooltip" class="performance-tooltip stock-price-tooltip">
                <span id="stockTooltipDate"></span>
                <strong id="stockTooltipPrice"></strong>
            </div>
        </div>
    `;

    const svg = container.querySelector(".performance-svg");
    const hoverArea = container.querySelector("#stockHoverArea");
    const hoverLine = container.querySelector("#stockHoverLine");
    const hoverDot = container.querySelector("#stockHoverDot");
    const tooltip = container.querySelector("#stockTooltip");
    const tooltipDate = container.querySelector("#stockTooltipDate");
    const tooltipPrice = container.querySelector("#stockTooltipPrice");

    function updateHover(event) {
        const rect = svg.getBoundingClientRect();
        const scaleX = width / rect.width;
        const pointerX = (event.clientX - rect.left) * scaleX;

        const clampedX = Math.max(
            padding.left,
            Math.min(pointerX, width - padding.right)
        );

        const ratio = (clampedX - padding.left) / chartWidth;
        const index = Math.round(ratio * (series.length - 1));
        const point = series[index];
        const pointX = x(index);
        const pointY = y(point.price);

        hoverLine.setAttribute("x1", pointX);
        hoverLine.setAttribute("x2", pointX);
        hoverLine.classList.add("visible");

        hoverDot.setAttribute("cx", pointX);
        hoverDot.setAttribute("cy", pointY);
        hoverDot.classList.add("visible");

        tooltipDate.textContent = new Date(point.date).toLocaleDateString(
            "en-US",
            { year: "numeric", month: "short", day: "numeric" }
        );
        tooltipPrice.textContent = formatPrice(point.price);

        const tooltipX = ((pointX / width) * rect.width);
        const tooltipY = ((pointY / height) * rect.height);

        tooltip.style.left = Math.min(tooltipX, rect.width - 120) + "px";
        tooltip.style.top = Math.max(tooltipY - 8, 8) + "px";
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

document.querySelectorAll("#stockRangePicker button").forEach(button => {
    button.addEventListener("click", () => {
        selectedRangeDays = Number(button.dataset.range);

        document
            .querySelectorAll("#stockRangePicker button")
            .forEach(item => item.classList.remove("active"));

        button.classList.add("active");

        drawChart(filterSeriesByDays(fullSeries, selectedRangeDays));
    });
});

loadStock();
