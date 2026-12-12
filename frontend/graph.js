/*
 * Neo4j relationship graph page.
 * The backend supplies graph-ready nodes and edges; this file positions them in SVG,
 * draws weighted relationships, highlights shared nodes, and provides hover details.
 */

const API_URL = "http://127.0.0.1:5000";

const leftSelect = document.getElementById("graphETF1");
const rightSelect = document.getElementById("graphETF2");
const generateButton = document.getElementById("generateGraph");
const svg = document.getElementById("relationshipGraph");
const loading = document.getElementById("graphLoading");
const tooltip = document.getElementById("graphTooltip");

const NS = "http://www.w3.org/2000/svg";

const ETF_COLORS = ["#5f7cff", "#a35cff"];

const SECTOR_COLORS = {
    "INFORMATION TECHNOLOGY": "#35d9c8",
    "HEALTHCARE": "#56c7ff",
    "FINANCIALS": "#8e74ff",
    "CONSUMER DISCRETIONARY": "#f6b84a",
    "CONSUMER STAPLES": "#ff6f85",
    "ENERGY": "#ff8c5c",
    "INDUSTRIALS": "#58d49f",
    "COMMUNICATION SERVICES": "#b76cff",
    "REAL ESTATE": "#df7cff",
    "UTILITIES": "#8ecb62",
    "MATERIALS": "#f38f5b"
};

let currentGraph = null;
let selectedNodeId = null;
// Format relationship weights as percentages.


function percent(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    return (Number(value) * 100).toFixed(2) + "%";
}
// Format ETF net assets for node tooltips.


function formatAUM(value) {
    if (value === null || value === undefined) {
        return "N/A";
    }

    if (value >= 1_000_000_000_000) {
        return "$" + (value / 1_000_000_000_000).toFixed(2) + "T";
    }

    if (value >= 1_000_000_000) {
        return "$" + (value / 1_000_000_000).toFixed(1) + "B";
    }

    return "$" + Number(value).toLocaleString();
}
// Convert stored labels into readable title case.


function titleCase(value) {
    return String(value || "")
        .toLowerCase()
        .replace(/\b\w/g, character => character.toUpperCase());
}
// Create an SVG element using the correct XML namespace.


function svgElement(tag, attrs = {}) {
    const element = document.createElementNS(NS, tag);

    Object.entries(attrs).forEach(([key, value]) => {
        element.setAttribute(key, value);
    });

    return element;
}
// Populate both graph selectors with the available ETF universe.


async function loadETFOptions() {
    const response = await fetch(`${API_URL}/etfs`);

    if (!response.ok) {
        throw new Error("Could not load ETF list");
    }

    const etfs = await response.json();

    [leftSelect, rightSelect].forEach(select => {
        select.innerHTML = etfs
            .map(etf => `<option value="${etf.symbol}">${etf.symbol}</option>`)
            .join("");
    });

    const symbols = etfs.map(etf => etf.symbol);

    leftSelect.value = symbols.includes("VOO") ? "VOO" : symbols[0];
    rightSelect.value = symbols.includes("QQQ")
        ? "QQQ"
        : (symbols[1] || symbols[0]);
}
// Assign stable screen coordinates to ETF, stock, and sector nodes.


function buildPositions(data) {
    const positions = {};
    const etfs = data.nodes.filter(node => node.type === "etf");
    const stocks = data.nodes.filter(node => node.type === "stock");
    const sectors = data.nodes.filter(node => node.type === "sector");

    if (etfs[0]) {
        positions[etfs[0].id] = { x: 135, y: 245 };
    }

    if (etfs[1]) {
        positions[etfs[1].id] = { x: 135, y: 455 };
    }

    const orderedStocks = [...stocks].sort((a, b) => {
        if (a.shared !== b.shared) {
            return a.shared ? -1 : 1;
        }

        const aWeight = Math.max(...Object.values(a.weights || { x: 0 }));
        const bWeight = Math.max(...Object.values(b.weights || { x: 0 }));

        return bWeight - aWeight;
    });

    const rows = Math.ceil(orderedStocks.length / 2);
    const startY = 95;
    const endY = 610;

    orderedStocks.forEach((node, index) => {
        const column = index % 2;
        const row = Math.floor(index / 2);

        const y = rows <= 1
            ? 350
            : startY + (row * (endY - startY)) / Math.max(rows - 1, 1);

        positions[node.id] = {
            x: column === 0 ? 505 : 675,
            y
        };
    });

    const orderedSectors = [...sectors].sort((a, b) => {
        const aWeight = Math.max(...Object.values(a.weights || { x: 0 }));
        const bWeight = Math.max(...Object.values(b.weights || { x: 0 }));

        return bWeight - aWeight;
    });

    const sectorStart = 120;
    const sectorEnd = 590;

    orderedSectors.forEach((node, index) => {
        const y = orderedSectors.length <= 1
            ? 350
            : sectorStart +
              (index * (sectorEnd - sectorStart)) /
              Math.max(orderedSectors.length - 1, 1);

        positions[node.id] = {
            x: 1040,
            y
        };
    });

    return positions;
}
// Create the SVG path connecting a source node to a target node.


function edgePath(start, end) {
    const dx = end.x - start.x;
    const bend = Math.min(Math.max(Math.abs(dx) * 0.34, 70), 180);

    return [
        "M", start.x, start.y,
        "C",
        start.x + bend, start.y,
        end.x - bend, end.y,
        end.x, end.y
    ].join(" ");
}
// Build tooltip rows showing each ETF's weight in a shared node.


function nodeWeightRows(node) {
    const weights = node.weights || {};

    return Object.entries(weights)
        .map(([symbol, weight]) => `
            <div class="graph-tooltip-row">
                <span>${symbol}</span>
                <strong>${percent(weight)}</strong>
            </div>
        `)
        .join("");
}
// Display contextual node information near the user's pointer.


function showTooltip(event, node) {
    let content = `<div class="graph-tooltip-title">${node.label}</div>`;

    if (node.type === "etf") {
        content += `
            <div class="graph-tooltip-subtitle">ETF</div>
            <div class="graph-tooltip-grid">
                <div>
                    <span>Fund Size</span>
                    <strong>${formatAUM(node.net_assets)}</strong>
                </div>
                <div>
                    <span>Expense Ratio</span>
                    <strong>${percent(node.expense_ratio)}</strong>
                </div>
                <div>
                    <span>Dividend Yield</span>
                    <strong>${percent(node.dividend_yield)}</strong>
                </div>
            </div>
        `;
    }

    if (node.type === "stock") {
        content += `
            <div class="graph-tooltip-subtitle">
                ${node.description || "Stock holding"}
            </div>
            ${node.shared ? '<div class="graph-tooltip-shared">Shared holding</div>' : ""}
            <div class="graph-tooltip-section">Portfolio weight</div>
            ${nodeWeightRows(node)}
        `;
    }

    if (node.type === "sector") {
        content += `
            <div class="graph-tooltip-subtitle">Sector exposure</div>
            <div class="graph-tooltip-section">Exposure by ETF</div>
            ${nodeWeightRows(node)}
        `;
    }

    tooltip.innerHTML = content;
    tooltip.classList.add("visible");

    const card = document.querySelector(".graph-stage-card").getBoundingClientRect();

    let left = event.clientX - card.left + 18;
    let top = event.clientY - card.top + 18;

    if (left + 260 > card.width) {
        left -= 280;
    }

    if (top + 190 > card.height) {
        top -= 205;
    }

    tooltip.style.left = left + "px";
    tooltip.style.top = top + "px";
}
// Hide the graph tooltip when the pointer leaves a node.


function hideTooltip() {
    tooltip.classList.remove("visible");
}
// Dim unrelated nodes/edges so a selected node's relationships are easier to inspect.


function setHighlight(nodeId) {
    selectedNodeId = selectedNodeId === nodeId ? null : nodeId;

    const connected = new Set();

    if (selectedNodeId) {
        connected.add(selectedNodeId);

        currentGraph.edges.forEach(edge => {
            if (edge.source === selectedNodeId) {
                connected.add(edge.target);
            }

            if (edge.target === selectedNodeId) {
                connected.add(edge.source);
            }
        });
    }

    svg.querySelectorAll("[data-node-id]").forEach(element => {
        const id = element.dataset.nodeId;

        element.classList.toggle(
            "graph-dimmed",
            Boolean(selectedNodeId) && !connected.has(id)
        );
    });

    svg.querySelectorAll("[data-edge-source]").forEach(element => {
        const source = element.dataset.edgeSource;
        const target = element.dataset.edgeTarget;

        const active = !selectedNodeId ||
            source === selectedNodeId ||
            target === selectedNodeId;

        element.classList.toggle("graph-dimmed", !active);
        element.classList.toggle(
            "graph-edge-active",
            Boolean(selectedNodeId) && active
        );
    });
}
// Draw a compact two-line label inside or beside an SVG node.


function addTwoLineLabel(group, text, className, y = -2) {
    const words = titleCase(text).split(" ");
    const midpoint = Math.ceil(words.length / 2);

    const lines = words.length > 2
        ? [
            words.slice(0, midpoint).join(" "),
            words.slice(midpoint).join(" ")
        ]
        : [words.join(" ")];

    const label = svgElement("text", {
        "text-anchor": "middle",
        class: className
    });

    lines.forEach((line, index) => {
        const tspan = svgElement("tspan", {
            x: "0",
            y: String(y + index * 12)
        });

        tspan.textContent = line;
        label.appendChild(tspan);
    });

    group.appendChild(label);
}
// Render all nodes, edges, legends, labels, and interaction states from API graph data.


function renderGraph(data) {
    currentGraph = data;
    selectedNodeId = null;
    svg.innerHTML = "";

    const positions = buildPositions(data);
    const nodeMap = new Map(data.nodes.map(node => [node.id, node]));

    const defs = svgElement("defs");

    const glow = svgElement("filter", {
        id: "graphGlow",
        x: "-70%",
        y: "-70%",
        width: "240%",
        height: "240%"
    });

    glow.appendChild(svgElement("feGaussianBlur", {
        stdDeviation: "7",
        result: "coloredBlur"
    }));

    const merge = svgElement("feMerge");
    merge.appendChild(svgElement("feMergeNode", { in: "coloredBlur" }));
    merge.appendChild(svgElement("feMergeNode", { in: "SourceGraphic" }));
    glow.appendChild(merge);
    defs.appendChild(glow);
    svg.appendChild(defs);

    const edgeLayer = svgElement("g", { class: "graph-edge-layer" });

    data.edges.forEach(edge => {
        const start = positions[edge.source];
        const end = positions[edge.target];

        if (!start || !end) {
            return;
        }

        const sourceNode = nodeMap.get(edge.source);
        const targetNode = nodeMap.get(edge.target);

        let stroke = "rgba(100,130,255,0.44)";

        if (edge.type === "holding" && sourceNode) {
            const etfIndex = data.symbols.indexOf(sourceNode.label);
            stroke = ETF_COLORS[Math.max(0, etfIndex)] + "88";
        }

        if (edge.type === "sector" && targetNode) {
            stroke = (SECTOR_COLORS[targetNode.label] || "#ffb85c") + "88";
        }

        const path = svgElement("path", {
            d: edgePath(start, end),
            class: `graph-edge graph-edge-${edge.type}`,
            stroke,
            "stroke-width": Math.max(
                1.2,
                Math.min(4.5, 1.15 + (edge.weight || 0) * 18)
            ),
            "data-edge-source": edge.source,
            "data-edge-target": edge.target
        });

        path.addEventListener("mouseenter", event => {
            tooltip.innerHTML = `
                <div class="graph-tooltip-title">${edge.label}</div>
                <div class="graph-tooltip-subtitle">
                    Weight: ${percent(edge.weight)}
                </div>
            `;

            tooltip.classList.add("visible");

            const card = document.querySelector(".graph-stage-card").getBoundingClientRect();
            tooltip.style.left = (event.clientX - card.left + 16) + "px";
            tooltip.style.top = (event.clientY - card.top + 16) + "px";
        });

        path.addEventListener("mouseleave", hideTooltip);
        edgeLayer.appendChild(path);
    });

    svg.appendChild(edgeLayer);

    const nodeLayer = svgElement("g", { class: "graph-node-layer" });

    data.nodes.forEach(node => {
        const position = positions[node.id];

        if (!position) {
            return;
        }

        const classNames = [
            "graph-node",
            `graph-node-${node.type}`
        ];

        if (node.shared) {
            classNames.push("graph-node-shared");
        }

        if (node.type === "etf") {
            classNames.push(
                node.label === data.symbols[0]
                    ? "graph-etf-one"
                    : "graph-etf-two"
            );
        }

        const group = svgElement("g", {
            class: classNames.join(" "),
            transform: `translate(${position.x} ${position.y})`,
            "data-node-id": node.id
        });

        if (node.type === "etf") {
            group.appendChild(svgElement("circle", {
                r: "55",
                class: "graph-node-halo"
            }));

            group.appendChild(svgElement("circle", {
                r: "47",
                class: "graph-node-shape"
            }));

            const label = svgElement("text", {
                "text-anchor": "middle",
                y: "3",
                class: "graph-etf-label"
            });

            label.textContent = node.label;
            group.appendChild(label);

            const sublabel = svgElement("text", {
                "text-anchor": "middle",
                y: "22",
                class: "graph-etf-sublabel"
            });

            sublabel.textContent = "ETF";
            group.appendChild(sublabel);

        } else if (node.type === "stock") {
            group.appendChild(svgElement("circle", {
                r: node.shared ? "34" : "30",
                class: "graph-node-halo"
            }));

            group.appendChild(svgElement("circle", {
                r: node.shared ? "28" : "25",
                class: "graph-node-shape"
            }));

            const image = svgElement("image", {
                href: `https://logoapi.sh/ticker/${encodeURIComponent(node.label)}.svg`,
                x: node.shared ? "-14" : "-12",
                y: node.shared ? "-14" : "-12",
                width: node.shared ? "28" : "24",
                height: node.shared ? "28" : "24",
                class: "graph-stock-logo"
            });

            group.appendChild(image);

            const label = svgElement("text", {
                "text-anchor": "middle",
                y: node.shared ? "45" : "41",
                class: "graph-node-label"
            });

            label.textContent = node.label;
            group.appendChild(label);

        } else {
            const color = SECTOR_COLORS[node.label] || "#ffb85c";

            group.style.setProperty("--sector-color", color);

            group.appendChild(svgElement("circle", {
                r: "43",
                class: "graph-node-halo"
            }));

            group.appendChild(svgElement("circle", {
                r: "37",
                class: "graph-node-shape"
            }));

            addTwoLineLabel(
                group,
                node.label,
                "graph-sector-label",
                node.label.split(" ").length > 2 ? -5 : 4
            );
        }

        group.addEventListener("mouseenter", event => {
            showTooltip(event, node);
        });

        group.addEventListener("mousemove", event => {
            showTooltip(event, node);
        });

        group.addEventListener("mouseleave", hideTooltip);

        group.addEventListener("click", event => {
            event.stopPropagation();
            setHighlight(node.id);
        });

        nodeLayer.appendChild(group);
    });

    svg.appendChild(nodeLayer);

    svg.addEventListener("click", () => {
        if (selectedNodeId) {
            setHighlight(selectedNodeId);
        }
    });

    loading.classList.add("hidden");
    svg.classList.remove("hidden");
}
// Request Neo4j relationship data for the selected ETF pair and trigger rendering.


async function generateGraph() {
    const left = leftSelect.value;
    const right = rightSelect.value;

    if (!left || !right || left === right) {
        loading.textContent = "Choose two different ETFs.";
        loading.classList.remove("hidden");
        svg.classList.add("hidden");
        return;
    }

    generateButton.disabled = true;
    loading.textContent = "Building Neo4j relationship graph...";
    loading.classList.remove("hidden");
    svg.classList.add("hidden");

    try {
        const response = await fetch(
            `${API_URL}/graph/${encodeURIComponent(left)}/${encodeURIComponent(right)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Graph request failed");
        }

        renderGraph(data);

        const url = new URL(window.location.href);
        url.searchParams.set("etf1", left);
        url.searchParams.set("etf2", right);
        history.replaceState({}, "", url);

    } catch (error) {
        console.error(error);

        loading.textContent =
            error.message ||
            "Unable to load the graph. Make sure Neo4j is running and loaded.";

        loading.classList.remove("hidden");
        svg.classList.add("hidden");

    } finally {
        generateButton.disabled = false;
    }
}


generateButton.addEventListener("click", generateGraph);


(async function initialize() {
    try {
        await loadETFOptions();

        const params = new URLSearchParams(window.location.search);
        const left = params.get("etf1");
        const right = params.get("etf2");

        if (left && [...leftSelect.options].some(option => option.value === left)) {
            leftSelect.value = left;
        }

        if (right && [...rightSelect.options].some(option => option.value === right)) {
            rightSelect.value = right;
        }

        if (
            leftSelect.value &&
            rightSelect.value &&
            leftSelect.value !== rightSelect.value
        ) {
            generateGraph();
        }

    } catch (error) {
        console.error(error);
        loading.textContent =
            "Unable to load ETF options. Make sure Flask is running.";
    }
})();
