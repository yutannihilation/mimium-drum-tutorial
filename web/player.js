// Turns <div class="mimium-example" data-file="04_kick.mmm"></div> into a button
// that opens the example in an editor. The editor is downloaded on the first click.
//
// The editor is mimium-web-component (MPL-2.0):
// https://github.com/tomoyanonymous/mimium-web-component
// tools/copy_editor.sh puts it, and the examples, in mimium/. The licences of the
// libraries it contains are in mimium/licenses/.

const base = new URL("mimium/", import.meta.url);

// The editor asks for the microphone on every Play. No example takes an input.
function refuseMicrophone() {
  if (!navigator.mediaDevices) return;
  navigator.mediaDevices.getUserMedia = () =>
    Promise.reject(new DOMException("Not used on this site", "NotAllowedError"));
}

async function fetchExample(file) {
  const response = await fetch(new URL(`assets/${file}`, base));
  if (!response.ok) throw new Error(`${file}: HTTP ${response.status}`);
  return response.text();
}

// The site's shortcuts (n and . for the next page, / for search) do not recognise
// the editor as a text field, so typing in it would leave the page.
function keepKeysInside(editor) {
  editor.addEventListener("keydown", (event) => event.stopPropagation());
}

// A second click on Play while the first is still starting would start a second
// sound that Stop does not end.
function startOnce(editor) {
  const play = editor.play.bind(editor);
  let starting = null;
  editor.play = () => {
    starting ??= play().finally(() => {
      starting = null;
    });
    return starting;
  };
}

async function createEditor(file) {
  const [source] = await Promise.all([
    fetchExample(file),
    import(new URL("mimium-web-component.js", base)),
  ]);
  refuseMicrophone();
  const editor = document.createElement("mimium-editor");
  editor.setAttribute("src", source);
  editor.setAttribute("label", file);
  editor.setAttribute("height", "400");
  keepKeysInside(editor);
  startOnce(editor);
  return editor;
}

for (const box of document.querySelectorAll(".mimium-example")) {
  const { file } = box.dataset;
  const button = document.createElement("button");
  button.className = "md-button";
  button.textContent = `Try ${file} in the browser`;
  const message = document.createElement("p");
  message.setAttribute("role", "status");
  box.append(button, message);

  button.addEventListener("click", async () => {
    button.disabled = true;
    message.textContent = "Loading the editor…";
    try {
      box.replaceChildren(await createEditor(file));
    } catch (error) {
      console.error(error);
      message.textContent =
        "The editor could not be loaded. Try again, or reload the page.";
      button.disabled = false;
    }
  });
}
