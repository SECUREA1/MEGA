// mixer.js
document.addEventListener("DOMContentLoaded", () => {
  const voiceInput = document.getElementById("voice-file");
  const beatInput = document.getElementById("beat-file");
  const fxInput = document.getElementById("fx-file");

  document.getElementById("mint-nft").addEventListener("click", async () => {
    const wallet = document.getElementById("wallet-address").textContent;
    const formData = new FormData();
    formData.append("walletAddress", wallet);
    formData.append("chain", "ethereum");
    if (voiceInput.files[0]) formData.append("voice", voiceInput.files[0]);
    if (beatInput.files[0]) formData.append("beat", beatInput.files[0]);
    if (fxInput.files[0]) formData.append("fx", fxInput.files[0]);

    const res = await fetch("/api/mint-nft", { method: "POST", body: formData });
    const json = await res.json();
    document.getElementById("mint-status").innerText = json.message;
  });
});
