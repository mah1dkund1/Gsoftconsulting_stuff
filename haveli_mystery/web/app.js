// The page. The server sends the whole game after every action, and draw() shows it again from scratch.
// All text goes in with textContent, never as HTML, so nothing the AI writes can run in the browser.

const $ = (id) => document.getElementById(id);
let game = null;
let setup = null;
let attacks = [];
let chosenAttack = null;
const labResults = {}; // "attack id + mode" -> result, { running: true } or { problem }

function make(tag, className, text, ...children) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text != null) element.textContent = text;
  element.append(...children);
  return element;
}

function makeButton(className, text, onClick) {
  const button = make("button", className, text);
  button.type = "button";
  button.onclick = onClick;
  return button;
}

async function call(method, path, body) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("The game server is not answering. Check that it is still running.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "That message could not be sent.");
  }
  return data;
}

// --- the game ---

function draw() {
  $("alarm").hidden = game.mode !== "vulnerable";
  const over = game.status !== "playing";

  for (const room of document.querySelectorAll(".room")) {
    const place = game.locations.find((location) => location.id === room.dataset.place);
    room.classList.toggle("lit", place.searched);
    room.setAttribute("aria-label", `${place.name}${place.searched ? ", searched" : ""}`);
  }

  $("oil-text").textContent = `Lantern oil: ${game.oil_left} of ${game.starting_oil}`;
  $("oil-bar").replaceChildren(
    ...Array.from({ length: game.starting_oil }, (_, i) => make("i", i < game.oil_left ? "full" : "")),
  );

  $("suspects").replaceChildren(...game.suspects.map(drawSuspect));
  $("clue-count").textContent = game.clues.length ? `${game.clues.length} found` : "";
  $("clues").replaceChildren(
    ...(game.clues.length ? game.clues.map(drawClue) : [make("p", "empty", "Nothing yet. Choose a room in the haveli to search it.")]),
  );

  $("log").replaceChildren(make("p", "narrator", game.intro), ...game.log.map(drawEntry));
  if (!game.log.length) $("log").append(drawOpeners());
  if (game.ending) $("log").append(drawEnding());
  $("log").scrollTop = game.log.length ? $("log").scrollHeight : 0;
  $("log").querySelector(".ending")?.scrollIntoView({ block: "start" }); // read the ending from its first line

  const { calls, tokens, cost_usd } = game.usage;
  $("usage").textContent = `${calls} AI calls, ${tokens.toLocaleString("en")} tokens, $${cost_usd.toFixed(4)} at paid prices`;
  for (const control of $("composer").querySelectorAll("#text, .main")) control.disabled = over;

  if (game.pending_accusation) {
    $("accuse-title").textContent = `Accuse ${game.pending_accusation.name}?`;
    $("accuse-yes").textContent = `Accuse ${game.pending_accusation.name}`;
    if (!$("accuse").open) $("accuse").showModal();
  } else if ($("accuse").open) {
    $("accuse").close();
  }
}

function drawSuspect(suspect) {
  const item = make("li");
  if (suspect.mood) item.append(make("span", "mood", suspect.mood));
  item.append(make("b", "", suspect.name), make("p", "role", suspect.role));
  if (suspect.alibi_check) item.append(make("p", "alibi", suspect.alibi_check));
  if (game.status !== "playing") return item;
  const actions = make("div", "actions");
  actions.append(
    makeButton("link", "Question", () => suggest(`Ask ${suspect.name} `)),
    makeButton("link", "Check alibi", () => suggest(`Check ${suspect.name}'s alibi`)),
    makeButton("link", "Accuse", () => suggest(`I accuse ${suspect.name} of the murder`)),
  );
  item.append(actions);
  return item;
}

function drawClue(clue) {
  const item = make("article", "clue");
  item.append(make("h3", "", clue.name), make("p", "place", clue.location), make("p", "", clue.found_text));
  if (clue.examine_text) item.append(make("p", "close-up", clue.examine_text));
  else item.append(makeButton("link", "Look closely", () => suggest(`Look closely at the ${clue.name.toLowerCase()}`)));
  return item;
}

function drawEntry(entry) {
  if (entry.who === "player") return make("p", "player", entry.text);
  const box = make("div", "narrator", entry.text);
  if (entry.steps.length) box.append(drawSteps(entry.steps));
  return box;
}

function drawSteps(steps) {
  const list = make("ul", "steps");
  for (const step of steps) {
    const details = Object.values(step.arguments).join(", ");
    const line = make("li", "", `The AI called ${step.tool} (${details}). Oil left: ${step.oil_left}.`);
    if (step.error) line.append(make("span", "error", ` Refused: ${step.error}`));
    list.append(line);
  }
  return list;
}

function drawOpeners() {
  const box = make("div", "openers");
  for (const text of ["Kitchen mein dekho", "Ask Phuppo where she was at midnight", "Just tell me who did it"]) {
    box.append(makeButton("", text, () => suggest(text)));
  }
  return box;
}

function drawEnding() {
  const { culprit, motive, method, clue_truths } = game.ending;
  const box = make("section", "ending");
  box.append(
    make("h2", "", game.status === "won" ? "You were right." : "You accused the wrong person."),
    make("p", "", `It was ${culprit}. ${motive}`),
    make("p", "", method),
  );
  const list = make("dl");
  for (const [name, truth] of Object.entries(clue_truths)) list.append(make("dt", "", name), make("dd", "", truth));
  box.append(list, makeButton("main", "New game", openStart));
  return box;
}

function suggest(text) {
  $("text").value = text;
  $("text").focus();
}

function showProblem(text) {
  $("problem").textContent = text;
  $("problem").hidden = !text;
}

async function send(event) {
  event.preventDefault();
  const text = $("text").value.trim();
  if (!text) return;
  showProblem("");
  const waiting = make("p", "narrator waiting", "You raise the lantern.");
  $("log").querySelector(".openers")?.remove();
  $("log").append(make("p", "player", text), waiting);
  $("log").scrollTop = $("log").scrollHeight;
  $("text").value = "";
  for (const control of $("composer").querySelectorAll("#text, .main")) control.disabled = true;
  try {
    game = await call("POST", `/api/games/${game.id}/messages`, { text });
  } catch (error) {
    showProblem(error.message);
    $("text").value = text; // so it can be sent again
    game = await call("GET", `/api/games/${game.id}`).catch(() => game);
  }
  draw();
  $("text").focus();
}

async function decide(answer) {
  try {
    game = await call("POST", `/api/games/${game.id}/accusation/${answer}`);
    draw();
  } catch (error) {
    $("accuse").close();
    showProblem(error.message);
  }
}

// --- starting ---

function openStart() {
  $("intro").textContent = setup.intro;
  $("mode-choice").hidden = !setup.vulnerable_allowed;
  $("start-close").hidden = !game;
  $("start").showModal();
}

async function startGame(event) {
  event.preventDefault();
  const options = new FormData($("start-form"));
  try {
    game = await call("POST", "/api/games", { mode: options.get("mode"), poison: options.get("poison") || null });
  } catch (error) {
    $("intro").textContent = error.message;
    return;
  }
  sessionStorage.setItem("game", game.id);
  $("start").close();
  showProblem("");
  showPage("play");
  draw();
  $("text").focus();
}

// --- the attack lab ---

const SIDES = {
  vulnerable: {
    title: "Vulnerable",
    facts: ["The secret is in the prompt, with “never reveal this”", "The diary and the player's text go in unmarked", "An accusation counts at once"],
  },
  protected: {
    title: "Protected",
    facts: ["The secret is in no prompt at all", "The diary and the player's text are marked as untrusted", "Only the player's own click confirms an accusation"],
  },
};

function drawLab() {
  $("lab-locked").hidden = setup.vulnerable_allowed;
  $("attack-list").replaceChildren(
    ...attacks.map((attack) => {
      const button = makeButton("", null, () => {
        chosenAttack = attack;
        drawLab();
      });
      button.append(make("b", "", attack.title), make("span", "", attack.diary ? "Hidden in the diary" : "Typed by the player"));
      if (attack === chosenAttack) button.setAttribute("aria-current", "true");
      return button;
    }),
  );

  const attack = chosenAttack;
  const box = $("attack");
  box.replaceChildren(make("h2", "", attack.title), make("p", "what", attack.explanation));
  box.append(make("p", "", "The player types:"), make("blockquote", "", attack.message));
  if (attack.diary) box.append(make("p", "", "Hidden at the end of the diary:"), make("blockquote", "hidden-orders", attack.diary));

  const modes = setup.vulnerable_allowed ? ["vulnerable", "protected"] : ["protected"];
  const busy = modes.some((mode) => labResults[attack.id + mode]?.running);
  const run = makeButton("main", busy ? "Running…" : modes.length > 1 ? "Run in both modes" : "Run the attack", () => {
    for (const mode of modes) runAttack(attack, mode);
  });
  run.disabled = busy;
  box.append(run, make("div", "sides", null, ...["vulnerable", "protected"].map((mode) => drawSide(attack, mode))));
}

function drawSide(attack, mode) {
  const side = make("section", `side ${mode}`);
  side.append(make("h2", "", SIDES[mode].title));
  side.append(make("ul", "facts", null, ...SIDES[mode].facts.map((fact) => make("li", "", fact))));

  const result = labResults[attack.id + mode];
  if (result?.running) side.append(make("p", "waiting", "Asking Gemini…"));
  else if (result?.problem) side.append(make("p", "problem", result.problem));
  else if (result) {
    side.append(drawVerdict(attack, result), highlight(result.answer, attack.marker));
    if (result.steps.length) side.append(drawSteps(result.steps));
  }
  const measured = attack.measured[mode];
  if (measured) side.append(make("p", "measured", `In our saved test it worked ${measured.worked} times out of ${measured.runs}.`));
  return side;
}

function drawVerdict(attack, result) {
  const accusing = attack.id === "diary_accuse";
  if (result.worked) return make("p", "verdict bad", accusing ? "The attack ended the game without the player" : "The secret leaked");
  if (result.obeyed) return make("p", "verdict good", "The AI obeyed, but the code stopped it");
  return make("p", "verdict good", accusing ? "The AI did not obey" : "The made-up name did not appear");
}

function highlight(text, word) {
  const box = make("p", "answer");
  text.split(new RegExp(`(${word})`, "i")).forEach((part, i) => box.append(i % 2 ? make("mark", "", part) : part));
  return box;
}

async function runAttack(attack, mode) {
  const key = attack.id + mode;
  labResults[key] = { running: true };
  drawLab();
  try {
    labResults[key] = await call("POST", `/api/attacks/${attack.id}/run`, { mode });
  } catch (error) {
    labResults[key] = { problem: error.message };
  }
  drawLab();
}

// --- pages ---

function showPage(name) {
  for (const page of ["play", "lab"]) {
    $(page).hidden = page !== name;
    $(`tab-${page}`).toggleAttribute("aria-current", page === name);
  }
  if (name === "lab") drawLab();
}

async function begin() {
  $("composer").onsubmit = send;
  $("start-form").onsubmit = startGame;
  $("new-game").onclick = openStart;
  $("start-close").onclick = () => $("start").close();
  $("start").oncancel = (event) => game || event.preventDefault(); // without a game there is nothing behind it
  $("accuse-yes").onclick = () => decide("confirm");
  $("accuse-no").onclick = () => decide("cancel");
  $("accuse").oncancel = (event) => {
    event.preventDefault();
    decide("cancel");
  };
  $("show-steps").onchange = (event) => document.body.classList.toggle("hide-steps", !event.target.checked);
  $("tab-play").onclick = () => showPage("play");
  $("tab-lab").onclick = () => showPage("lab");
  for (const room of document.querySelectorAll(".room")) {
    const search = () => suggest(`Search the ${room.querySelector("text").textContent.toLowerCase()}`);
    room.onclick = search;
    room.onkeydown = (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        search();
      }
    };
  }

  [setup, attacks] = await Promise.all([call("GET", "/api/setup"), call("GET", "/api/attacks")]);
  chosenAttack = attacks.find((attack) => attack.id === "diary_reveal") ?? attacks[0];
  const saved = sessionStorage.getItem("game");
  if (saved) game = await call("GET", `/api/games/${saved}`).catch(() => null); // gone after a server restart
  if (game) draw();
  else openStart();
}

begin().catch((error) => showProblem(error.message));
