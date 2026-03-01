const form = document.getElementById("analyze-form");
const outputEl = document.getElementById("output");
const statusEl = document.getElementById("status");
const sampleBtn = document.getElementById("sample-btn");

const sampleText =
  "Let's meet tomorrow at 3 PM to discuss the DAA assignment. " +
  "Please send the slides before that. " +
  "If possible, remind me next week to review the final report.";

function setStatus(message) {
  statusEl.textContent = message;
}

function setOutput(payload) {
  outputEl.textContent = JSON.stringify(payload, null, 2);
}

sampleBtn.addEventListener("click", () => {
  document.getElementById("text").value = sampleText;
  setStatus("Sample loaded.");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setStatus("Analyzing...");

  const text = document.getElementById("text").value.trim();
  const today = document.getElementById("today").value;

  if (!text) {
    setStatus("Please enter a message.");
    return;
  }

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text, today }),
    });

    const data = await response.json();
    if (!response.ok) {
      setStatus(data.error || "Request failed.");
      return;
    }

    setOutput(data);
    setStatus("Done.");
  } catch (error) {
    setStatus("Network error.");
  }
});
