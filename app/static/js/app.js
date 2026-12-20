const MAX_BYTES = 5 * 1024 * 1024;

const INK = "#16231F";
const MUTED = "#55655E";
const LINE = "#D3DAD1";
const ACCENT = "#0B6E75";
const GROUND = "#F2F4EF";

// One colour per category, used in both the donut and the list
const CATEGORY_COLORS = {
  Rent: "#0B6E75",
  Shopping: "#B7790B",
  Groceries: "#3F7D4E",
  Food: "#C2603A",
  Bills: "#4B5D9E",
  Travel: "#2D8FA6",
  Healthcare: "#A8362A",
  Entertainment: "#8A5A9E",
  Education: "#6B8E23",
  Other: "#7A8B82",
  Unsorted: "#B9C1BB",
};
const FALLBACK_COLOR = "#7A8B82";

const views = {
  intro: document.getElementById("intro"),
  loading: document.getElementById("loading"),
  result: document.getElementById("result"),
};
const upload = document.getElementById("upload");
const fileInput = document.getElementById("file-input");
const errorBox = document.getElementById("error");
const reduceMotion = window.matchMedia(
  "(prefers-reduced-motion: reduce)",
).matches;

let trendChart = null;
let categoryChart = null;

// ---------- Small helpers ----------

function setView(name) {
  for (const [key, element] of Object.entries(views)) {
    element.hidden = key !== name;
  }
}

function setText(id, text) {
  document.getElementById(id).textContent = text;
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function clearError() {
  errorBox.textContent = "";
  errorBox.hidden = true;
}

function formatDate(isoDate) {
  // "2026-03-14" -> "14 Mar 2026" (built from parts so time zones cannot shift the day)
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function formatRupees(value) {
  // 867949 -> "₹8,67,949" (Indian digit grouping)
  return "₹" + Math.abs(Math.round(value)).toLocaleString("en-IN");
}

function formatSigned(value) {
  return (value < 0 ? "−" : "") + formatRupees(value);
}

function compactRupees(value) {
  // Short labels for the chart axis: 55000 -> "₹55k", 150000 -> "₹1.5L"
  const abs = Math.abs(value);
  if (abs >= 100000) return "₹" + parseFloat((abs / 100000).toFixed(1)) + "L";
  if (abs >= 1000) return "₹" + Math.round(abs / 1000) + "k";
  return "₹" + abs;
}

function monthLabel(isoMonth, long = false) {
  // "2025-12" -> "Dec ’25"  (or "December 2025" when long)
  const [year, month] = isoMonth.split("-").map(Number);
  const date = new Date(year, month - 1, 1);
  if (long)
    return date.toLocaleDateString("en-IN", { month: "long", year: "numeric" });
  return (
    date.toLocaleDateString("en-IN", { month: "short" }) +
    " ’" +
    String(year).slice(2)
  );
}

// ---------- Upload flow ----------

function checkFile(file) {
  if (!file.name.toLowerCase().endsWith(".csv")) {
    return "Only .csv files are supported. Export your statement as CSV and try again.";
  }
  if (file.size > MAX_BYTES) {
    return "That file is over 5 MB. Try exporting a shorter date range.";
  }
  return null;
}

async function analyse(file) {
  clearError();

  const problem = checkFile(file);
  if (problem) {
    showError(problem);
    errorBox.setAttribute("tabindex", "-1");
    errorBox.focus();
    return;
  }

  setView("loading");
  const body = new FormData();
  body.append("file", file);

  try {
    const response = await fetch("/api/upload", { method: "POST", body });
    const data = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(
        (data && data.error) || "Something went wrong. Please try again.",
      );
    }
    renderResult(data);
  } catch (error) {
    setView("intro");
    if (error instanceof TypeError) {
      // fetch() throws a TypeError when the server cannot be reached at all
      showError(
        "Could not reach the server. Check your connection and try again.",
      );
    } else {
      showError(error.message);
    }
    errorBox.setAttribute("tabindex", "-1");
    errorBox.focus();
  } finally {
    fileInput.value = ""; // lets the same file be chosen again
  }
}

// ---------- Rendering the results ----------

function renderResult(data) {
  const summary = data.analytics.summary;

  // Show the screen first: charts cannot measure themselves inside a hidden element
  setView("result");

  setText(
    "result-meta",
    `${summary.transaction_count} transactions · ` +
      `${formatDate(summary.date_from)} to ${formatDate(summary.date_to)}`,
  );
  renderForecastText(data.forecast, data.forecast_note);
  renderTrendChart(data.analytics.monthly, data.forecast);
  renderMonthsTable(data.analytics.monthly);
  renderFigures(summary);
  renderCategories(data.analytics.categories);
  renderUnusual(data.anomalies);
  renderReview(data.review_groups);
  renderMethod(data);

  document.getElementById("result-title").focus();
}

function renderForecastText(forecast, note) {
  const figure = document.getElementById("forecast-figure");

  if (!forecast) {
    setText("forecast-heading", "Next month's spending");
    setText("forecast-figure", "Not enough history for a forecast");
    figure.classList.add("hero__figure--empty");
    setText(
      "forecast-explain",
      note || "Upload a statement that covers more months.",
    );
    return;
  }

  figure.classList.remove("hero__figure--empty");
  setText(
    "forecast-heading",
    `Expected spending in ${monthLabel(forecast.next_month, true)}`,
  );
  setText("forecast-figure", formatRupees(forecast.predicted));

  const method =
    forecast.method === "SARIMA"
      ? "a SARIMA time-series model"
      : "the average of your last three months";
  setText(
    "forecast-explain",
    `Worked out with ${method}. When tested on your earlier months, this approach was ` +
      `off by about ${formatRupees(forecast.typical_error)} on average, so expect roughly ` +
      `${formatRupees(forecast.lower)} to ${formatRupees(forecast.upper)}.`,
  );
}

function renderTrendChart(monthly, forecast) {
  if (trendChart) trendChart.destroy();
  if (typeof Chart === "undefined") return; // chart library did not load; the numbers still show

  Chart.defaults.font.family = '"IBM Plex Sans", system-ui, sans-serif';
  Chart.defaults.color = MUTED;

  const labels = monthly.map((m) => monthLabel(m.month));
  const spent = monthly.map((m) => m.expenses);
  const empty = spent.map(() => null);

  const datasets = [
    {
      type: "line",
      label: "Spent",
      data: [...spent],
      borderColor: INK,
      backgroundColor: INK,
      borderWidth: 2.5,
      pointRadius: 3.5,
      tension: 0,
      order: 1,
    },
  ];

  if (forecast) {
    labels.push(monthLabel(forecast.next_month));
    datasets[0].data.push(null);

    // Dashed line from the last real month to the forecast, ending in a hollow dot
    datasets.push({
      type: "line",
      label: "Forecast",
      data: [
        ...empty.slice(0, -1),
        spent[spent.length - 1],
        forecast.predicted,
      ],
      borderColor: ACCENT,
      borderDash: [6, 5],
      borderWidth: 2.5,
      pointRadius: [...empty.slice(0, -1).map(() => 0), 0, 7],
      pointBackgroundColor: GROUND,
      pointBorderColor: ACCENT,
      pointBorderWidth: 3,
      order: 0,
    });

    // A soft band showing the likely range around the forecast
    datasets.push({
      type: "bar",
      label: "Likely range",
      data: [...empty, [forecast.lower, forecast.upper]],
      backgroundColor: "rgba(11, 110, 117, 0.18)",
      barThickness: 22,
      borderRadius: 4,
      order: 2,
    });
  }

  const summary = forecast
    ? `Monthly spending from ${labels[0]} to ${labels[labels.length - 2]}, with a forecast of ` +
      `${formatRupees(forecast.predicted)} for ${monthLabel(forecast.next_month, true)}.`
    : `Monthly spending from ${labels[0]} to ${labels[labels.length - 1]}.`;
  document.getElementById("trend-chart").setAttribute("aria-label", summary);

  trendChart = new Chart(document.getElementById("trend-chart"), {
    type: "bar",
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: reduceMotion ? false : { duration: 600 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label(context) {
              if (Array.isArray(context.raw)) {
                return `${context.dataset.label}: ${formatRupees(context.raw[0])} to ${formatRupees(context.raw[1])}`;
              }
              return `${context.dataset.label}: ${formatRupees(context.parsed.y)}`;
            },
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { maxRotation: 0, autoSkip: true },
        },
        y: {
          beginAtZero: true,
          grid: { color: LINE },
          border: { display: false },
          ticks: { callback: (value) => compactRupees(value) },
        },
      },
    },
  });
}

function renderMonthsTable(monthly) {
  const body = document.querySelector("#months-table tbody");
  body.replaceChildren();

  for (const m of monthly) {
    const row = document.createElement("tr");
    const saved = document.createElement("td");
    saved.className = "num";
    saved.textContent = formatSigned(m.savings);

    const change = document.createElement("td");
    change.className = "num";
    change.textContent =
      m.expense_change_pct === null
        ? "–"
        : (m.expense_change_pct > 0
            ? "+"
            : m.expense_change_pct < 0
              ? "−"
              : "") +
          Math.abs(m.expense_change_pct) +
          "%";

    const cells = [
      monthLabel(m.month),
      formatRupees(m.income),
      formatRupees(m.expenses),
    ];
    cells.forEach((text, index) => {
      const cell = document.createElement("td");
      if (index > 0) cell.className = "num";
      cell.textContent = text;
      row.append(cell);
    });
    row.append(saved, change);
    body.append(row);
  }
}

function renderFigures(summary) {
  const saved = summary.savings;
  setText("fig-income", formatRupees(summary.total_income));
  setText("fig-expenses", formatRupees(summary.total_expenses));
  setText("fig-average", formatRupees(summary.average_expense));

  setText("fig-saved-label", saved >= 0 ? "Saved" : "Overspent by");
  setText("fig-saved", formatRupees(saved));
  const savedValue = document.getElementById("fig-saved");
  savedValue.classList.toggle("is-positive", saved >= 0);
  savedValue.classList.toggle("is-negative", saved < 0);

  if (summary.savings_rate === null) {
    setText("fig-saved-note", "");
  } else if (saved >= 0) {
    setText("fig-saved-note", `${summary.savings_rate}% of the money in`);
  } else {
    setText(
      "fig-saved-note",
      `${Math.abs(summary.savings_rate)}% more than came in`,
    );
  }
}

function renderCategories(categories) {
  const list = document.getElementById("category-list");
  list.replaceChildren();
  if (categoryChart) categoryChart.destroy();

  const total = categories.reduce((sum, c) => sum + c.amount, 0);
  setText("donut-total", formatRupees(total));

  if (categories.length === 0) {
    const item = document.createElement("li");
    item.className = "cat cat--empty";
    item.textContent = "No expenses were found in this statement.";
    list.append(item);
    return;
  }

  for (const c of categories) {
    const color = CATEGORY_COLORS[c.category] || FALLBACK_COLOR;

    const swatch = document.createElement("span");
    swatch.className = "cat__swatch";
    swatch.style.background = color;

    const name = document.createElement("span");
    name.className = "cat__name";
    name.textContent = c.category;

    const amount = document.createElement("span");
    amount.className = "cat__amount";
    amount.textContent = formatRupees(c.amount);

    const share = document.createElement("span");
    share.className = "cat__share";
    share.textContent = `${c.share_pct}%`;

    const row = document.createElement("div");
    row.className = "cat__row";
    row.append(swatch, name, amount, share);

    const fill = document.createElement("div");
    fill.className = "cat__fill";
    fill.style.width = `${c.share_pct}%`;
    fill.style.background = color;
    const track = document.createElement("div");
    track.className = "cat__track";
    track.append(fill);

    const item = document.createElement("li");
    item.className = "cat";
    item.append(row, track);
    list.append(item);
  }

  if (typeof Chart === "undefined") return;

  categoryChart = new Chart(document.getElementById("category-chart"), {
    type: "doughnut",
    data: {
      labels: categories.map((c) => c.category),
      datasets: [
        {
          data: categories.map((c) => c.amount),
          backgroundColor: categories.map(
            (c) => CATEGORY_COLORS[c.category] || FALLBACK_COLOR,
          ),
          borderColor: GROUND,
          borderWidth: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "66%",
      animation: reduceMotion ? false : { duration: 600 },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) =>
              `${context.label}: ${formatRupees(context.parsed)}`,
          },
        },
      },
    },
  });
}

// ---------- Events ----------

fileInput.addEventListener("change", () => {
  if (fileInput.files.length > 0) analyse(fileInput.files[0]);
});

upload.addEventListener("dragover", (event) => {
  event.preventDefault();
  upload.classList.add("is-dragging");
});
upload.addEventListener("dragleave", () =>
  upload.classList.remove("is-dragging"),
);
upload.addEventListener("drop", (event) => {
  event.preventDefault();
  upload.classList.remove("is-dragging");
  if (event.dataTransfer.files.length > 0) analyse(event.dataTransfer.files[0]);
});

// A file dropped outside the panel should not make the browser open it
window.addEventListener("dragover", (event) => event.preventDefault());
window.addEventListener("drop", (event) => event.preventDefault());

document.getElementById("reset-button").addEventListener("click", () => {
  clearError();
  setView("intro");
  fileInput.focus();
});

// ---------- Unusual charges, payments to check, and how the file was read ----------

function addRow(body, cells) {
  // Each cell is { text, className, title }. textContent keeps bank text from running as code.
  const row = document.createElement("tr");
  for (const cell of cells) {
    const td = document.createElement("td");
    td.textContent = cell.text;
    if (cell.className) td.className = cell.className;
    if (cell.title) td.title = cell.title;
    row.append(td);
  }
  body.append(row);
}

function renderUnusual(anomalies) {
  const body = document.querySelector("#unusual-table tbody");
  const wrap = document.getElementById("unusual-wrap");
  body.replaceChildren();

  if (anomalies.length === 0) {
    wrap.hidden = true;
    setText(
      "unusual-intro",
      "Nothing stands out. Your spending looks consistent.",
    );
    return;
  }

  wrap.hidden = false;
  const count = anomalies.length;
  setText(
    "unusual-intro",
    `${count} ${count === 1 ? "charge looks" : "charges look"} much bigger than usual. ` +
      "Unusual does not mean wrong: a new laptop is unusual, not suspicious.",
  );

  for (const a of anomalies) {
    const strong = a.flagged_by === "both";
    addRow(body, [
      { text: formatDate(a.date) },
      { text: a.payee, title: a.description },
      { text: formatRupees(a.amount), className: "num" },
      { text: a.reason.replace(/^₹[\d,]+ is /, "") }, // the amount already has its own column
      {
        text: strong ? "Both checks agree" : "One check flagged it",
        className: strong ? "signal signal--strong" : "signal",
      },
    ]);
  }
}

function renderPayeeTable(tableId, boxId, summary) {
  const box = document.getElementById(boxId);
  const body = document.querySelector(`#${tableId} tbody`);
  body.replaceChildren();

  box.hidden = summary.payments === 0;
  if (summary.payments === 0) return;

  for (const p of summary.payees) {
    addRow(body, [
      { text: p.payee },
      { text: String(p.times), className: "num" },
      { text: formatRupees(p.total), className: "num" },
    ]);
  }
  if (summary.more_payees > 0) {
    addRow(body, [
      { text: `and ${summary.more_payees} more`, className: "muted" },
      { text: "", className: "num" },
      { text: formatRupees(summary.more_total), className: "num muted" },
    ]);
  }
}

function renderReview(groups) {
  const section = document.getElementById("review");
  section.hidden = groups.count === 0;
  if (groups.count === 0) return;

  setText(
    "review-intro",
    `Khata only sorts a payment when it is fairly sure. ` +
      `${groups.count} ${groups.count === 1 ? "payment was" : "payments were"} left unsorted ` +
      "instead of guessed. Here is who they went to. Names come from your bank's record of " +
      "each UPI payment, so they may be shortened.",
  );
  renderPayeeTable("review-paid", "review-paid-box", groups.paid);
  renderPayeeTable("review-received", "review-received-box", groups.received);
}

function renderMethod(data) {
  const { cleaning, categorization, forecast } = data;
  const lines = [];

  let read = `Read ${cleaning.total_rows_after_cleaning} transactions.`;
  if (cleaning.rows_dropped > 0) {
    read +=
      ` ${cleaning.rows_dropped} rows were set aside because they had no usable date or ` +
      "amount, were duplicates, or moved no money.";
  }
  lines.push(read);

  let sorting = `${categorization.by_rules} were sorted by keyword rules, for example "swiggy" means Food.`;
  if (categorization.by_model > 0) {
    sorting +=
      ` ${categorization.by_model} went to a small machine-learning model, and ` +
      `${categorization.needs_review} of those were not certain enough, so they were left unsorted.`;
  }
  lines.push(sorting);

  lines.push(
    "Unusual charges are found two ways: a statistics check against your usual spending in the " +
      "same category, and an Isolation Forest model that looks at amount and category together. " +
      "When both agree, the signal is stronger.",
  );

  if (forecast) {
    const method =
      forecast.method === "SARIMA"
        ? "a SARIMA time-series model"
        : "the average of your last three months";
    lines.push(
      `The forecast tries two methods on your earlier months and keeps the closer one. Here that was ${method}.`,
    );
  } else {
    lines.push("A forecast needs at least four months of transactions.");
  }

  lines.push(
    "Your file was deleted from the server as soon as this analysis finished. Nothing is stored.",
  );

  const list = document.getElementById("method-list");
  list.replaceChildren();
  for (const line of lines) {
    const item = document.createElement("li");
    item.textContent = line;
    list.append(item);
  }
}
