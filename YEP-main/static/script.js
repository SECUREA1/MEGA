const API_BASE = 'http://localhost:5000/api';

let connectedWallet = {
    address: null,
    network: null,  // 'solana', 'ethereum', 'bnb', 'cardano'
    label: null      // Display-friendly label
};
/* live stream / record / playback */
const start   = qs("#start-stream");
const stop    = qs("#stop-stream");
const rec     = qs("#start-recording");
const recStop = qs("#stop-recording");
const playBtn = qs("#playback-recording");

let socket, ctx, wavBlob;

start.onclick = async () => {
  await fetch("/voice_changer/start_stream", {method:"POST"});
  ctx = new (window.AudioContext||window.webkitAudioContext)();
  socket = io("/voice", {transports:["websocket"]});   // namespace "/voice"

  socket.on("voice_frame", buf => {
    const int16 = new Int16Array(buf);
    const float32 = Float32Array.from(int16, s => s / 32768);
    const audioBuf = ctx.createBuffer(1, float32.length, 44100);
    audioBuf.getChannelData(0).set(float32);
    const src = ctx.createBufferSource();
    src.buffer = audioBuf; src.connect(ctx.destination); src.start();
  });

  start.disabled = true; stop.disabled = false;
};

stop.onclick = async () => {
  await fetch("/voice_changer/stop_stream", {method:"POST"});
  if (socket) socket.disconnect();
  start.disabled = false; stop.disabled = true;
};

rec.onclick = async () => {
  await fetch("/voice_changer/start_record", {method:"POST"});
  rec.disabled = true; recStop.disabled = false;
};

recStop.onclick = async () => {
  const res = await fetch("/voice_changer/stop_record", {method:"POST"});
  const js  = await res.json();
  if (js.error) return alert(js.error);
  wavBlob = new Blob([Uint8Array.from(atob(js.wav), c=>c.charCodeAt(0))],
                     {type:"audio/wav"});
  playBtn.disabled = false; rec.disabled = false; recStop.disabled = true;
};

playBtn.onclick = () => {
  if (!wavBlob) return;
  new Audio(URL.createObjectURL(wavBlob)).play();
};

/* helper */
function qs(sel){return document.querySelector(sel);}

// ========== UNIVERSAL WALLET CONNECT ==========
document.getElementById('connect-wallet').addEventListener('click', async () => {
    const walletType = prompt("Choose wallet: phantom / metamask / nami").toLowerCase();

    try {
        if (walletType === 'phantom' && window.solana?.isPhantom) {
            const resp = await window.solana.connect();
            connectedWallet.address = resp.publicKey.toString();
            connectedWallet.network = 'solana';
            connectedWallet.label = 'Phantom';
        } else if (walletType === 'metamask' && window.ethereum) {
            const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
            const chainId = await window.ethereum.request({ method: 'eth_chainId' });
            connectedWallet.address = accounts[0];
            connectedWallet.network = chainId === '0x38' ? 'bnb' : 'ethereum';
            connectedWallet.label = 'MetaMask';
        } else if (walletType === 'nami' && window.cardano?.nami) {
            const api = await window.cardano.nami.enable();
            const used = await api.getUsedAddresses();
            if (used.length === 0) throw new Error("No Cardano addresses found.");
            connectedWallet.address = used[0];
            connectedWallet.network = 'cardano';
            connectedWallet.label = 'Nami';
        } else {
            alert("Wallet not supported or unavailable.");
            return;
        }

        document.getElementById('wallet-address').innerText =
            `✅ Connected (${connectedWallet.label} | ${connectedWallet.network.toUpperCase()}): ${connectedWallet.address.slice(0, 8)}...`;
    } catch (err) {
        console.error("Wallet connection error:", err);
        alert(`${walletType} connection failed.`);
    }
});

// ========== AUDIO STREAMING CONTROLS ==========
document.getElementById('start-stream').onclick = async () => {
    await fetch(`${API_BASE}/start`, { method: 'POST' });
    toggleStreamButtons(true);
};
document.getElementById('stop-stream').onclick = async () => {
    await fetch(`${API_BASE}/stop`, { method: 'POST' });
    toggleStreamButtons(false);
};

function toggleStreamButtons(isRunning) {
    document.getElementById('start-stream').disabled = isRunning;
    document.getElementById('stop-stream').disabled = !isRunning;
}

// ========== RECORDING CONTROLS ==========
document.getElementById('start-recording').onclick = async () => {
    await fetch(`${API_BASE}/record`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'start' })
    });
};
document.getElementById('stop-recording').onclick = async () => {
    await fetch(`${API_BASE}/record`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'stop' })
    });
};
document.getElementById('playback-recording').onclick = async () => {
    await fetch(`${API_BASE}/playback`);
};

// ========== SEND TOKEN ==========
document.getElementById('send-token').addEventListener('click', async () => {
    const token = document.getElementById('token-select').value;
    const recipient = prompt("Enter recipient address:");
    if (!connectedWallet.address || !connectedWallet.network || !recipient) {
        alert("Please connect a wallet and provide recipient.");
        return;
    }

    const body = {
        walletAddress: connectedWallet.address,
        chain: connectedWallet.network,
        recipient: recipient,
        token: token,
        amount: 1  // Placeholder: extend UI to define amount
    };

    try {
        const res = await fetch(`${API_BASE}/transfer-token`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });

        const result = await res.json();
        alert(result.message || result.status);
    } catch (err) {
        console.error("Transfer error:", err);
        alert("❌ Token transfer failed.");
    }
});
