// Between the Pages: vanilla JS single-page app.
// All API data is inserted with textContent or element properties, never innerHTML,
// so book descriptions and user notes can't inject markup.

const view = document.getElementById("view");

// Minimum time the loader stays up, so fast responses still get the full brew.
const MIN_BREW_MS = 2500;

// Static markup only, never user data, so setting it with innerHTML is safe here.
const COFFEE_LOADER_HTML = `
<div class="loader-wrap">
  <div class="coffee-loader" role="status" aria-live="polite">
    <svg viewBox="0 -30 200 260" aria-hidden="true">
      <defs>
        <clipPath id="cup-clip">
          <path d="M52 70 L66 200 Q100 212 134 200 L148 70 Z"/>
        </clipPath>
      </defs>
      <g class="steam">
        <path d="M86 14 C80 6 92 2 86 -6"/>
        <path d="M100 14 C94 6 106 2 100 -6"/>
        <path d="M114 14 C108 6 120 2 114 -6"/>
      </g>
      <path class="cup-body" d="M52 70 L66 200 Q100 212 134 200 L148 70 Z"/>
      <g clip-path="url(#cup-clip)">
        <g class="level">
          <g transform="translate(0,70)">
            <g class="wave">
              <path class="coffee-top" d="M-100 -3 Q-75 -11 -50 -3 T0 -3 T50 -3 T100 -3 T150 -3 T200 -3 T250 -3 T300 -3 V160 H-100 Z" opacity=".55"/>
              <path class="coffee-fill" d="M-100 0 Q-75 -8 -50 0 T0 0 T50 0 T100 0 T150 0 T200 0 T250 0 T300 0 V160 H-100 Z"/>
            </g>
          </g>
        </g>
      </g>
      <path class="sleeve" d="M55 100 Q100 110 145 100 L137 175 Q100 185 63 175 Z"/>
      <path class="heart" d="M100 154 C83 141 85 126 94 126 C98 126 100 129 100 131 C100 129 102 126 106 126 C115 126 117 141 100 154 Z"/>
      <g class="lid">
        <ellipse class="lid-rim" cx="100" cy="64" rx="56" ry="12"/>
        <path class="lid-dome" d="M55 34 L47 64 Q100 80 153 64 L145 34 Z"/>
        <path class="lid-lip" d="M47 64 Q100 80 153 64"/>
        <ellipse class="lid-top" cx="100" cy="34" rx="45" ry="11"/>
        <ellipse class="lid-well" cx="100" cy="35" rx="34" ry="7.5"/>
      </g>
    </svg>
    <div class="label">Brewing a search&hellip;</div>
  </div>
</div>`;

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "onclick") node.addEventListener("click", value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === undefined || child === null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return response.json();
}

function setView(...nodes) {
  view.replaceChildren(...nodes);
  view.focus?.();
}

function loading(text = "Loading...") {
  setView(el("p", { class: "muted" }, text));
}

function showError(error) {
  setView(el("div", { class: "notice error", role: "alert" }, error.message));
}

function meter(label, value) {
  return el("div", { class: "meter" },
    el("span", {}, label),
    el("div", { class: "meter-bar" },
      el("div", { class: "meter-fill", style: `width: ${(value / 5) * 100}%` })),
    el("span", {}, `${value}/5`),
  );
}

function bookCard(book) {
  const link = el("a", { class: "card-link", href: `#/book/${encodeURIComponent(book.volume_id)}` },
    el("div", { class: "card" },
      book.thumbnail ? el("img", { src: book.thumbnail, alt: "", loading: "lazy" }) : null,
      el("div", { class: "card-title" }, book.title),
      el("div", { class: "muted" }, book.authors.join(", ") || "Unknown author"),
      book.published_year ? el("div", { class: "muted" }, book.published_year) : null,
    ),
  );
  return link;
}

// ---------- Search ----------

function renderSearch(initialQuery = "") {
  const input = el("input", {
    type: "search", name: "q", placeholder: "Search by title or author",
    required: true, minLength: 2, value: initialQuery, "aria-label": "Book title or author",
  });
  const results = el("div", { class: "grid", id: "results" });
  const form = el("form", { class: "search-form", onsubmit: async (event) => {
    event.preventDefault();
    const q = input.value.trim();
    if (q.length < 2) return;
    history.replaceState(null, "", `#/search?q=${encodeURIComponent(q)}`);
    results.innerHTML = COFFEE_LOADER_HTML;
    try {
      const started = Date.now();
      const books = await api(`/api/books/search?q=${encodeURIComponent(q)}`);
      const remaining = MIN_BREW_MS - (Date.now() - started);
      if (remaining > 0) await new Promise((resolve) => setTimeout(resolve, remaining));
      results.replaceChildren(...(books.length
        ? books.map(bookCard)
        : [el("p", { class: "muted" }, "No books found. Try another title.")]));
    } catch (error) {
      results.replaceChildren(el("div", { class: "notice error" }, error.message));
    }
  } }, input, el("button", { type: "submit" }, "Find my sip"));

  setView(
    el("h1", {}, "Discover a book, find its sip"),
    el("p", { class: "muted" }, "Search for a book. We'll read its story and suggest a Starbucks-style drink to go with it."),
    form,
    results,
  );
  if (initialQuery) form.requestSubmit();
}

// ---------- Pairing ----------

function recommendationCard(rec, bookTitle, volumeId) {
  const bev = rec.beverage;
  const shareStatus = el("div", { "aria-live": "polite" });
  const shareButton = el("button", { class: "secondary", type: "button", onclick: async () => {
    shareButton.disabled = true;
    shareStatus.replaceChildren(el("span", { class: "muted" }, "Saving..."));
    try {
      const share = await api("/api/shares", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ volume_id: volumeId, beverage_id: bev.id, note: "" }),
      });
      const link = `${location.origin}${location.pathname}#/share/${share.id}`;
      shareStatus.replaceChildren(el("div", { class: "share-box" },
        el("strong", {}, "Share link: "), link));
    } catch (error) {
      shareStatus.replaceChildren(el("div", { class: "notice error" }, error.message));
      shareButton.disabled = false;
    }
  } }, "Share this pairing");

  const isCustom = bev.kind === "custom";
  return el("article", { class: "card drink" },
    el("div", { class: "drink-header" },
      el("h3", {}, bev.name),
      isCustom
        ? el("span", { class: "badge badge-custom" }, "Custom · ask your barista")
        : el("span", { class: "badge" }, bev.temperature, bev.seasonal ? " · seasonal" : ""),
    ),
    isCustom
      ? el("p", { class: "muted" }, `Built from ${bev.based_on}. Ask for: ${bev.customizations.join(", ")}.`)
      : null,
    el("p", { class: "perfect-sip" }, rec.explanation),
    rec.shared_moods.length
      ? el("div", { class: "chips", "aria-label": "Shared moods" },
          rec.shared_moods.map((m) => el("span", { class: "chip" }, m)))
      : null,
    meter("Sweetness", bev.sweetness),
    meter("Intensity", bev.intensity),
    el("details", {},
      el("summary", {}, "Ingredients and flavor"),
      el("p", {}, bev.description),
      el("p", {}, el("strong", {}, "Ingredients: "), bev.ingredients.join(", ")),
      el("p", {}, el("strong", {}, "Flavors: "), bev.flavors.join(", ")),
    ),
    el("div", {}, shareButton),
    shareStatus,
  );
}

async function renderPairing(volumeId) {
  loading("Reading the book and finding your sip...");
  try {
    const data = await api(`/api/pairings/${encodeURIComponent(volumeId)}`);
    const { book, analysis, recommendations } = data;
    const sourceNote = analysis.source === "ai"
      ? "Moods read by AI"
      : "Moods matched by rules (no AI key configured)";
    const hasCustom = recommendations.some((rec) => rec.beverage.kind === "custom");
    const customNote = hasCustom
      ? el("p", { class: "notice", style: "margin-top: 12px" },
          "Custom drinks are our suggestions, built from menu drinks with modifiers you can ask for. They are not official Starbucks menu items.")
      : null;

    setView(
      el("a", { href: "#/search", class: "muted" }, "← Back to search"),
      el("section", {},
        el("h1", {}, book.title),
        el("p", { class: "muted" }, book.authors.join(", ")),
        el("div", { class: "chips" }, analysis.moods.map((m) => el("span", { class: "chip" }, m))),
        el("p", { class: "muted", style: "margin-top: 8px; font-size: 0.85rem" }, sourceNote),
      ),
      el("section", {},
        el("h2", {}, "Recommended sips"),
        customNote,
        el("div", { class: "grid", style: "margin-top: 12px" },
          recommendations.map((rec) => recommendationCard(rec, book.title, volumeId))),
      ),
    );
  } catch (error) {
    showError(error);
  }
}

// ---------- Shared pairing ----------

async function renderShare(shareId) {
  loading("Loading shared pairing...");
  try {
    const share = await api(`/api/shares/${encodeURIComponent(shareId)}`);
    setView(
      el("section", {},
        el("h1", {}, share.beverage.name),
        el("p", {}, "Paired with ", el("strong", {}, share.book_title)),
        el("p", { class: "perfect-sip" }, share.beverage.description),
        el("p", {}, el("strong", {}, "Ingredients: "), share.beverage.ingredients.join(", ")),
        el("a", { class: "button", href: `#/book/${encodeURIComponent(share.volume_id)}` }, "See the full pairing"),
      ),
    );
  } catch (error) {
    showError(error);
  }
}

// ---------- Monthly reads and menu ----------

async function renderReads() {
  loading();
  try {
    const reads = await api("/api/monthly-reads");
    setView(
      el("h1", {}, "Monthly reads"),
      el("p", { class: "muted" }, "A curated book with a featured drink."),
      el("div", { class: "grid" }, reads.map((read) => el("article", { class: "card drink" },
        el("span", { class: "badge" }, read.month),
        el("h3", {}, read.title),
        el("p", { class: "muted" }, read.author),
        el("p", {}, read.blurb),
        el("p", {}, el("strong", {}, "Featured drink: "), read.beverage.name),
      ))),
    );
  } catch (error) {
    showError(error);
  }
}

async function renderMenu() {
  loading();
  try {
    const beverages = await api("/api/beverages");
    setView(
      el("h1", {}, "Drink menu"),
      el("p", { class: "muted" }, "The beverages the matcher chooses from. Descriptions are unverified until checked against starbucks.com."),
      el("div", { class: "grid" }, beverages.map((bev) => el("article", { class: "card drink" },
        el("div", { class: "drink-header" },
          el("h3", {}, bev.name),
          el("span", { class: "badge" }, bev.temperature),
        ),
        el("p", {}, bev.description),
        el("div", { class: "chips" }, bev.moods.map((m) => el("span", { class: "chip" }, m))),
        meter("Sweetness", bev.sweetness),
        meter("Intensity", bev.intensity),
      ))),
    );
  } catch (error) {
    showError(error);
  }
}

// ---------- About ----------

function renderAbout() {
  setView(
    el("section", {},
      el("h1", {}, "About Between the Pages"),
      el("p", { class: "muted" }, "Every story deserves a sip."),
    ),
    el("section", {},
      el("h2", {}, "Where this came from"),
      el("p", {}, "This started as a passion project. Starbucks has a collaboration with Oprah Winfrey and her book club, and the idea behind this app grew out of it."),
      el("blockquote", { class: "pullquote" },
        el("p", {}, "“Starbucks and Oprah are coming together to launch Oprah’s Book Club: Presented by Starbucks, a podcast companion to Oprah’s Book Club. As part of “The Oprah Podcast” with talk show host, producer and philanthropist, Oprah Winfrey, a new episode of the podcast will air each month featuring an engaging conversation about the book selection between Oprah and special guests over coffee, inside of a Starbucks cafe. Oprah will also share a recommended Starbucks beverage pairing that customers can enjoy while discussing the book at their local Starbucks store. ”"),
        el("footer", { class: "muted" }, "Starbucks, official website"),
      ),
    ),
    el("section", {},
      el("h2", {}, "Why I built it"),
      el("p", {}, "I wanted to see how a team could get help creating new drinks from a book’s synopsis. Books already shape how people think about a coffee shop visit. A drink that matches a story can make the reading and the sipping feel connected."),
      el("p", {}, "So this app reads a book’s story, finds the menu drinks that fit its mood, and suggests custom versions you can order by asking for specific modifiers."),
    ),
    el("section", {},
      el("h2", {}, "What it does today"),
      el("ul", {},
        el("li", {}, "Search books through Google Books."),
        el("li", {}, "Read each book’s mood, using AI if a key is set, or keyword rules if not."),
        el("li", {}, "Recommend menu drinks and customized drinks, each with a short explanation."),
        el("li", {}, "Share a book and drink pairing."),
        el("li", {}, "Browse monthly reads and the drink menu."),
      ),
    ),
    el("section", {},
      el("h2", {}, "Where it’s going"),
      el("p", {}, "The next step is to help with the creative part. The app could propose characters from a book, then suggest a drink for each one, with a name and a flavor story that fits."),
    ),
    el("section", {},
      el("h2", {}, "An independent project"),
      el("p", { class: "notice" },
        "Between the Pages is an independent concept inspired by Starbucks coffee culture and its book club partnership. It is not affiliated with, endorsed by, or sponsored by Starbucks or Oprah Winfrey. The drink data is hand-curated and not yet verified against starbucks.com."),
    ),
  );
}

// ---------- Router ----------

function route() {
  const hash = location.hash || "#/search";
  const [path, queryString] = hash.slice(1).split("?");
  const params = new URLSearchParams(queryString || "");

  if (path.startsWith("/book/")) return renderPairing(decodeURIComponent(path.slice(6)));
  if (path.startsWith("/share/")) return renderShare(decodeURIComponent(path.slice(7)));
  if (path === "/reads") return renderReads();
  if (path === "/menu") return renderMenu();
  if (path === "/about") return renderAbout();
  return renderSearch(params.get("q") || "");
}

window.addEventListener("hashchange", route);
route();
